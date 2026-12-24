from fastapi.testclient import TestClient

from backend.core import Settings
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
