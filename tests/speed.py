"""Opt-in live test of five simultaneous downloads and parallel HTTP ranges."""

import hashlib
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
url = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"

with tempfile.TemporaryDirectory() as tmp:
    os.environ["FETCH_HOME"] = str(Path(tmp) / "profile")
    from backend.core import db
    from backend.main import HOST, app
    from backend import ranges
    from backend.guard import PublicSession

    with TestClient(app, base_url="http://" + HOST, headers={"x-local": "1"}) as c:
        defaults = c.get("/api/settings").json()
        assert defaults["concurrency"] == 5 and defaults["limit"] == 0
        defaults["folder"] = str(Path(tmp) / "files")
        c.put("/api/settings", json=defaults).raise_for_status()
        inspection = c.post("/api/inspect", json={"url": url})
        inspection.raise_for_status()
        key = inspection.json()["key"]

        def enqueue():
            result = c.post("/api/jobs", json={"key": key, "indices": [0]})
            result.raise_for_status()
            return result.json()[0]

        def collect(ids):
            peak = 0
            until = time.monotonic() + 90
            while time.monotonic() < until:
                tasks = [j for j in c.get("/api/jobs").json() if j["id"] in ids]
                peak = max(peak, sum(j["state"] == "downloading" for j in tasks))
                for task in tasks:
                    assert task["state"] != "failed", task["error"]
                if len(tasks) == len(ids) and all(j["state"] == "done" for j in tasks):
                    hashes = set()
                    for j in tasks:
                        f = j["files"][0]
                        assert Path(f["path"]).stat().st_size == f["size"] > 0
                        assert f["stats"]["height"] == 540 and f["stats"]["audio"]
                        hashes.add(
                            hashlib.sha256(Path(f["path"]).read_bytes()).digest()
                        )
                    return peak, hashes
                time.sleep(0.025)
            raise TimeoutError("Downloads did not finish")

        peak, regular = collect([enqueue() for _ in range(5)])
        print("Peak simultaneous downloads:", peak, flush=True)
        assert peak == 5 and len(regular) == 1
        responses = []
        original = PublicSession.send

        def observe(self, request, **options):
            response = original(self, request, **options)
            if "Range" in request.headers:
                responses.append(response.status_code)
            return response

        # Exercise the same path on a small public file, avoiding a large test download.
        with (
            patch.object(ranges, "MIN_BYTES", 1024**2),
            patch.object(PublicSession, "send", observe),
        ):
            _, parallel = collect([enqueue()])
        print("HTTP range responses:", responses)
        assert responses == [206] * ranges.PIECES and parallel == regular
        print("All six outputs matched byte for byte, with video and audio verified.")
    db.close()
