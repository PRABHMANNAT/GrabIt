import json
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urldefrag, urljoin

from bs4 import BeautifulSoup
from PIL import ImageFile
from playwright.sync_api import TimeoutError as BrowserTimeout
from playwright.sync_api import sync_playwright

from .core import clean, error, probe
from .ranges import version
from .safety import Unsafe, validate, scan, safe_url
from .files import Direct, client_for, extension, extensions, file_item
from .gallery import Gallery
from .guard import check, domain, proxy
from .video import Video


def public_page(url):
    with client_for(url) as s, s.get(check(url), timeout=18, stream=True) as r:
        r.raise_for_status()
        if "html" not in r.headers.get("Content-Type", "").lower():
            return "", r.url
        return r.raw.read(6 * 1024**2, decode_content=True).decode(
            r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else "utf8",
            "replace",
        ), r.url


def stream_url(url, mime=""):
    return extension(url) in ("m3u8", "mpd") or any(
        x in mime.lower() for x in ("mpegurl", "dash+xml")
    )


def discovered(url, src, mime="", kind="", **fields):
    try:
        url = check(urldefrag(urljoin(src, url.strip())).url, False)
    except (ValueError, AttributeError):
        return None
    if url == src and not stream_url(url, mime):
        return None
    ext = extension(url, mime)
    if stream_url(url, mime):
        return file_item(
            url,
            src,
            ext,
            engine="video",
            kind="video",
            type="Stream",
            formats=[],
            audio=False,
            subs={},
            **fields,
        )
    if ext not in extensions:
        ext = {"video": "mp4", "image": "jpg", "audio": "mp3", "document": "pdf"}.get(
            kind
        )
    if not ext:
        return None
    return file_item(url, src, ext, **fields)


def number(x):
    try:
        return int(x) or None
    except (ValueError, TypeError):
        return None


def parse(html, url):
    soup = BeautifulSoup(html, "html.parser")
    found = {}

    def add(link, kind="", mime="", **kw):
        if not isinstance(link, str):
            return
        item = discovered(link, url, mime, kind, **kw)
        if item:
            found.setdefault(item["url"], item)

    for node in soup.select(
        "video,audio,source,img,[srcset],meta[property],meta[name],a[href]"
    ):
        key = node.get("property") or node.get("name", "")
        tag = node.name
        if tag == "meta":
            m = re.match(
                r"(?:og|twitter):(video|audio|image)(?::(?:url|secure_url))?$", key
            )
            if m:
                add(node.get("content"), m[1])
        elif tag == "a":
            add(node.get("href"))
        else:
            kind = {
                "video": "video",
                "audio": "audio",
                "img": "image",
                "picture": "image",
            }.get(node.parent.name if tag == "source" else tag, "")
            add(
                node.get("src") or node.get("data-src"),
                kind,
                node.get("type", ""),
                width=number(node.get("width")),
                height=number(node.get("height")),
            )
            for chunk in node.get("srcset", "").split(","):
                parts = chunk.split()
                if parts:
                    add(
                        parts[0],
                        "image",
                        width=number(parts[1][:-1])
                        if len(parts) > 1 and parts[1].endswith("w")
                        else None,
                    )

    def visit(obj):
        if isinstance(obj, list):
            for it in obj:
                visit(it)
        if isinstance(obj, dict):
            kind = {
                "VideoObject": "video",
                "ImageObject": "image",
                "AudioObject": "audio",
            }.get(str(obj.get("@type")), "")
            for k, v in obj.items():
                if (
                    k in ("contentUrl", "thumbnailUrl", "image", "video", "audio")
                    or k == "url"
                    and kind
                ):
                    for link in v if isinstance(v, list) else [v]:
                        add(
                            link,
                            {
                                "image": "image",
                                "thumbnailUrl": "image",
                                "video": "video",
                                "audio": "audio",
                            }.get(k, kind),
                        )
                visit(v)

    for script in soup.select('script[type="application/ld+json"]'):
        try:
            visit(json.loads(script.string or ""))
        except (ValueError, RecursionError):
            pass
    return list(found.values())


def browse(url):
    found = {}
    flags = set()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            proxy={"server": proxy(), "bypass": "<-loopback>"},
            args=[
                "--disable-quic",
                "--disable-background-networking",
                "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            ],
        )
        try:
            ctx = browser.new_context(service_workers="block", accept_downloads=False)
            with client_for(url) as s:
                cookies = [
                    dict(
                        name=c.name,
                        value=c.value,
                        domain=c.domain,
                        path=c.path or "/",
                        secure=c.secure,
                    )
                    for c in s.cookies
                ]
                if cookies:
                    ctx.add_cookies(cookies)

            def route(r):
                try:
                    check(
                        r.request.url,
                        False,
                        browser_script=r.request.resource_type == "script",
                    )
                except ValueError:
                    return r.abort()
                r.continue_()

            ctx.route("**/*", route)
            ctx.route_web_socket("**/*", lambda ws: ws.close())
            page = ctx.new_page()

            def capture(r):
                if r.status == 429 and domain(r.url) == domain(url):
                    flags.add("429")
                if not 200 <= r.status < 300:
                    return
                mime = r.headers.get("content-type", "")
                if (
                    not stream_url(r.url, mime)
                    and extension(r.url, mime) not in extensions
                ):
                    return
                if extension(r.url, mime) in ("ts", "m4s"):
                    return
                it = discovered(
                    r.url,
                    url,
                    mime,
                    size=number(r.headers.get("content-length"))
                    if r.status == 200
                    else None,
                )
                if it:
                    found[it["url"]] = it

            page.on("response", capture)
            try:
                page.goto(check(url), wait_until="domcontentloaded", timeout=25000)
            except BrowserTimeout:
                pass
            page.wait_for_timeout(3250)
            html = page.content()
            if flags:
                raise RuntimeError("429 Rate limited")
            if re.search(r"captcha|verify you are human", page.title(), re.I):
                raise RuntimeError("CAPTCHA")
            return html, list(found.values())
        finally:
            browser.close()


def enrich(item):
    if item["engine"] == "video":
        if item.get("formats"):
            for k in ("width", "height", "size"):
                item[k] = item["formats"][0].get(k)
        return
    try:
        with (
            client_for(item.get("source", item["url"])) as s,
            s.get(check(item["url"]), stream=True, timeout=6) as r,
        ):
            r.raise_for_status()
            item["size"] = number(r.headers.get("Content-Length")) or item.get("size")
            item["range_etag"] = version(r)
            if item["kind"] == "image":
                p = ImageFile.Parser()
                for i, chunk in enumerate(r.iter_content(8192)):
                    p.feed(chunk)
                    if p.image:
                        item["width"], item["height"] = p.image.size
                        break
                    if i >= 8:
                        break
    except Exception:
        pass


def describe(items, url):
    for i in items:
        i["source"] = url
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(enrich, items[:24]))
    return dict(items=items, title=domain(url), type="Website")


def fatal(exc):
    return (
        isinstance(exc, Unsafe)
        or error(exc)["message"] in ("DRM protected, not supported", "Rate limited")
        or "captcha" in str(exc).lower()
    )


class Website(Direct):
    def can_handle(self, url):
        return url.startswith(("http://", "https://"))

    def inspect(self, url, scope=""):
        primary = None
        if scope != "browser":
            try:
                direct = super().inspect(url)
                if direct:
                    if direct["items"][0]["kind"] == "image":
                        enrich(direct["items"][0])
                    return direct
            except Exception as exc:
                if fatal(exc):
                    raise
            try:
                res = Video().inspect(url)
                if res["items"]:
                    if scope != "scan" or stream_url(url):
                        return res
                    primary = res
            except Exception as exc:
                if fatal(exc) or stream_url(url):
                    raise
            try:
                if not primary:
                    primary = Gallery().inspect(url)
                if scope != "scan":
                    return primary
            except Exception as exc:
                if fatal(exc):
                    raise
        try:
            html, final = public_page(url)
        except Exception as exc:
            if primary and not fatal(exc):
                return primary
            raise
        items = parse(html, final)
        if primary:
            if primary["items"][0]["engine"] == "video":
                items = [i for i in items if i["kind"] != "video"]
            if not items:
                return primary
            items = primary["items"] + items
        if scope == "browser" or not items:
            dynamic, network = browse(url)
            items += parse(dynamic, final) + network
        if not items:
            raise ValueError("Unsupported site. No public media found.")
        return describe(list({it["url"]: it for it in items}.values()), url)


class Bundle:
    def __init__(self, adapters):
        self.adapters = adapters

    def can_handle(self, url):
        return False

    def inspect(self, url):
        raise ValueError("Select multiple items to create an archive")

    def download(self, job):
        original = job.data["item"]
        base = job.work
        zip_path = base / "selection.zip"
        with zipfile.ZipFile(zip_path, "w", allowZip64=True) as z:
            for i, it in enumerate(original["children"], 1):
                job.ensure()
                safe_url(it["url"])
                sub = type(job)({**job.data, "item": it})
                sub.work = base / str(i)
                sub.work.mkdir(exist_ok=True)
                sub.stop = job.stop

                def progress(**kw):
                    kw["percent"] = (
                        100
                        * (i - 1 + kw.get("percent", 0) / 100)
                        / len(original["children"])
                    )
                    job.update(**kw)

                sub.update = progress
                job.child = sub
                paths = self.adapters[it["engine"]].download(sub)
                for p in paths:
                    job.ensure()
                    validate(p)
                    scan(p)
                    if extensions.get(p.suffix[1:]) in ("video", "audio"):
                        stats = probe(p)
                        if (
                            (it["kind"] == "video" and not stats["height"])
                            or not (stats["video"] or stats["audio"])
                            or it.get("audio")
                            and not stats["audio"]
                        ):
                            raise ValueError("Verify failed")
                    z.write(p, f"{i:03d} {clean(it['title'])}{p.suffix}")
                job.child = None
        return [zip_path]
