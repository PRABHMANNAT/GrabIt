import html as entities
import json
import re

from bs4 import BeautifulSoup
from PIL import Image

from .core import platform
from .files import Direct, file_item, transfer
from .web import browse, describe, discovered, fatal, parse, public_page


def embed(url):
    match = re.search(r"(activity|ugcPost|share)[:-](\d{12,22})", url)
    if match:
        return (
            "https://www.linkedin.com/embed/feed/update/urn:li:"
            + match[1]
            + ":"
            + match[2]
        )


def post(html, url):
    soup = BeautifulSoup(html, "html.parser")

    def meta(key):
        tag = soup.find("meta", property="og:" + key)
        return tag.get("content", "") if tag else ""

    title = meta("title")
    author = title.rpartition(" | ")[-1].partition(" on LinkedIn")[0] or None
    text = soup.select_one(
        '.attributed-text-segment-list__content, .feed-shared-update-v2__description, .update-components-text, [data-test-id="main-feed-activity-card__commentary"]'
    )
    body = text.get_text("\n", strip=True) if text else ""
    docs = []
    pages = []

    def collect(obj):
        nonlocal body, author
        if isinstance(obj, list):
            for x in obj:
                collect(x)
        elif isinstance(obj, dict):
            if obj.get("@type") in ("SocialMediaPosting", "Article"):
                body = body or obj.get("articleBody") or obj.get("text") or ""
                who = obj.get("author")
                if isinstance(who, dict):
                    author = who.get("name") or author
            for k, v in obj.items():
                if (
                    isinstance(v, str)
                    and v.startswith("https://")
                    and k
                    in (
                        "transcribedDocumentUrl",
                        "pdfUrl",
                        "downloadUrl",
                        "documentUrl",
                    )
                ):
                    if ".pdf" in v or k in ("pdfUrl", "transcribedDocumentUrl"):
                        docs.append(v)
                elif k in ("pages", "pageUrls", "pageImages") and isinstance(v, list):
                    for page in v:
                        link = (
                            page.get("imageUrl") or page.get("url")
                            if isinstance(page, dict)
                            else page
                        )
                        if isinstance(link, str) and link.startswith("https://"):
                            pages.append(link)
                else:
                    collect(v)

    for tag in soup.select(
        'script[type="application/ld+json"],script[type="application/json"],code,[data-document]'
    ):
        try:
            collect(
                json.loads(
                    entities.unescape(tag.get("data-document") or tag.get_text())
                )
            )
        except (ValueError, RecursionError):
            pass
    body = body or (meta("description") if " on LinkedIn" in title else "")
    if (
        not body
        and not soup.select_one(
            "video, .feed-shared-update-v2, .main-feed-activity-card, .share-update-card, [data-document]"
        )
        and not pages
        and not docs
    ):
        return [], ""
    items = []
    for tag in soup.select("video[data-sources]"):
        try:
            sources = json.loads(tag["data-sources"])
        except ValueError:
            continue
        for source in sorted(
            sources, key=lambda s: float(s.get("data-bitrate") or 0), reverse=True
        ):
            item = discovered(
                source.get("src", ""),
                url,
                kind="video",
                thumbnail=tag.get("data-poster-url")
                or tag.get("poster")
                or meta("image"),
            )
            if item:
                item["title"] = title or "Post video"
                items.append(item)
                break
    for it in parse(html, url):
        link = it["url"]
        if (
            it["kind"] == "image"
            and not any(
                k in link
                for k in ("feedshare", "article-cover", "image-shrink", "media-proxy")
            )
            and link != meta("image")
        ):
            continue
        if it["kind"] == "document" and it["ext"] != "pdf":
            continue
        if it["kind"] == "image" and any(
            k in link for k in ("profile-display", "company-logo", "ghost", "avatar")
        ):
            continue
        items.append(it)
    for link in docs:
        items.append(file_item(link, url, "pdf", title="Post document"))
    if pages and not docs:
        items.append(
            file_item(
                url,
                url,
                "pdf",
                title="Carousel",
                engine="linkedin",
                pages=list(dict.fromkeys(pages)),
            )
        )
    for it in items:
        it["author"] = author or "LinkedIn"
    if body:
        for ext in ("txt", "md"):
            items.append(
                file_item(
                    url,
                    url,
                    ext,
                    title="Post text · " + ext.upper(),
                    engine="linkedin",
                    author=author,
                    body=body,
                    kind="text",
                    thumbnail=None,
                )
            )
    return items, title


class LinkedIn(Direct):
    def can_handle(self, url):
        return platform(url) == "LinkedIn"

    def inspect(self, url):
        items = {}
        title = ""

        def add(html):
            nonlocal title
            rows, t = post(html, url)
            title = title or t
            for it in rows:
                key = (it["url"], it["ext"])
                if key not in items or len(it.get("body", "")) > len(
                    items[key].get("body", "")
                ):
                    items[key] = it

        for page in [url, embed(url)]:
            if not page:
                continue
            try:
                add(public_page(page)[0])
            except Exception as exc:
                if fatal(exc):
                    raise
        if not items or not any(
            i["kind"] in ("video", "document") for i in items.values()
        ):
            try:
                html, network = browse(url)
                add(html)
                if items:
                    for it in network:
                        if (
                            it["kind"] == "video"
                            or it["ext"] == "pdf"
                            or "feedshare" in it["url"]
                        ):
                            items[(it["url"], it["ext"])] = it
            except Exception as exc:
                if fatal(exc):
                    raise
        if not items:
            raise ValueError("Post not publicly visible")
        res = describe(list(items.values()), url)
        res.update(title=title or "LinkedIn post", type="Post")
        return res

    def download(self, job):
        item = job.data["item"]
        target = job.work / ("post." + item["ext"])
        if "body" in item:
            text = item["body"]
            if item["ext"] == "md":
                text = f"# {item.get('author') or 'LinkedIn'}\n\n{text}\n\n[Original post]({item['url']})"
            target.write_text(text, encoding="utf8")
        elif "pages" in item:
            images = []
            try:
                for i, url in enumerate(item["pages"]):
                    path = transfer(
                        job,
                        file_item(url, item["url"], "jpg", source_url=item["url"]),
                        str(i),
                        i,
                        len(item["pages"]),
                    )
                    with Image.open(path) as pic:
                        images.append(pic.convert("RGB"))
                images[0].save(target, save_all=True, append_images=images[1:])
            finally:
                for pic in images:
                    pic.close()
        else:
            return super().download(job)
        return [target]
