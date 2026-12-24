import re
from urllib.parse import urlsplit

from .core import platform
from .files import Direct, extension, extensions, file_item
from .video import Video, command, extract


def parse_gallery(rows, url, scope=""):
    items = []
    for row in rows:
        if row[0] == -1:
            raise ValueError(row[-1]["message"])
        if row[0] != 3:
            continue
        link, meta = row[1:3]
        if not link.startswith(("https://", "http://")):
            continue
        ext = meta.get("extension") or extension(link)
        if ext not in extensions:
            continue
        who = (
            meta.get("username")
            or meta.get("author")
            or meta.get("user")
            or meta.get("owner")
        )
        if isinstance(who, dict):
            who = who.get("username") or who.get("name")
        label = (
            meta.get("title")
            or meta.get("description")
            or meta.get("filename")
            or scope
            or "Post"
        )
        item = file_item(
            link,
            url,
            ext,
            engine="gallery",
            author=who,
            title=str(label)[:120],
            width=meta.get("width"),
            height=meta.get("height"),
            size=meta.get("filesize"),
        )
        if meta.get("media_id"):
            item["id"] = str(meta["media_id"])
        if item["kind"] == "video":
            item["thumbnail"] = meta.get("display_url") or meta.get("thumbnail")
        items.append(item)
    if not items:
        raise ValueError("Unsupported gallery")
    name = {
        "avatar": "Profile picture",
        "stories": "Stories",
        "highlights": "Highlights",
        "posts": "Posts",
    }.get(scope)
    if not name and platform(url) == "Instagram":
        name = (
            "Highlight"
            if "/highlights/" in url
            else "Story"
            if "/stories/" in url
            else "Carousel"
            if len(items) > 1
            else "Reel"
            if "/reel" in url
            else "Post"
        )
    return dict(items=items, type=name or "Gallery")


class Gallery(Direct):
    def can_handle(self, url):
        return url.startswith(("https://", "http://"))

    def inspect(self, url, scope=""):
        with command(url, "gallery_dl") as args:
            rows = extract(
                args
                + ["-J", "-o", "extractor.instagram.videos=merged", "--range", "1-500"],
                url,
            )
        return parse_gallery(rows, url, scope)


class Instagram(Gallery):
    def can_handle(self, url):
        return platform(url) == "Instagram"

    def inspect(self, url, scope=""):
        name = urlsplit(url).path.strip("/")
        if re.fullmatch(r"[\w.]{1,30}", name):
            if not scope:
                return dict(items=[], type="Profile", title="@" + name)
            if scope not in ("avatar", "stories", "highlights", "posts"):
                raise ValueError("Invalid scope")
            url = (
                "https://www.instagram.com/"
                + ("stories/" + name if scope == "stories" else name + "/" + scope)
                + "/"
            )
        elif "/reel" in url:
            try:
                return Video().inspect(url)
            except Exception as exc:
                if re.search("429|rate.limit|captcha|drm", str(exc), re.I):
                    raise
        try:
            return super().inspect(url, scope)
        except Exception as exc:
            if "/p/" not in url or not re.search("401|login", str(exc), re.I):
                raise
            # The normal public video extractor may expose video slides without gallery access.
            try:
                res = Video().inspect(url)
                for i, it in enumerate(res["items"], 1):
                    it.update(url=url, slide=i)
                res["type"] = (
                    "Carousel · public videos"
                    if len(res["items"]) > 1
                    else "Post video"
                )
                return res
            except Exception as fallback:
                if re.search("429|rate.limit|captcha|drm", str(fallback), re.I):
                    raise
                raise exc
