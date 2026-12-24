"""Live queue exercise in a disposable SQLite profile."""

import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as tmp:
    os.environ["FETCH_HOME"] = str(Path(tmp) / "profile")
    from backend.core import Settings, db
    from backend.main import HOST, app, jobs

    url = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"

    def client():
        return TestClient(app, base_url="http://" + HOST, headers={"x-local": "1"})

    def wait(key, condition):
        for _ in range(300):
            d = jobs[key].data
            if d["state"] == "failed":
                raise RuntimeError(d["error"])
            if condition(d):
                return d
            time.sleep(0.15)
        raise TimeoutError(jobs[key].data["state"])

    with client() as c:
        config = Settings(
            folder=str(Path(tmp) / "files"), limit=160, concurrency=1
        ).model_dump()
        c.put("/api/settings", json=config).raise_for_status()
        result = c.post("/api/inspect", json=dict(url=url)).json()

        def enqueue():
            return c.post(
                "/api/jobs", json=dict(key=result["key"], indices=[0])
            ).json()[0]

        a, b = enqueue(), enqueue()
        wait(a, lambda j: j["percent"] > 0)
        assert jobs[b].data["state"] == "queued"
        c.post(f"/api/jobs/{b}/cancel").raise_for_status()
        c.post(f"/api/jobs/{a}/pause").raise_for_status()
        wait(a, lambda j: j["state"] == "paused")
        partial = jobs[a].work / "source.part"
        assert partial.stat().st_size > 0
        print("Paused", partial.stat().st_size, flush=True)
    jobs.clear()
    with client() as c:
        assert (
            jobs[a].data["state"] == "paused" and jobs[b].data["state"] == "cancelled"
        )
        c.post(f"/api/jobs/{a}/resume").raise_for_status()
        assert wait(a, lambda j: j["state"] == "done")["files"][0]["stats"]["audio"]
        c.post(f"/api/jobs/{b}/retry").raise_for_status()
        assert (
            wait(b, lambda j: j["state"] == "done")["files"][0]["stats"]["height"]
            == 540
        )
        print("Restored, resumed, cancelled, retried and verified both files")
    db.close()
