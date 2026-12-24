import re
import subprocess
import sys
import tempfile
import threading
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from .core import DATA, ROOT, Settings, clean, lock, save, settings
from .guard import belongs

router = APIRouter()
sessions = DATA / "sessions"
sessions.mkdir(exist_ok=True)
updating = threading.Lock()
choosing = threading.Lock()


@router.put("/api/settings")
def apply_settings(value: Settings):
    folder = Path(value.folder)
    if (
        not re.fullmatch(r"[A-Za-z]:[\\/].*", value.folder)
        or ".." in folder.parts
        or any(
            not p.lstrip(".") or clean(p.lstrip("."), 180) != p.lstrip(".")
            for p in folder.parts[1:]
        )
        or len(value.folder) > 160
    ):
        raise HTTPException(
            400, "Choose an absolute local Windows folder, up to 160 characters."
        )
    if folder.resolve().is_relative_to(DATA.resolve()):
        raise HTTPException(
            400, "Choose a folder outside the private application data."
        )
    template = value.template.replace("\\", "/")
    parts = template.split("/")
    stripped = re.sub(r"\{(?:platform|title|quality|id|author)\}", "", template)
    if (
        len(parts) > 6
        or any(p.strip(" .") == "" for p in parts)
        or re.search(r'[{}:*?"<>|\x00-\x1f]', stripped)
    ):
        raise HTTPException(400, "Check template fields and folder separators.")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        # A directory can exist but still deny saving new files.
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".write-check-"):
            pass
    except OSError:
        raise HTTPException(
            400, "Cannot write to this folder. Choose a writable location."
        )
    save("settings", value.model_dump())
    return value


def choose_folder(initial):
    # Tk needs its own event loop. Keep the server responsive while the user browses.
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(Path(__file__).with_name("choose_folder.py")),
                initial,
            ],
            capture_output=True,
            timeout=300,
            check=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(
            503, "Could not open the folder picker. Enter the path in Files and naming."
        ) from None
    return result.stdout.decode("utf-8") or None


@router.post("/api/settings/browse")
def browse(save_location: bool = False):
    if not choosing.acquire(blocking=False):
        raise HTTPException(409, "A folder picker is already open.")
    try:
        folder = choose_folder(settings()["folder"])
        if not folder or not save_location:
            return {"folder": folder}
        # Read again after the dialog closes so other settings stay intact.
        with lock:
            return apply_settings(Settings(**{**settings(), "folder": folder}))
    finally:
        choosing.release()


def sitefile(site):
    site = site.lower().strip().removeprefix("www.")
    if (
        len(site) > 180
        or not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,63}", site)
        or clean(site, 180) != site
    ):
        raise HTTPException(400, "Enter a domain such as instagram.com.")
    return sessions / (site + ".txt")


@router.get("/api/sessions")
def sites():
    return sorted(f.stem for f in sessions.glob("*.txt"))


@router.put("/api/sessions/{site}")
async def upload(site: str, req: Request):
    target = sitefile(site)
    buf = bytearray()
    async for chunk in req.stream():
        if len(buf) + len(chunk) > 8_000_000:
            raise HTTPException(413, "Choose a smaller cookie file.")
        buf.extend(chunk)
    temp = sessions / uuid.uuid4().hex
    try:
        lines = ["# Netscape HTTP Cookie File"]
        for line in buf.decode("utf-8-sig").splitlines():
            parts = line.removeprefix("#HttpOnly_").split("\t")
            if len(parts) != 7:
                continue
            host, sub, path, secure, expiry, name, _ = parts
            if not belongs(host.lstrip(".").lower(), target.stem):
                continue
            if (
                sub not in ("TRUE", "FALSE")
                or secure not in ("TRUE", "FALSE")
                or sub != ("TRUE" if host.startswith(".") else "FALSE")
                or not path.startswith("/")
                or not name
                or not re.fullmatch(r"[0-9]*", expiry)
            ):
                continue
            if expiry == "0":
                parts[4] = ""
            lines.append("\t".join(parts))
        if len(lines) == 1:
            raise ValueError()
        temp.write_text("\n".join(lines) + "\n", encoding="utf8")
        temp.replace(target)
    except Exception:
        raise HTTPException(
            400, "No matching cookies. Check the domain and Netscape file format."
        )
    finally:
        temp.unlink(missing_ok=True)
    return sites()


@router.delete("/api/sessions/{site}")
def remove(site: str):
    sitefile(site).unlink(missing_ok=True)
    return sites()


def update():
    if not updating.acquire(False):
        raise HTTPException(409, "Already updating.")
    try:
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(ROOT / "install.ps1"),
                "-EnginesOnly",
            ],
            cwd=ROOT,
            capture_output=True,
            timeout=1200,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode:
            raise HTTPException(
                500, "Update failed. Close active downloads and run setup.bat."
            )
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Update timed out. Check your network and try again.")
    finally:
        updating.release()
