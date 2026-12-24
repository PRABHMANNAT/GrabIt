import json
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from .guard import belongs, check, domain

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("FETCH_HOME") or Path(os.environ["LOCALAPPDATA"]) / "LinkFetcher")
DATA.mkdir(parents=True, exist_ok=True)
os.environ["PATH"] = os.pathsep.join(
    [
        str(ROOT / ".tools/node_modules/deno"),
        str(ROOT / ".tools/bin"),
        os.environ["PATH"],
    ]
)
os.environ["PYTHONUTF8"] = "1"
HOST = "127.0.0.1:18761"


VideoMode = Literal["max", "mp4", "mkv", "webm", "mov"]


class Settings(BaseModel):
    folder: str = str(Path.home() / "Downloads" / "Media")
    template: str = "{platform}/{author}/{title} [{id}] {quality}"
    quality: str = Field(default="best", pattern="^(best|[1-9][0-9]{1,4})$")
    mode: VideoMode = "max"
    concurrency: int = Field(5, ge=1, le=6)
    limit: int = Field(0, ge=0, le=1000000)


class Options(BaseModel):
    quality: str = Field(default="best", pattern="^(best|[1-9][0-9]{1,4})$")
    mode: VideoMode = "max"
    audio: Literal["", "original", "m4a", "mp3", "flac", "wav", "opus"] = ""
    bitrate: Literal[0, 96, 128, 192, 256, 320] = 0
    filename: str = Field("", max_length=140)
    image: Literal["", "jpg", "png", "webp"] = ""
    strip_tags: bool = False
    mute: bool = False
    subtitle: str = ""
    thumbnail: bool = False
    start: float = Field(0, ge=0, le=604800)
    end: float = Field(0, ge=0, le=604800)
    zip: bool = False


class Adapter(Protocol):
    def can_handle(self, url: str) -> bool: ...
    def inspect(self, url: str) -> dict: ...
    def download(self, job) -> list[Path]: ...


def platform(url):
    for name, sites in {
        "YouTube": ["youtube.com", "youtu.be", "youtube-nocookie.com"],
        "Instagram": ["instagram.com"],
        "LinkedIn": ["linkedin.com"],
        "X": ["x.com", "twitter.com"],
        "Vimeo": ["vimeo.com"],
        "Facebook": ["facebook.com", "fb.watch"],
        "TikTok": ["tiktok.com"],
        "Reddit": ["reddit.com", "redd.it"],
    }.items():
        if any(belongs(domain(url), s) for s in sites):
            return name
    return domain(url).removeprefix("www.")


def normalize(url):
    url = url.strip()
    if re.fullmatch(r"@[\w.]{1,30}", url):
        url = "https://www.instagram.com/" + url[1:] + "/"
    return check(url)


def units(s):
    return len(s.encode("utf-16-le")) // 2


def clean(value, n=85):
    s = re.sub(
        r'[<>:"/\\|?*\x00-\x1f\u202a-\u202e\u2066-\u2069]', "_", str(value)
    ).strip(" .")
    if re.match(
        r"^(con|conin\$|conout\$|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]) *(?:\.|$)",
        s,
        re.I,
    ):
        s = "_" + s
    s = s[:n]
    while units(s) > n:
        s = s[:-1]
    return s.rstrip(" .") or "_"


def inside(root, p):
    if not p.resolve().is_relative_to(root.resolve()):
        raise ValueError("Invalid path")
    return p


def destination(settings, meta, ext, filename=""):
    root = Path(settings["folder"]).resolve()
    template = settings["template"].replace("\\", "/")
    parts = template.split("/")
    if len(parts) > 6 or any(x in ("", "..", ".") for x in parts):
        raise ValueError("Invalid path")

    def replace(m):
        return clean(meta.get(m[1]) or "Unknown")

    names = [
        clean(re.sub(r"\{(\w+)\}", replace, p), 40 if i < len(parts) - 1 else 140)
        for i, p in enumerate(parts)
    ]
    if filename.strip():
        names[-1] = clean(filename, 140)
    while units(str(root.joinpath(*names))) > 221:
        i = max(range(len(names)), key=lambda i: units(names[i]))
        if units(names[i]) <= 8:
            raise ValueError("Invalid path length")
        names[i] = clean(names[i], units(names[i]) - 1)
    target = inside(root, root.joinpath(*names))
    target.parent.mkdir(parents=True, exist_ok=True)
    return target.with_name(target.name + "." + clean(ext, 10))


RULES = [
    (
        "conversion source missing",
        "The original file is unavailable",
        "Restore the file or download it again.",
    ),
    (
        "animated image",
        "This image has multiple frames",
        "Choose the original image to keep all frames.",
    ),
    (
        "Defender scan",
        "Microsoft Defender did not clear this file",
        "Check Windows Security and ensure Microsoft Defender is running.",
    ),
    (
        "blocked private address|blocked local address|invalid url|invalid path|destination unavailable",
        "Address or path blocked",
        "Use a public HTTP(S) link and a local download folder.",
    ),
    (
        "quality|format is not available|resolution",
        "Quality unavailable",
        "Inspect again and choose an available resolution.",
    ),
    (
        "drm|widevine|encrypted media|contentprotection",
        "DRM protected, not supported",
        "Choose an unprotected source.",
    ),
    (
        "429|rate.?limit|too many requests|please wait a few",
        "Rate limited",
        "Wait a few minutes before retrying.",
    ),
    (
        "private|not publicly visible",
        "This post is private or not publicly visible",
        "Use a public link or import your own authorized session.",
    ),
    (
        "login|log in|sign in|cookie|captcha|authentication|401|checkpoint",
        "Login needed",
        "Import your own cookies.txt in Settings.",
    ),
    (
        "region|geo.?restrict|country|geographic",
        "Region blocked",
        "Choose a source available in your region.",
    ),
    (
        "deleted|removed|404|unavailable|does not exist",
        "Deleted or unavailable",
        "Check the original link.",
    ),
    (
        "no space|disk full|errno 28|winerror 112",
        "Disk full",
        "Free space in your download folder.",
    ),
    (
        "getaddrinfo|resolve|timed out|connection|network|502|offline",
        "No internet or site unreachable",
        "Check the connection and retry.",
    ),
    (
        "update|outdated|signature extraction|unable to extract|js runtime|not found|winerror 2",
        "Engine missing or outdated",
        "Update engines in Settings.",
    ),
    (
        "blocked|invalid url|invalid path|destination unavailable",
        "Address or path blocked",
        "Use a public HTTP(S) link and a local download folder.",
    ),
    (
        "403|forbidden",
        "Access denied",
        "Check access in your browser and inspect again.",
    ),
    (
        "verify|ffprobe|missing audio",
        "Media verification failed",
        "Retry with another format.",
    ),
]


def error(raw):
    from .safety import Unsafe

    if isinstance(raw, Unsafe) and "Defender scan" not in str(raw):
        return dict(
            message="Unsafe or unsupported file blocked",
            action="Choose a direct media file or passive document.",
            details=str(raw),
        )
    s = str(raw)
    msg, act = next(
        ((m, a) for p, m, a in RULES if re.search(p, s, re.I)),
        ("Unsupported link or media", "Try a direct media link."),
    )
    details = "\n".join(
        l
        for l in s.splitlines()
        if not re.search(
            "cookie|authorization|token|password|sessionid|bearer", l, re.I
        )
    )
    return dict(
        message=msg,
        action=act,
        details=re.sub(r"https?://\S+", "[URL]", details)[-1600:],
    )


db = sqlite3.connect(
    DATA / "data.sqlite", check_same_thread=False, isolation_level=None
)
lock = threading.RLock()
db.execute("CREATE TABLE IF NOT EXISTS records (key TEXT PRIMARY KEY, value TEXT)")


def save(key, value):
    with lock:
        db.execute(
            "INSERT OR REPLACE INTO records VALUES (?,?)", (key, json.dumps(value))
        )


def read(key, default=None):
    with lock:
        row = db.execute("SELECT value FROM records WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def settings():
    return read("settings", Settings().model_dump())


class Stopped(Exception):
    pass


class Job:
    def __init__(self, data):
        self.data = data
        self.id = data["id"]
        self.work = DATA / "work" / self.id
        if data["state"] not in ("done", "cancelled"):
            self.work.mkdir(exist_ok=True, parents=True)
        self.stop = threading.Event()
        self.process = None

    def update(self, **kw):
        with lock:
            if self.stop.is_set() and kw.get("state") not in (
                "cancelled",
                "paused",
                "failed",
                "queued",
            ):
                raise Stopped()
            self.data.update(kw)
            save("job:" + self.id, self.data)

    def ensure(self):
        if self.stop.is_set():
            raise Stopped()

    def run(self, args, progress=None):
        self.ensure()
        with subprocess.Popen(
            args,
            cwd=self.work,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
        ) as proc:
            self.process = proc
            if self.stop.is_set():
                self.kill()
            log = ""
            for line in proc.stdout:
                if progress:
                    progress(line.strip())
                log = (log + line)[-4000:]
            code = proc.wait()
            self.process = None
            self.ensure()
            if code:
                raise RuntimeError(log)
            return log

    def kill(self):
        self.stop.set()
        if getattr(self, "child", None):
            self.child.kill()
        proc = self.process
        if proc and proc.poll() is None:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )


def newjob(item, opts):
    d = dict(
        id=uuid.uuid4().hex,
        item=item,
        opts=opts,
        settings=settings(),
        created=time.time(),
        state="queued",
        percent=0,
        speed=None,
        eta=None,
        files=[],
        error=None,
    )
    job = Job(d)
    job.update()
    return job


def probe(path):
    p = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        timeout=40,
    )
    if p.returncode:
        raise ValueError("ffprobe could not verify media")
    info = json.loads(p.stdout)
    streams = info["streams"]
    length = info.get("format", {}).get("duration", "")
    video = next(
        (
            s
            for s in streams
            if s["codec_type"] == "video"
            and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    return dict(
        duration=float(length) if re.fullmatch(r"\d+(?:\.\d+)?", str(length)) else None,
        height=video and video.get("height"),
        width=video and video.get("width"),
        video=video and video["codec_name"],
        channels=audio and audio.get("channels"),
        sample_rate=audio and audio.get("sample_rate"),
        audio=audio and audio["codec_name"],
    )


def publish(job, paths):
    from .safety import validate, scan

    for path in paths:
        inside(job.work, path)
        validate(path, job.data["item"]["engine"] == "bundle")
        scan(path)
    files = []
    for path in paths:
        job.ensure()
        item = job.data["item"]
        ext = path.suffix[1:].lower()
        quality = job.data["opts"]["audio"] or ext.upper()
        stats = None
        if ext in (
            "mp4",
            "mkv",
            "webm",
            "mov",
            "avi",
            "m4v",
            "ts",
            "flv",
            "m4a",
            "mp3",
            "opus",
            "mpg",
            "aac",
            "ogg",
            "wav",
            "flac",
            "mka",
        ):
            stats = probe(path)
            if stats["height"]:
                quality = str(stats["height"]) + "p"
                if job.data["opts"].get("mute"):
                    if stats["audio"]:
                        raise ValueError("Verify muted video failed")
                elif item.get("audio") and not stats["audio"]:
                    raise ValueError("Missing audio")
                requested = job.data["opts"]["quality"]
                if requested != "best" and int(requested) != stats["height"]:
                    raise ValueError("Resolution mismatch")
            elif item["kind"] == "video" and not job.data["opts"]["audio"]:
                raise ValueError("Verify video failed")
            if not (stats["video"] or stats["audio"]):
                raise ValueError("Verify streams failed")
        dest = destination(
            job.data["settings"],
            {**item, "quality": quality},
            ext,
            job.data["opts"].get("filename", ""),
        )
        with lock:
            candidate = dest
            n = 1
            while candidate.exists():
                n += 1
                candidate = dest.with_name(f"{dest.stem} ({n}){dest.suffix}")
            inside(Path(job.data["settings"]["folder"]), candidate)
            shutil.move(path, candidate)
        files.append(
            dict(path=str(candidate), stats=stats, size=candidate.stat().st_size)
        )
    return files
