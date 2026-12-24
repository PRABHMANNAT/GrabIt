from contextlib import nullcontext
from types import SimpleNamespace

import pytest
import requests

from backend import ranges
from backend.core import Settings
from backend.video import transfer_flags


def test_speed_defaults_and_manual_limit():
    settings = Settings()
    assert settings.concurrency == 5 and settings.limit == 0
    assert transfer_flags(0)[:2] == ["--concurrent-fragments", "8"]
    assert transfer_flags(128) == ["--limit-rate", "128K"]


@pytest.mark.parametrize("tag", ['W/"v1"', "", "no-quotes"])
def test_version_requires_strong_validator(tag):
    response = SimpleNamespace(
        status_code=200, headers={"Accept-Ranges": "bytes", "ETag": tag}
    )
    assert ranges.version(response) is None


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(ranges, "MIN_BYTES", 16)
    content = b"sample media bytes, uneven lengths"
    item = {
        "range_etag": '"v1"',
        "size": len(content),
        "url": "https://example.com/movie.mp4",
    }
    job = SimpleNamespace(
        data={"settings": {"limit": 0}}, ensure=lambda: None, update=lambda **kw: None
    )
    calls = []

    def get(url, headers, **kwargs):
        assert headers["If-Range"] == item["range_etag"]
        first, last = map(int, headers["Range"].split("=")[-1].split("-"))
        calls.append(first)
        r = requests.Response()
        r.status_code = 206
        r.url = url
        r.headers.update(
            {
                "Content-Range": f"bytes {first}-{last}/{len(content)}",
                "ETag": item["range_etag"],
            }
        )
        r._content = content[first : last + 1]
        r._content_consumed = True
        return r

    def run(request=get):
        return ranges.parallel(
            job,
            item,
            tmp_path / "movie.mp4",
            {},
            lambda _: nullcontext(SimpleNamespace(get=request)),
            0,
            1,
        )

    return run, content, calls, get, job


def test_resume_parts(source, tmp_path):
    run, content, calls, _, _ = source
    quarter = len(content) // 4
    (tmp_path / "movie.range0.part").write_bytes(content[:quarter])
    (tmp_path / "movie.range1.part").write_bytes(content[quarter : quarter + 2])
    assert run()
    assert len(calls) == 3 and 0 not in calls and quarter + 2 in calls
    assert (tmp_path / "movie.mp4").read_bytes() == content
    assert not list(tmp_path.glob("*.part"))


@pytest.mark.parametrize("failure", ["ignored", "stale", "wrong offset"])
def test_range_fallback_never_mixes_versions(source, tmp_path, failure):
    run, _, _, get, _ = source

    def broken(*args, **kwargs):
        r = get(*args, **kwargs)
        if failure == "ignored":
            r.status_code = 200
        elif failure == "stale":
            r.headers["ETag"] = '"another"'
        else:
            r.headers["Content-Range"] = "bytes 1-4/8"
        return r

    assert not run(broken)
    assert not list(tmp_path.iterdir())


def test_rate_limit_does_not_retry_as_serial(source):
    run, _, _, get, _ = source

    def limited(*args, **kwargs):
        r = get(*args, **kwargs)
        r.status_code = 429
        return r

    with pytest.raises(requests.HTTPError, match="429"):
        run(limited)


def test_speed_limit_uses_single_stream(source):
    run, _, calls, _, job = source
    job.data["settings"]["limit"] = 256
    assert not run()
    assert not calls
