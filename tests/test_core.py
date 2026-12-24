import socket

import pytest

from backend.core import Options, clean, destination, error, platform
from backend.guard import check, resolve
from backend.video import formats, selection


def test_platform():
    assert platform("https://youtu.be/a") == "YouTube"
    assert platform("https://www.instagram.com/reel/a") == "Instagram"
    assert platform("https://notyoutube.com") != "YouTube"


@pytest.mark.parametrize(
    "url",
    [
        "file:///c:/a",
        "http://localhost",
        "http://127.1/",
        "http://[::1]",
        "https://10.0.0.2",
        "http://169.254.169.254/",
        "https://u@one.com",
        "http://[::ffff:192.168.0.1]",
        "https://netflix.com/a",
        "http://0x7f000001/",
    ],
)
def test_block(url):
    with pytest.raises((ValueError, socket.gaierror)):
        check(url)


def test_dns(monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *a, **k: [(0, 0, 0, 0, (ip, 80)) for ip in ("8.8.8.8", "192.168.1.4")],
    )
    with pytest.raises(ValueError):
        resolve("example.com", 80)


def test_names(tmp_path):
    assert clean("CON.txt") == "_CON.txt"
    assert clean("हिंदी ਪੰਜਾਬੀ 😀") == "हिंदी ਪੰਜਾਬੀ 😀"
    assert clean("a?b*.") == "a_b_"
    path = destination(
        dict(folder=str(tmp_path), template="{platform}/{title}"),
        dict(platform="../", title="😃" * 200),
        "mp4",
    )
    assert path.is_relative_to(tmp_path) and len(str(path).encode("utf-16-le")) < 480


def test_formats():
    fs, a = formats(
        dict(
            formats=[
                dict(height=1080, format_id="v", acodec="none"),
                dict(format_id="a", vcodec="none"),
                dict(height=4320, format_note="AI-upscaled"),
                dict(height=2160, has_drm=True),
            ]
        )
    )
    assert (
        a
        and len(fs) == 1
        and selection(dict(formats=fs), Options(quality="1080").model_dump()) == "v+a"
    )
    with pytest.raises(ValueError):
        selection(dict(formats=fs), Options(quality="720").model_dump())


@pytest.mark.parametrize(
    "reason,expected",
    [
        ("429", "Rate limited"),
        ("requires login", "Login needed"),
        ("404", "Deleted"),
        ("private", "This post"),
        ("DRM", "DRM"),
        ("geo restricted", "Region"),
        ("no space", "Disk full"),
        ("getaddrinfo", "No internet"),
        ("outdated", "Engine"),
        ("unsupported", "Unsupported"),
    ],
)
def test_errors(reason, expected):
    assert error(reason)["message"].startswith(expected)
    assert "secret" not in error("Cookie: secret")["details"]
