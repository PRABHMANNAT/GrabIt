from fastapi.testclient import TestClient

from backend.files import extension
from backend.main import HOST, app
from backend.web import discovered, parse


def test_parse():
    html = """<video src="file.mp4"/><source src="stream.m3u8"><audio src="sound.mp3"></audio><img src="a.jpg" srcset="b.jpg 1200w, c.png 400w"><meta property="og:video" content="/watch.webm"><meta property="og:image" content="art.png"><a href="brochure.pdf">help</a><script type="application/ld+json">{"@type":"ImageObject","contentUrl":"/poster.jpg"}</script>"""
    items = parse(html, "https://example.com/")
    assert len(items) == 10
    assert sum(it["engine"] == "video" for it in items) == 1
    assert discovered("file:///c:/test", "https://example.com/") is None
    assert extension("https://example.com/1", "video/mp4") == "mp4"


def test_headers():
    client = TestClient(app, base_url="http://" + HOST)
    assert client.get("/api/jobs").status_code == 200
    assert client.get("/api/jobs", headers={"host": "example.org"}).status_code == 403
    assert (
        client.get(
            "/api/settings", headers={"origin": "https://example.org"}
        ).status_code
        == 403
    )
    assert client.post("/api/jobs", json={}).status_code == 403


def test_private_redirect_is_rejected_before_connect(monkeypatch):
    import pytest
    import requests

    from backend.guard import session

    def redirect(self, request, **kwargs):
        assert request.url == "https://8.8.8.8/"
        response = requests.Response()
        response.status_code = 302
        response.headers["Location"] = "http://127.0.0.1/private"
        response.url = request.url
        response.request = request
        response._content = b""
        response._content_consumed = True
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", redirect)
    with session() as s, pytest.raises(ValueError, match="Blocked"):
        s.get("https://8.8.8.8/")
