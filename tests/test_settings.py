from fastapi.testclient import TestClient

from backend import preferences
from backend.core import Options, Settings, newjob
from backend.files import client_for
from backend.main import HOST, app
from backend.preferences import sessions
from backend.video import cookiefile

client = TestClient(app, base_url="http://" + HOST, headers={"x-local": "1"})


def test_cookie_isolation():
    payload = "# Netscape HTTP Cookie File\n.example.org\tTRUE\t/\tTRUE\t0\tname\tprivate-example-value\n.bad.org\tTRUE\t/\tTRUE\t0\tx\ty\n"
    resp = client.put("/api/sessions/example.org", content=payload)
    assert resp.json() == ["example.org"]
    assert cookiefile("https://sub.example.org/x")
    assert not cookiefile("https://bad.org/")
    with client_for("https://example.org") as s:
        assert s.cookies.get("name") == "private-example-value"
    assert "bad.org" not in (sessions / "example.org.txt").read_text()
    assert (
        "private-example-value"
        not in client.get("/api/settings").text
        + resp.text
        + client.get("/api/sessions").text
    )
    assert client.delete("/api/sessions/example.org").json() == []
    assert not cookiefile("https://example.org/")


def test_settings(tmp_path):
    data = Settings(folder=str(tmp_path / ".hidden")).model_dump()
    assert client.put("/api/settings", json=data).json() == data
    assert client.get("/api/settings").json() == data
    for template in ("..\\file", "a//b", "{platform}/../../", "{bad}"):
        assert (
            client.put("/api/settings", json={**data, "template": template}).status_code
            == 400
        )
    assert (
        client.put(
            "/api/settings", json={**data, "folder": r"\\server\share"}
        ).status_code
        == 400
    )


def test_choose_download_location(monkeypatch, tmp_path):
    old = tmp_path / "current"
    next_folder = tmp_path / "New folder"
    initial = Settings(folder=str(old), quality="720", limit=500).model_dump()
    client.put("/api/settings", json=initial).raise_for_status()
    job = newjob({"kind": "video"}, Options().model_dump())
    path = "/api/settings/browse"
    quick = path + "?save_location=true"
    monkeypatch.setattr(preferences, "choose_folder", lambda start: None)
    assert client.post(quick).json() == {"folder": None}
    assert client.get("/api/settings").json() == initial
    monkeypatch.setattr(preferences, "choose_folder", lambda start: str(next_folder))
    assert client.post(path).json() == {"folder": str(next_folder)}
    assert client.get("/api/settings").json() == initial
    expected = {**initial, "folder": str(next_folder)}
    assert client.post(quick).json() == expected
    assert client.get("/api/settings").json() == expected
    assert job.data["settings"]["folder"] == str(old)
    assert (
        newjob({"kind": "video"}, Options().model_dump()).data["settings"] == expected
    )
    monkeypatch.setattr(
        preferences, "choose_folder", lambda start: str(preferences.DATA)
    )
    assert client.post(quick).status_code == 400
    assert client.get("/api/settings").json() == expected
    with preferences.choosing:
        assert client.post(quick).status_code == 409
    assert (
        client.post(quick, headers={"origin": "https://example.com"}).status_code == 403
    )
