import asyncio
import json
import os
import shutil
import subprocess
import threading
import time
import uuid
from contextlib import asynccontextmanager
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .core import (
    HOST,
    ROOT,
    Job,
    Options,
    Stopped,
    db,
    error,
    lock,
    newjob,
    normalize,
    platform,
    publish,
    save,
    settings,
)
from .convert import convert, conversion
from . import privacy
from .safety import Unsafe, safe_url
from .files import Direct
from .gallery import Gallery, Instagram
from .guard import check, domain, session
from .linkedin import LinkedIn
from .preferences import router, update, updating
from .video import Video
from .web import Bundle, Website

adapters = {"video": Video(), "gallery": Gallery(), "instagram": Instagram()}
adapters.update(linkedin=LinkedIn(), direct=Direct(), web=Website())
adapters["bundle"] = Bundle(adapters)
jobs = {}
cache = {}
cooldown = {}


def inspect_link(url, section, scope):
    if adapters["linkedin"].can_handle(url):
        return adapters["linkedin"].inspect(url)
    if adapters["instagram"].can_handle(url):
        return adapters["instagram"].inspect(url, scope)
    if platform(url) in (
        "YouTube",
        "Vimeo",
        "Facebook",
        "TikTok",
        "X",
        "Reddit",
    ) and not adapters["direct"].can_handle(url):
        return adapters["video"].inspect(url)
    return adapters["web"].inspect(url, scope or "scan")


def job_view(j, private=False):
    d = j.data
    item = d["item"]
    view = {
        **{
            k: d[k]
            for k in (
                "id",
                "state",
                "percent",
                "speed",
                "eta",
                "files",
                "error",
                "created",
            )
        },
        "title": item["title"],
        "platform": item["platform"],
        "url": item.get("source", item["url"]),
        "priority": d.get("priority", 0),
        "revision": d.get("revision", 0),
        "archived": d.get("archived", False),
        "favorite": not private and d.get("favorite", False),
        "conversion": (
            d["opts"]["audio"] or d["opts"].get("image") or d["opts"]["mode"]
        )
        if item.get("engine") == "convert"
        else None,
        "quality": d["opts"]["audio"] or d["opts"]["quality"],
    }

    if private:
        view.update(
            title="",
            url="",
            files=[],
            error={"message": "Download failed"} if d["error"] else None,
        )
    return view


def run(job):
    try:
        item = job.data["item"]
        if item["engine"] == "convert":
            paths = convert(job)
        else:
            safe_url(item["url"])
            throttle(item["url"])
            paths = adapters[item["engine"]].download(job)
        job.ensure()
        job.update(state="verifying", speed=None, eta=None)
        files = publish(job, paths)
        job.update(state="done", files=files, percent=100)
    except Stopped:
        state = {"pausing": "paused", "cancelling": "cancelled"}.get(
            job.data["state"], "queued"
        )
        job.update(state=state, speed=None, eta=None)
    except Exception as exc:
        if isinstance(exc, Unsafe):
            shutil.rmtree(job.work, ignore_errors=True)
        job.update(
            state="failed",
            error=failure(job.data["item"]["url"], exc),
            speed=None,
            eta=None,
        )
    finally:
        if job.data["state"] in ("done", "cancelled"):
            shutil.rmtree(job.work, ignore_errors=True)


def pending():
    return sorted(
        (j for j in jobs.values() if j.data["state"] == "queued"),
        key=lambda j: (-j.data.get("priority", 0), j.data["created"]),
    )


def schedule(stop):
    while not stop.wait(0.25):
        if updating.locked():
            continue
        with lock:
            free = settings()["concurrency"] - sum(
                j.data["state"] in active for j in jobs.values()
            )
            for j in pending():
                if free <= 0:
                    break
                if j.data["state"] == "queued":
                    j.update(state="downloading", priority=0)
                    threading.Thread(target=run, args=(j,), daemon=True).start()
                    free -= 1


active = ("downloading", "merging", "verifying", "pausing", "cancelling")


@asynccontextmanager
async def lifespan(app):
    for (raw,) in db.execute(
        "SELECT value FROM records WHERE key LIKE 'job:%' ORDER BY rowid"
    ).fetchall():
        j = Job(json.loads(raw))
        if j.data["state"] in active:
            j.update(
                state={"pausing": "paused", "cancelling": "cancelled"}.get(
                    j.data["state"], "queued"
                )
            )
        jobs[j.id] = j
    stop = threading.Event()
    threading.Thread(target=schedule, args=(stop,), daemon=True).start()
    yield
    stop.set()
    for j in list(jobs.values()):
        if j.data["state"] in active:
            j.kill()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


app.include_router(privacy.router)


@app.middleware("http")
async def secure(req: Request, call_next):
    if (
        req.headers.get("host") != HOST
        or req.headers.get("origin", "http://" + HOST) != "http://" + HOST
        or (
            req.headers.get("sec-fetch-site") == "cross-site"
            and not (
                req.method == "GET"
                and req.url.path == "/"
                and req.headers.get("sec-fetch-mode") == "navigate"
                and req.headers.get("sec-fetch-dest") == "document"
            )
        )
        or (req.method != "GET" and req.headers.get("x-local") != "1")
    ):
        return Response(status_code=403)
    r = await call_next(req)
    r.headers["X-Local-App"] = "link-fetcher"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    )
    r.headers["Referrer-Policy"] = "no-referrer"
    r.headers["Cache-Control"] = "no-store"
    return r


def throttle(url):
    if cooldown.get(domain(url), 0) > time.time():
        raise ValueError("Rate limited")


def failure(url, exc):
    err = error(exc)
    if err["message"] == "Rate limited":
        cooldown[domain(url)] = time.time() + 300
    return err


class Link(BaseModel):
    url: str = Field(max_length=8192)
    section: str = "Video"
    scope: str = ""


@app.post("/api/inspect")
def inspect(req: Link):
    if updating.locked():
        raise HTTPException(409, "Wait for engine updates to finish.")
    try:
        url = normalize(req.url)
        throttle(url)
        res = inspect_link(url, req.section, req.scope)
        key = uuid.uuid4().hex
        with lock:
            for k, (t, _) in list(cache.items()):
                if t < time.time() - 3600:
                    cache.pop(k)
            cache[key] = (time.time(), res["items"])
            items = []
            for i, item in enumerate(res["items"]):
                item["source"] = url
                info = {
                    k: v
                    for k, v in item.items()
                    if k
                    not in (
                        "url",
                        "body",
                        "source",
                        "headers",
                        "range_etag",
                        "thumbnail",
                        "pages",
                        "still",
                    )
                }
                info["thumbnail"] = (
                    f"/api/thumb/{key}/{i}"
                    if item.get("thumbnail") or item.get("still")
                    else None
                )
                info["duplicate"] = any(
                    j.data["item"]["id"] == item["id"]
                    and j.data["item"]["platform"] == item["platform"]
                    and j.data["state"] != "cancelled"
                    for j in jobs.values()
                )
                items.append(info)
        return {**res, "items": items, "key": key, "url": url}
    except Exception as exc:
        return JSONResponse(failure(req.url, exc), 422)


@app.get("/api/thumb/{key}/{index}")
def thumb(key: str, index: int):
    try:
        item = cache[key][1][index]
        if item.get("still"):
            return Response(item["still"], media_type="image/jpeg")
        url = check(item["thumbnail"])
        with session() as client, client.get(url, stream=True, timeout=12) as r:
            r.raise_for_status()
            mime = r.headers.get("Content-Type", "").split(";")[0]
            if mime in (
                "image/jpeg",
                "image/png",
                "image/webp",
                "image/gif",
                "image/avif",
            ):
                return Response(
                    r.raw.read(6 * 1024**2, decode_content=True), media_type=mime
                )
    except Exception:
        pass
    return Response(status_code=404)


class Add(BaseModel):
    key: str
    indices: list[int] = Field(min_length=1, max_length=1000)
    options: Options = Options()


@app.post("/api/jobs")
def create(req: Add):
    with lock:
        if req.key not in cache:
            raise HTTPException(400, "Inspect the link again.")
        items = cache[req.key][1]
        opts = req.options
        if opts.end and opts.end <= opts.start:
            raise HTTPException(400, "End time must follow start time.")
        if any(i < 0 or i >= len(items) for i in req.indices):
            raise HTTPException(400, "Invalid selection.")
        selection = [
            {k: v for k, v in items[i].items() if k != "still"}
            for i in dict.fromkeys(req.indices)
        ]
        if opts.start and any(
            it.get("duration") and opts.start >= it["duration"] for it in selection
        ):
            raise HTTPException(400, "Start time must be inside the video.")
        if opts.zip and len(selection) > 1:
            first = selection[0]
            selection = [
                dict(
                    engine="bundle",
                    kind="archive",
                    title="Selection",
                    platform=first["platform"],
                    author=first.get("author"),
                    id=req.key[:8],
                    url=first["source"],
                    children=selection,
                )
            ]
        ids = []
        for item in selection:
            j = newjob(item, opts.model_dump())
            jobs[j.id] = j
            ids.append(j.id)
        return ids


@app.post("/api/library/{key}/convert")
def convert_file(key: str, req: Request, options: Options, index: int = 0):
    with lock:
        if not privacy.revealed(req):
            raise HTTPException(403, "Unlock History to convert files.")
        job = conversion(jobs.get(key), index, options)
        jobs[job.id] = job
        return job.id


@app.post("/api/library/{key}/{flag}")
def mark(key: str, req: Request, value: bool, flag: Literal["favorite", "archived"]):
    with lock:
        if not privacy.revealed(req):
            raise HTTPException(403, "Unlock History first.")
        j = jobs.get(key)
        if not j:
            raise HTTPException(404, "Job not found.")
        if j.data["state"] not in ("done", "failed", "cancelled"):
            raise HTTPException(409, "Wait for the download to finish.")
        if flag == "archived" and j.data["state"] != "done":
            raise HTTPException(409, "Only completed jobs can be archived.")
        j.data[flag] = value
        j.data["revision"] = j.data.get("revision", 0) + 1
        save("job:" + key, j.data)
        return True


def listing(private=False):
    with lock:
        return [job_view(j, private) for j in reversed(jobs.values())]


@app.get("/api/jobs")
def list_jobs(req: Request):
    return listing(not privacy.revealed(req))


@app.get("/api/jobs/events")
def events():
    async def stream():
        previous = None
        tick = 0
        while True:
            current = json.dumps(listing(privacy.configured()))
            if current != previous:
                yield "data: " + current + "\n\n"
                previous = current
            elif tick % 24 == 0:
                yield ": heartbeat\n\n"
            tick += 1
            await asyncio.sleep(0.45)

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/api/health")
def health():
    versions = {}
    for name in ("yt-dlp", "yt-dlp-ejs", "gallery-dl", "playwright"):
        try:
            versions[name] = version(name)
        except PackageNotFoundError:
            versions[name] = None
    for name in ("deno", "ffmpeg", "ffprobe"):
        try:
            versions[name] = (
                subprocess.check_output(
                    [name, "--version" if name == "deno" else "-version"],
                    timeout=10,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                .decode()
                .splitlines()[0]
                .split(" ")[1 if name == "deno" else 2]
            )
        except Exception:
            versions[name] = None
    return versions


@app.post("/api/jobs/{key}/{action}")
def change(
    req: Request,
    key: str,
    action: Literal["pause", "resume", "cancel", "retry", "open", "folder", "first"],
    index: int = 0,
):
    with lock:
        job = jobs.get(key)
        if not job:
            raise HTTPException(404, "Job not found.")
        state = job.data["state"]
        if action in ("open", "folder") and state == "done":
            if not privacy.revealed(req):
                raise HTTPException(403, "Unlock the queue to open files.")
            if index < 0 or index >= len(job.data["files"]):
                raise HTTPException(400, "Missing file.")
            path = Path(job.data["files"][index]["path"])
            if not path.is_file():
                raise HTTPException(404, "The file has moved or was removed.")
            if action == "open" and path.suffix.lower() not in (
                ".mp4",
                ".mkv",
                ".webm",
                ".mp3",
                ".m4a",
                ".opus",
                ".wav",
                ".jpg",
                ".jpeg",
                ".png",
                ".gif",
                ".webp",
                ".pdf",
                ".txt",
                ".md",
                ".zip",
                ".mov",
                ".flac",
                ".ogg",
                ".srt",
                ".vtt",
                ".avi",
                ".avif",
                ".m4v",
                ".aac",
                ".mka",
                ".ts",
                ".m4s",
                ".bmp",
            ):
                raise HTTPException(400, "Open this file from its folder.")
            try:
                os.startfile(path if action == "open" else path.parent)
            except OSError:
                raise HTTPException(400, "No default app. Open the folder instead.")
        elif action in ("pause", "cancel") and state in ("downloading", "merging"):
            job.update(state="pausing" if action == "pause" else "cancelling")
            job.kill()
        elif action == "first" and state == "queued":
            job.update(priority=time.time())
        elif action == "pause" and state == "queued":
            job.update(state="paused")
        elif action == "cancel" and state in ("paused", "queued", "failed"):
            job.update(state="cancelled", error=None)
            shutil.rmtree(job.work, ignore_errors=True)
        elif (
            action == "resume"
            and state == "paused"
            or action == "retry"
            and state in ("failed", "cancelled")
        ):
            job.work.mkdir(parents=True, exist_ok=True)
            job.stop.clear()
            job.update(state="queued", error=None, speed=None, eta=None)
        else:
            raise HTTPException(409, "This job changed. Check its current status.")
    return job_view(job, not privacy.revealed(req))


GROUP_STATES = {
    "pause": ("queued", "merging", "downloading"),
    "resume": ("paused",),
    "retry": ("failed",),
}


@app.post("/api/queue/{action}")
def group(req: Request, action: Literal["pause", "resume", "retry"]):
    with lock:
        targets = [
            j.id for j in jobs.values() if j.data["state"] in GROUP_STATES[action]
        ]
        for key in targets:
            change(req, key, action)
        return len(targets)


@app.post("/api/folder")
def open_folder(req: Request):
    if not privacy.revealed(req):
        raise HTTPException(403, "Unlock to open the download folder.")
    folder = Path(settings()["folder"])
    folder.mkdir(parents=True, exist_ok=True)
    os.startfile(folder)
    return True


@app.get("/api/settings")
def defaults():
    return settings()


app.include_router(router)


@app.post("/api/engines/update")
def engines():
    if any(j.data["state"] in active for j in list(jobs.values())):
        raise HTTPException(409, "Pause active downloads first.")
    update()
    return health()


def mount():
    if (ROOT / "dist").exists():
        app.mount("/", StaticFiles(directory=ROOT / "dist", html=True))


mount()
