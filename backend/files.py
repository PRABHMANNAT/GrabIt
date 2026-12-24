import hashlib
import json
import subprocess
import time
from http.cookiejar import MozillaCookieJar
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .core import platform
from .ranges import BLOCK, parallel, version
from .safety import safe_prefix, safe_response, validate
from .guard import check, domain, session
from .video import cookiefile, transform

types = {
    "image": "jpg jpeg png webp gif avif bmp tif tiff",
    "audio": "m4a mp3 wav opus ogg aac flac mka",
    "video": "mp4 webm mov mkv avi m4v ts mpg flv",
    "document": "pdf txt md",
}
extensions = {ext: k for k, l in types.items() for ext in l.split()}
mime_ext = {
    "image/jpeg": "jpg",
    "video/quicktime": "mov",
    "audio/mpeg": "mp3",
    "audio/mp4": "m4a",
    "text/plain": "txt",
}


def extension(url, mime=""):
    ext = Path(unquote(urlsplit(url).path)).suffix.lower().strip(".")
    mime = mime.split(";")[0].lower()
    guess = mime_ext.get(mime, mime.split("/")[-1])
    return guess if guess in extensions else ext


def client_for(url):
    s = session()
    file = cookiefile(url)
    if file:
        jar = MozillaCookieJar(str(file))
        jar.load(ignore_discard=True)
        for c in jar:
            s.cookies.set_cookie(c)
    return s


def file_item(url, source, ext, **kw):
    kind = extensions.get(ext, "file")
    name = Path(unquote(urlsplit(url).path)).stem or kind
    return dict(
        dict(
            engine="direct",
            url=url,
            id=hashlib.sha256(url.encode()).hexdigest()[:10],
            platform=platform(source),
            author=domain(source),
            title=name,
            kind=kind,
            type=kind.title(),
            ext=ext,
            thumbnail=url if kind == "image" else None,
        ),
        **kw,
    )


def transfer(job, item, stem="source", index=0, count=1):
    url = check(item["url"])
    ext = item["ext"]
    if ext not in extensions:
        raise ValueError("Unsupported extension")
    target = job.work / (stem + "." + ext)
    partial = job.work / (stem + ".part")
    if target.is_file():
        validate(target)
        return target
    offset = partial.stat().st_size if partial.exists() else 0
    headers = {"Range": f"bytes={offset}-"} if offset else {}
    tag = job.work / (stem + ".etag")
    if offset and tag.exists():
        headers["If-Range"] = tag.read_text()
    source = item.get("source", url)
    headers["Referer"] = urlsplit(source).scheme + "://" + urlsplit(source).netloc + "/"
    if not offset and parallel(job, item, target, headers, client_for, index, count):
        validate(target)
        return target
    with (
        client_for(source) as s,
        s.get(url, stream=True, timeout=25, headers=headers) as r,
    ):
        safe_response(r)
        if r.status_code == 416 and offset:
            partial.unlink()
            return transfer(job, item, stem, index, count)
        r.raise_for_status()
        if "text/html" in r.headers.get("Content-Type", ""):
            raise ValueError("Login needed or link expired")
        if r.status_code != 206:
            offset = 0
        elif not r.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
            raise ValueError("Invalid partial response")
        tag.write_text(r.headers.get("ETag") or r.headers.get("Last-Modified") or "")
        total = int(r.headers.get("Content-Length", 0)) or 0
        start = last = time.monotonic()
        limit = job.data["settings"]["limit"] * 1024
        written = 0
        with partial.open("ab" if offset else "wb") as f:
            for chunk in r.iter_content(min(limit, 65536) if limit else BLOCK):
                job.ensure()
                if not (offset or written):
                    safe_prefix(chunk)
                f.write(chunk)
                written += len(chunk)
                if limit:
                    job.stop.wait(max(0, written / limit - time.monotonic() + start))
                now = time.monotonic()
                if now - last > 0.35:
                    speed = written / (now - start)
                    job.update(
                        percent=100
                        * (
                            index
                            + ((written + offset) / (total + offset) if total else 0)
                        )
                        / count,
                        speed=speed,
                        eta=(total - written) / speed if total else None,
                    )
                    last = now
        if (
            not written
            or total
            and total != written
            and not r.headers.get("Content-Encoding")
        ):
            raise RuntimeError("Connection ended early")
    partial.replace(target)
    validate(target)
    return target


def media_info(item, response):
    # Probe a bounded prefix locally. Non-fast-start MP4 may need the trailing index.
    data = response.raw.read(1024 * 1024, decode_content=True)

    def pipe(args):
        return subprocess.run(
            args,
            input=data,
            capture_output=True,
            timeout=8,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ).stdout

    try:
        options = ["-v", "error", "-protocol_whitelist", "pipe"]
        info = json.loads(
            pipe(
                [
                    "ffprobe",
                    *options,
                    "-show_streams",
                    "-show_format",
                    "-of",
                    "json",
                    "pipe:0",
                ]
            )
        )
        streams = info.get("streams", [])
        video = next(
            (s for s in streams if s["codec_type"] == "video" and s.get("height")), None
        )
        if not streams:
            return
        item.update(
            audio=any(s["codec_type"] == "audio" for s in streams),
            duration=float(info.get("format", {}).get("duration") or 0),
            formats=[],
            subs={},
        )
        if video:
            item.update(height=video["height"], width=video["width"])
            still = pipe(
                [
                    "ffmpeg",
                    *options,
                    "-i",
                    "pipe:0",
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=320:-2",
                    "-f",
                    "image2pipe",
                    "-vcodec",
                    "mjpeg",
                    "pipe:1",
                ]
            )
            if still:
                item["still"] = still
    except (ValueError, subprocess.TimeoutExpired):
        pass


def convert_image(job, source):
    from PIL import Image, ImageOps

    fmt = job.data["opts"].get("image")
    if not fmt:
        return source
    target = job.work / ("converted." + fmt)
    validate(source)
    with Image.open(source) as pic:
        if getattr(pic, "is_animated", False):
            raise ValueError("Animated image")
        image = ImageOps.exif_transpose(pic).convert("RGBA")
        image.info.clear()
        if fmt == "jpg":
            background = Image.new("RGB", image.size, "white")
            background.paste(image, mask=image.getchannel("A"))
            image = background
        image.save(target, quality=95)
    return target


class Direct:
    def can_handle(self, url):
        return extension(url) in extensions

    def inspect(self, url):
        with client_for(url) as s, s.get(url, stream=True, timeout=15) as r:
            r.raise_for_status()
            safe_response(r)
            mime = r.headers.get("Content-Type", "")
            if "html" in mime:
                return None
            ext = extension(r.url, mime)
            if ext not in extensions:
                return None
            item = file_item(
                url,
                url,
                ext,
                size=int(r.headers.get("Content-Length") or 0),
                range_etag=version(r),
            )
            if item["kind"] in ("video", "audio"):
                media_info(item, r)
            return dict(items=[item])

    def download(self, job):
        item = job.data["item"]
        source = transfer(job, item)
        opts = job.data["opts"]
        if item["kind"] == "image":
            return [convert_image(job, source)]
        if item["kind"] in ("video", "audio") and (
            opts.get("strip_tags")
            or opts.get("mute")
            or opts["mode"] != "max"
            or opts["audio"]
            or opts["start"]
            or opts["end"]
        ):
            job.update(state="merging", speed=None, eta=None)
            source = transform(job, source)
        return [source]
