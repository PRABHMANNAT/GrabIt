import json
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from .core import DATA, platform, probe
from .guard import check, domain, proxy


def cookiefile(url):
    host = domain(url).removeprefix("www.")
    if host == "youtu.be":
        host = "youtube.com"
    while "." in host and re.fullmatch("[a-z0-9.-]+", host):
        path = DATA / "sessions" / (host + ".txt")
        if path.is_file():
            return path
        host = host.split(".", 1)[1]


@contextmanager
def command(url, engine="yt_dlp"):
    check(url)
    args = [sys.executable, "-m", engine, "--proxy", proxy()]
    if engine == "yt_dlp":
        args += [
            "--ignore-config",
            "--no-plugin-dirs",
            "--no-color",
            "--socket-timeout",
            "20",
            "--retries",
            "1",
            "--extractor-retries",
            "1",
            "--fragment-retries",
            "1",
            "--abort-on-unavailable-fragments",
            "--no-playlist" if "/watch" in urlsplit(url).path else "--yes-playlist",
        ]
    else:
        args += ["--config-ignore", "--retries", "0", "--http-timeout", "20"]
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        jar = cookiefile(url)
        if jar:
            copy = shutil.copyfile(jar, Path(tmp) / "session.txt")
            args += ["--cookies", str(copy)]
        yield args


def extract(args, url):
    result = subprocess.run(
        [*args, "--", url],
        capture_output=True,
        encoding="utf8",
        errors="replace",
        timeout=150,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode or not result.stdout.strip():
        raise RuntimeError(result.stderr[-3000:] or "Unsupported link")
    return json.loads(result.stdout)


def size(f):
    return (
        f.get("filesize")
        or f.get("filesize_approx")
        or (f.get("tbr") or 0) * (f.get("duration") or 0) * 125
    )


def formats(info):
    fs = [
        f
        for f in info.get("formats") or [info]
        if not f.get("has_drm")
        and "upscal" not in str(f.get("format_note")).lower()
        and f.get("protocol")
        in ("http", "https", "m3u8_native", "http_dash_segments", "m3u8", None)
    ]
    if not fs and any(f.get("has_drm") for f in info.get("formats", [])):
        raise ValueError("DRM")
    audio = next(
        (
            f
            for f in reversed(fs)
            if f.get("vcodec") == "none" and f.get("acodec") != "none"
        ),
        None,
    )
    by_height = {}
    for f in fs:
        h = f.get("height")
        if h and f.get("vcodec") != "none":
            fid = str(f.get("format_id", ""))
            separate = f.get("acodec") == "none" and audio
            if separate:
                fid += "+" + str(audio["format_id"])
            if not re.fullmatch(r"[\w.-]+(?:\+[\w.-]+)?", fid):
                continue
            estimate = (
                size(f) or (info.get("duration") or 0) * (f.get("tbr") or 0) * 125
            )
            by_height[h] = dict(
                height=h,
                width=f.get("width"),
                fps=f.get("fps"),
                codec=f.get("vcodec"),
                hdr=f.get("dynamic_range"),
                size=estimate + (size(audio) if separate else 0) if estimate else None,
                selector=fid,
            )
    return sorted(by_height.values(), key=lambda f: f["height"], reverse=True), any(
        f.get("acodec") != "none" for f in fs
    )


def selection(item, opts):
    if opts["audio"]:
        return "ba/b"
    q = opts["quality"]
    fs = item["formats"]
    if q == "best":
        return fs[0]["selector"] if fs else "bv*+ba/b/bv/ba"
    for f in fs:
        if f["height"] == int(q):
            return f["selector"]
    raise ValueError("Quality not available")


def video_item(info, url):
    fs, audio = formats(info)
    thumbs = info.get("thumbnails") or []
    thumb = info.get("thumbnail") or (thumbs[-1].get("url") if thumbs else None)
    subs = {
        k: kind
        for kind in ("automatic_captions", "subtitles")
        for k in (info.get(kind) or {})
        if re.fullmatch("[a-zA-Z0-9_-]+", k) and k != "live_chat"
    }
    kind = "audio" if info.get("vcodec") == "none" and not fs else "video"
    return dict(
        engine="video",
        url=url,
        id=info.get("id") or "media",
        title=info.get("title") or domain(url),
        author=info.get("uploader") or info.get("channel"),
        duration=info.get("duration"),
        thumbnail=thumb,
        formats=fs,
        audio=audio,
        subs=subs,
        kind=kind,
        platform=platform(url),
        type="Short"
        if "/shorts/" in url
        else "Reel"
        if "/reel/" in url
        else kind.title(),
        flat=info.get("_type") in ("url", "url_transparent"),
    )


def transform(job, path):
    opts = job.data["opts"]
    audio = opts["audio"]
    cut = opts["start"] or opts["end"]
    if (
        not opts.get("strip_tags")
        and not opts.get("mute")
        and not audio
        and not cut
        and opts["mode"] == "max"
    ):
        # The publishing step probes the unchanged file before releasing it.
        return path
    stats = probe(path)
    mode = opts["mode"]
    if not stats["video"] and not (audio or cut or opts.get("strip_tags")):
        return path
    if not stats["video"] and not audio:
        audio = "original"
    encoders = {
        "opus": "libopus",
        "wav": "pcm_s16le",
        "original": "copy",
        "mp3": "libmp3lame",
        "m4a": "aac",
        "flac": "flac",
    }
    ext = audio or ("mkv" if mode == "max" else mode)
    if audio == "original":
        ext = {
            "aac": "m4a",
            "opus": "opus",
            "mp3": "mp3",
            "vorbis": "ogg",
            "flac": "flac",
        }.get(stats["audio"], "mka")
    target = job.work / ("converted." + ext)
    args = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-protocol_whitelist",
        "file",
        "-i",
        str(path),
    ]
    resize = job.data["item"].get("engine") == "convert" and opts["quality"] != "best"
    if resize:
        height = int(opts["quality"])
        if height >= (stats.get("height") or 0):
            raise ValueError("Source resolution changed")
        args += ["-vf", f"scale=-2:{height}"]
    if cut:
        args += ["-ss", str(opts["start"])]
        if opts["end"]:
            args += ["-t", str(opts["end"] - opts["start"])]
    if audio:
        args += [
            "-vn",
            "-c:a",
            encoders[audio],
        ]
        if audio in ("mp3", "m4a", "opus") and opts.get("bitrate"):
            args += ["-b:a", f"{opts['bitrate']}k"]
    elif mode == "webm":
        if not resize and not cut and stats["video"] == "vp9":
            args += ["-c:v", "copy"]
        else:
            args += [
                "-c:v",
                "libvpx-vp9",
                "-row-mt",
                "1",
                "-cpu-used",
                "4",
                "-crf",
                "30",
                "-b:v",
                "0",
            ]
        args += ["-c:a", "copy" if not cut and stats["audio"] == "opus" else "libopus"]
    elif mode in ("mkv", "max") and not cut and not resize:
        args += ["-map", "0:V:0", "-map", "0:a:0?", "-c", "copy"]
    else:
        if resize or cut or stats["video"] != "h264":
            args += [
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
            ]
        else:
            args += ["-c:v", "copy"]
        args += ["-c:a", "aac" if cut or stats["audio"] != "aac" else "copy"]
        if mode in ("mp4", "mov"):
            args += ["-movflags", "+faststart"]
    if opts.get("mute") and not audio:
        args += ["-an"]
    if opts.get("strip_tags"):
        args += ["-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1"]
    duration = stats.get("duration") or opts["end"]
    length = min(opts["end"] or duration, duration) - opts["start"]

    def progress(line):
        key, _, value = line.partition("=")
        if key == "out_time_us" and value.isdigit() and length > 0:
            job.update(percent=min(99, int(value) / 10000 / length))

    job.update(state="merging", percent=0, speed=None, eta=None)
    job.run([*args, "-progress", "pipe:1", "-nostats", str(target)], progress)
    return target


def transfer_flags(limit):
    if limit:
        # Multiple concurrent fragments would each get their own rate allowance.
        return ["--limit-rate", f"{limit}K"]
    return ["--concurrent-fragments", "8", "--buffer-size", "256K", "--resize-buffer"]


class Video:
    def can_handle(self, url):
        return url.startswith(("http://", "https://"))

    def inspect(self, url):
        with command(url) as args:
            info = extract(args + ["-J", "--flat-playlist", "--skip-download"], url)
        if info.get("is_live"):
            raise ValueError("Unsupported live stream")
        if "entries" in info:
            items = []
            for e in info["entries"]:
                if not e:
                    continue
                link = e.get("webpage_url") or e.get("url")
                if link and link.startswith(("https://", "http://")):
                    items.append(video_item(e, link))
            if not items:
                raise ValueError("No available videos")
            # One full extraction establishes actual choices for the playlist.
            if items[0]["flat"] and items[0]["url"] != url:
                with command(items[0]["url"]) as args:
                    first = extract(args + ["-J", "--no-playlist"], items[0]["url"])
                    items[0] = video_item(first, items[0]["url"])
            return dict(title=info.get("title"), type="Playlist", items=items)
        return dict(items=[video_item(info, url)])

    def download(self, job):
        item = job.data["item"]
        url = item["url"]
        opts = job.data["opts"]
        if item.get("flat"):
            item = self.inspect(url)["items"][0]
            job.data["item"] = {**item, "source": job.data["item"].get("source", url)}

        def progress(line):
            if line.startswith("P|"):

                def num(x):
                    try:
                        return float(x)
                    except ValueError:
                        return None

                done, total, approx, speed, eta = map(num, line.split("|")[1:])
                job.update(
                    percent=min(
                        99, 100 * (done or 0) / (total or approx or float("inf"))
                    ),
                    speed=speed,
                    eta=eta,
                )
            elif "[Merger]" in line:
                job.update(state="merging", speed=None, eta=None)

        with command(url) as args:
            args += [
                "--no-playlist",
                "--continue",
                "--newline",
                "--progress-delta",
                "0.45",
                "--progress-template",
                "download:P|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s",
                "--downloader",
                "native",
                "--hls-prefer-native",
                "-o",
                "source.%(ext)s",
                "-f",
                selection(item, opts),
                "--print-to-file",
                "after_move:filepath",
                "output.txt",
                "--no-simulate",
            ]
            args += transfer_flags(job.data["settings"]["limit"])
            if item.get("slide"):
                args += ["--yes-playlist", "--playlist-items", str(item["slide"])]
            sub = opts["subtitle"]
            if sub and sub in item["subs"]:
                args += [
                    "--write-auto-subs"
                    if item["subs"][sub] == "automatic_captions"
                    else "--write-subs",
                    "--sub-langs",
                    sub,
                ]
            if opts["thumbnail"]:
                args += ["--write-thumbnail"]
            job.run([*args, "--", url], progress)
        job.update(state="merging", speed=None, eta=None)
        name = (
            (job.work / "output.txt")
            .read_text(encoding="utf8")
            .strip()
            .splitlines()[-1]
        )
        source = job.work / Path(name).name
        from .safety import validate

        validate(source)
        result = transform(job, source)
        return [result] + [
            p
            for p in job.work.glob("source.*")
            if p != source
            and p.suffix
            in (
                ".jpg",
                ".png",
                ".webp",
                ".vtt",
                ".srt",
                ".ass",
                ".lrc",
                ".ttml",
                ".json3",
            )
        ]
