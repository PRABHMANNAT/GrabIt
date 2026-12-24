"""Bounded, resumable byte ranges for large, versioned direct downloads."""

import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .safety import safe_prefix, safe_response

MIN_BYTES = 8 * 1024 * 1024
BLOCK = 256 * 1024
PIECES = 4


def version(response):
    h = response.headers
    tag = h.get("ETag", "")
    if (
        response.status_code == 200
        and h.get("Accept-Ranges", "").lower() == "bytes"
        and h.get("Content-Encoding", "identity").lower() == "identity"
        and len(tag) > 2
        and tag.startswith('"')
        and tag.endswith('"')
    ):
        return tag
    return None


class RangeUnavailable(Exception):
    """The origin no longer guarantees that the ranges refer to the same bytes."""


def parallel(job, item, target, headers, client_for, index, count):
    size = item.get("size") or 0
    tag = item.get("range_etag")
    if not tag or size < MIN_BYTES or job.data["settings"]["limit"]:
        return False
    # Each job has a private work directory and immutable item metadata. A
    # completed piece is reusable on resume without a second network request.
    parts = [target.with_suffix(f".range{i}.part") for i in range(PIECES)]
    offsets = [p.stat().st_size if p.exists() else 0 for p in parts]
    initial = sum(offsets)
    stop = threading.Event()
    mutex = threading.Lock()
    start = last = time.monotonic()

    def read_piece(i):
        nonlocal last
        left = size * i // PIECES
        right = size * (i + 1) // PIECES
        pos = left + offsets[i]
        if pos == right or stop.is_set():
            return
        if pos > right:
            raise RangeUnavailable()
        job.ensure()
        extra = {"Range": f"bytes={pos}-{right - 1}", "If-Range": tag}
        with (
            client_for(item.get("source", item["url"])) as s,
            s.get(
                item["url"], headers={**headers, **extra}, timeout=25, stream=True
            ) as r,
        ):
            safe_response(r)
            if r.status_code in (200, 412, 416):
                raise RangeUnavailable()
            r.raise_for_status()
            if (
                r.status_code != 206
                or r.headers.get("Content-Range") != f"bytes {pos}-{right - 1}/{size}"
                or r.headers.get("ETag") != tag
                or r.headers.get("Content-Encoding", "identity").lower() != "identity"
                or "html" in r.headers.get("Content-Type", "").lower()
            ):
                raise RangeUnavailable()
            with parts[i].open("ab") as f:
                for chunk in r.iter_content(BLOCK):
                    job.ensure()
                    if stop.is_set():
                        return
                    if pos + len(chunk) > right:
                        raise RangeUnavailable()
                    if pos == 0:
                        safe_prefix(chunk)
                    f.write(chunk)
                    pos += len(chunk)
                    with mutex:
                        offsets[i] += len(chunk)
                        now = time.monotonic()
                        if now - last >= 0.35:
                            done = sum(offsets)
                            speed = (done - initial) / (now - start)
                            job.update(
                                percent=100 * (index + done / size) / count,
                                speed=speed,
                                eta=(size - done) / speed if speed else None,
                            )
                            last = now
            if pos != right:
                raise RuntimeError("Connection ended early")

    def fetch(i):
        try:
            read_piece(i)
        except Exception:
            stop.set()
            raise

    with ThreadPoolExecutor(max_workers=PIECES) as pool:
        results = [pool.submit(fetch, i) for i in range(PIECES)]
    job.ensure()
    # Safety, rate-limit and network errors must never become a serial retry.
    fallback = False
    for result in results:
        try:
            result.result()
        except RangeUnavailable:
            fallback = True
    if not fallback:
        if sum(offsets) != size:
            raise RuntimeError("Connection ended early")
        with target.with_suffix(".assembling").open("wb") as out:
            for part in parts:
                job.ensure()
                with part.open("rb") as src:
                    shutil.copyfileobj(src, out, length=1024 * 1024)
        job.ensure()
        target.with_suffix(".assembling").replace(target)
    for p in parts:
        p.unlink(missing_ok=True)
    return not fallback
