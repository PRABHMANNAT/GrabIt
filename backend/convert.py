"""Only reprocess files issued by the local publisher."""

from pathlib import Path

from fastapi import HTTPException

from .core import inside, newjob
from .files import convert_image
from .safety import IMAGES, MEDIA, scan, validate
from .video import transform


def conversion(source, index, opts):
    if (
        not source
        or source.data["state"] != "done"
        or not 0 <= index < len(source.data["files"])
    ):
        raise HTTPException(404, "Choose a completed file.")
    data = source.data
    file = data["files"][index]
    path = Path(file["path"])
    ext = path.suffix[1:].lower()
    stats = file.get("stats") or {}
    is_image = ext in IMAGES
    valid = (
        opts.image
        if is_image
        else ext in MEDIA
        and (
            stats.get("audio")
            if opts.audio
            else stats.get("video") and opts.mode != "max"
        )
    )
    if opts.quality != "best":
        height = int(opts.quality)
        if (
            opts.audio
            or is_image
            or height not in (144, 240, 360, 480, 720, 1080, 1440, 2160)
            or height >= (stats.get("height") or 0)
        ):
            raise HTTPException(400, "Choose a smaller video resolution.")
    if (
        not valid
        or (stats.get("duration") and opts.start >= stats["duration"])
        or (opts.end and opts.end <= opts.start)
    ):
        raise HTTPException(400, "Choose a supported output format and clip range.")
    item = data["item"]
    converted = {
        "engine": "convert",
        "id": item["id"],
        "platform": item["platform"],
        "title": item["title"],
        "author": item.get("author"),
        "url": item.get("source", item["url"]),
        "kind": "image" if is_image else "video" if stats.get("video") else "audio",
        "audio": bool(stats.get("audio")),
        "local_path": str(path),
        "local_root": data["settings"]["folder"],
    }
    return newjob(converted, opts.model_dump())


def convert(job):
    item = job.data["item"]
    path = inside(Path(item["local_root"]), Path(item["local_path"]))
    if path.is_symlink() or not path.is_file():
        raise ValueError("Conversion source missing")
    validate(path)
    scan(path)
    job.ensure()
    job.update(state="merging", percent=0)
    result = (
        convert_image(job, path) if item["kind"] == "image" else transform(job, path)
    )
    return [inside(job.work, result)]
