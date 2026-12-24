"""Only promote recognized media, passive documents and our own archives."""

import os
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

from PIL import Image

MEDIA = set(
    "mp4 webm mov mkv avi m4v ts flv m4a mp3 opus mpg aac ogg wav flac mka".split()
)
TEXT = set("txt md srt vtt ass lrc ttml json3".split())
IMAGES = set("jpg jpeg png webp gif avif bmp tif tiff".split())
BLOCKED = set(
    (
        "exe msi msp scr com cmd bat ps1 psd1 psm1 vbs vbe js jse wsf wsh hta cpl dll sys jar reg lnk url scf "
        + "iso img vhd apk ipa appx appxbundle msix msixbundle appinstaller application dmg pkg deb rpm sh py pyw chm "
        + "zip 7z tar tgz gz bz2 xz rar cab doc docx docm xls xlsx xlsm ppt pptx pptm epub"
    ).split()
)


class Unsafe(ValueError):
    pass


def safe_url(url):
    path = (
        unquote(urlsplit(url).path)
        .lower()
        .rsplit("/", 1)[-1]
        .split(";")[0]
        .rstrip(" ./")
    )
    if path.rsplit(".", 1)[-1] in BLOCKED:
        raise Unsafe("Blocked software or external archive")


def safe_response(r):
    safe_url(r.url)
    mime = r.headers.get("Content-Type", "").lower().split(";")[0].strip()
    if any(
        t in mime
        for t in (
            "x-msdownload",
            "x-dosexec",
            "x-msdos",
            "zip",
            "x-rar",
            "x-7z",
            "x-msi",
            "x-executable",
            "android.package",
            "x-shockwave",
            "msword",
            "officedocument",
        )
    ):
        raise Unsafe("Blocked software or external archive")
    disposition = unquote(r.headers.get("Content-Disposition", "")).lower()
    if any(
        re.search(r"\." + ext + r"""[\s"';]*($|;)""", disposition) for ext in BLOCKED
    ):
        raise Unsafe("Blocked attachment")


def safe_prefix(data):
    if data.lstrip().startswith(
        (
            b"MZ",
            b"PK\x03\x04",
            b"PK\x05\x06",
            b"\x7fELF",
            b"#!",
            b"Rar!",
            b"7z\xbc\xaf",
            b"\xd0\xcf\x11\xe0",
            b"MSCF",
        )
    ):
        raise Unsafe("Blocked program or archive signature")


def validate(path, bundle=False):
    ext = path.suffix[1:].lower()
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise Unsafe("Unrecognized file")
    with path.open("rb") as f:
        head = f.read(8192)
        if ext == "zip" and bundle and head.startswith(b"PK\x03\x04"):
            return
        safe_prefix(head)
        if ext in MEDIA:
            return  # ffprobe checks streams before publication.
        if ext in IMAGES:
            try:
                with Image.open(path) as pic:
                    pic.verify()
            except Exception as exc:
                raise Unsafe("Invalid image") from exc
            return
        if ext in TEXT:
            if b"\0" in head or head.lstrip().lower().startswith(
                (b"<!doctype html", b"<html", b"<script")
            ):
                raise Unsafe("Invalid text file")
            try:
                with path.open(encoding="utf-8-sig") as text:
                    while block := text.read(65536):
                        if "\0" in block:
                            raise Unsafe("Unexpected binary data")
            except UnicodeError as exc:
                raise Unsafe("Invalid text encoding") from exc
            return
        if ext == "pdf" and head.startswith(b"%PDF-"):
            f.seek(0)
            tail = b""
            while chunk := f.read(65536):
                data = tail + chunk
                if re.search(
                    rb"/(JavaScript|JS|Launch|EmbeddedFile|OpenAction|RichMedia|XFA|AA)\b",
                    data,
                    re.I,
                ):
                    raise Unsafe("Active PDF content")
                tail = data[-1024:]
            if b"%%EOF" in tail:
                return
    raise Unsafe("Unrecognized file type")


def scan(path):
    scanner = Path(os.environ["ProgramFiles"]) / "Windows Defender" / "MpCmdRun.exe"
    try:
        r = subprocess.run(
            [
                str(scanner),
                "-Scan",
                "-ScanType",
                "3",
                "-File",
                str(path),
                "-DisableRemediation",
            ],
            capture_output=True,
            timeout=300,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unsafe("Defender scan unavailable") from exc
    if r.returncode or not path.is_file():
        raise Unsafe("Defender scan did not clear the file")
