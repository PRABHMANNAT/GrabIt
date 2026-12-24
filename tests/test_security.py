import secrets
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from backend import privacy, safety
from backend.main import app, HOST, jobs
from backend.guard import check
from backend.core import save


@pytest.mark.parametrize(
    "suffix",
    [
        "setup.exe",
        "pack%2EZIP",
        "ab.MSI",
        "app.apk",
        "test.scr",
        "shortcut.lnk",
        "startup.bat",
        "disk.iso",
        "code.js",
    ],
)
def test_blocked_url(suffix):
    with pytest.raises(safety.Unsafe):
        check("https://example.com/" + suffix + "?file=video.mp4", False)


@pytest.mark.parametrize(
    "name,body",
    [
        ("image.jpg", b"Hello"),
        ("archive.zip", b"PK\x03\x04"),
        ("clip.mp4", b"MZdata"),
        ("note.txt", b"#!/bin/sh"),
        ("story.pdf", b"%PDF-1.5 /JavaScript %%EOF"),
        ("app.exe", b"Hello"),
    ],
)
def test_reject_untrusted_content(tmp_path, name, body):
    p = tmp_path / name
    p.write_bytes(body)
    with pytest.raises(safety.Unsafe):
        safety.validate(p)


def test_unsafe_response():
    for headers in [
        {"Content-Type": "application/x-msdownload"},
        {"Content-Disposition": 'attachment; filename="file.exe"'},
    ]:
        with pytest.raises(safety.Unsafe):
            safety.safe_response(
                SimpleNamespace(url="https://example.com/file.mp4", headers=headers)
            )


def test_scan_fails_closed(tmp_path, monkeypatch):
    p = tmp_path / "text.txt"
    p.write_text("Test")
    monkeypatch.setattr(
        safety.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=2)
    )
    with pytest.raises(safety.Unsafe):
        safety.scan(p)


def test_web_navigation_cannot_read_api():
    client = TestClient(app, base_url="http://" + HOST)
    headers = {
        "sec-fetch-site": "cross-site",
        "sec-fetch-mode": "navigate",
        "sec-fetch-dest": "document",
    }
    assert client.get("/api/jobs", headers=headers).status_code == 403


def test_pin_privacy_and_expiry(monkeypatch):
    client = TestClient(app, base_url="http://" + HOST, headers={"x-local": "1"})
    pin = str(secrets.randbelow(900000) + 100000)
    item = dict(
        title="Private title", platform="Example", url="https://example.com/video.mp4"
    )
    job = dict(
        id="one",
        created=1,
        state="done",
        item=item,
        opts={"audio": "", "quality": "best"},
        files=[{"path": "private.mp4"}],
        speed=None,
        eta=None,
        percent=100,
        error=None,
    )
    monkeypatch.setitem(jobs, "one", SimpleNamespace(data=job))
    try:
        assert client.post("/api/privacy/setup", json={"pin": pin}).json() == {
            "configured": True
        }
        assert client.post("/api/privacy/setup", json={"pin": pin}).status_code == 409
        assert (
            client.post("/api/privacy/unlock", json={"pin": "wrong"}).status_code == 403
        )
        assert "Private title" not in client.get("/api/jobs").text
        assert "example.com" not in client.get("/api/jobs").text
        assert "private.mp4" not in client.get("/api/jobs").text
        token = client.post("/api/privacy/unlock", json={"pin": pin}).json()["token"]
        header = {"x-reveal": token}
        assert client.get("/api/privacy").json()["seconds"] == 0
        deadline = privacy.tokens[token]
        assert (
            0
            < client.get("/api/privacy", headers=header).json()["seconds"]
            <= privacy.lifetime
        )
        assert privacy.tokens[token] == deadline
        assert "Private title" in client.get("/api/jobs", headers=header).text
        assert client.post("/api/jobs/one/open").status_code == 403
        client.post("/api/privacy/lock", headers=header)
        assert client.get("/api/privacy", headers=header).json()["seconds"] == 0
        privacy.tokens[token] = privacy.time.monotonic() - 1
        assert client.get("/api/privacy", headers=header).json()["seconds"] == 0
        assert "Private title" not in client.get("/api/jobs", headers=header).text
        for _ in range(5):
            assert (
                client.post("/api/privacy/unlock", json={"pin": "wrong"}).status_code
                == 403
            )
        assert client.post("/api/privacy/unlock", json={"pin": pin}).status_code == 429
    finally:
        save("privacy", None)
        privacy.attempts.clear()
        privacy.tokens.clear()
