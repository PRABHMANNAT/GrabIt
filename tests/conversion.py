"""Run the full local conversion queue against a CC0 video in an isolated profile."""

import hashlib
import os
import secrets
import sys
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
url = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"
with tempfile.TemporaryDirectory() as tmp:
    os.environ["FETCH_HOME"] = str(Path(tmp) / "profile")
    from backend import privacy
    from backend.core import Settings, db, save
    from backend.main import HOST, app

    save("settings", Settings(folder=str(Path(tmp) / "downloads")).model_dump())
    with TestClient(app, base_url="http://" + HOST, headers={"x-local": "1"}) as c:

        def post(route, data):
            r = c.post("/api/" + route, json=data)
            r.raise_for_status()
            return r.json()

        def wait(key):
            until = time.monotonic() + 120
            while time.monotonic() < until:
                job = next(j for j in c.get("/api/jobs").json() if j["id"] == key)
                assert job["state"] != "failed", job["error"]
                if job["state"] == "done":
                    return job["files"][0]
                time.sleep(0.15)
            raise TimeoutError(key)

        key = post("inspect", {"url": url})["key"]
        source = post("jobs", {"key": key, "indices": [0]})[0]
        original = wait(source)
        path = Path(original["path"])
        digest = hashlib.sha256(path.read_bytes()).digest()
        route = "library/" + source + "/convert"
        assert (
            c.post("/api/" + route + "?index=-1", json={"mode": "mp4"}).status_code
            == 404
        )
        assert c.post("/api/" + route, json={"mode": "exe"}).status_code == 422
        assert (
            c.post("/api/" + route, json={"mode": "mp4", "quality": "720"}).status_code
            == 400
        )
        smaller = wait(post(route, {"mode": "mp4", "quality": "360"}))
        assert (
            smaller["stats"]["height"] == 360
            and smaller["stats"]["width"] == 640
            and smaller["stats"]["audio"]
        )
        outputs = {}
        for fmt in (
            "mp4",
            "mov",
            "webm",
            "mkv",
            "wav",
            "flac",
            "mp3",
            "opus",
            "m4a",
            "original",
            "mute",
        ):
            video = fmt in ("mp4", "mov", "webm", "mkv", "mute")
            options = (
                {"mode": "mp4" if fmt == "mute" else fmt, "mute": fmt == "mute"}
                if video
                else {"audio": fmt, "bitrate": 128}
            )
            outputs[fmt] = post(
                route,
                dict(
                    **options,
                    strip_tags=True,
                    filename="../copy",
                    end=1 if fmt in ("mov", "webm", "wav") else 0,
                ),
            )
        for fmt, key in outputs.items():
            file = wait(key)
            p = Path(file["path"])
            assert p.parent == path.parent and p != path and file["size"] > 0
            stats = file["stats"]
            assert bool(stats["audio"]) == (fmt != "mute")
            if stats["audio"]:
                assert stats["sample_rate"] and stats["channels"]
            if fmt in ("mp4", "mov", "mkv", "webm", "mute"):
                assert stats["height"] == original["stats"]["height"]
                assert stats["video"] == ("vp9" if fmt == "webm" else "h264")
            else:
                assert not stats["video"]
                assert stats["audio"] == {
                    "m4a": "aac",
                    "wav": "pcm_s16le",
                    "original": original["stats"]["audio"],
                }.get(fmt, fmt)
            if fmt in ("mov", "webm", "wav"):
                assert 0.85 < stats["duration"] < 1.2
            print(fmt, stats, flush=True)
        assert hashlib.sha256(path.read_bytes()).digest() == digest
        privacy.initialize(str(100000 + secrets.randbelow(900000)))
        assert c.post("/api/" + route, json={"audio": "wav"}).status_code == 403
        assert all(not j["files"] for j in c.get("/api/jobs").json())
    db.close()
