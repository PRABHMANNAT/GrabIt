from fastapi.testclient import TestClient
from backend import main
from backend.core import newjob, Options

client = TestClient(main.app, base_url="http://" + main.HOST, headers={"x-local": "1"})


def entry(state):
    j = newjob(
        dict(
            id="1",
            platform="Example",
            title="Media",
            url="https://example.org/test.mp4",
            engine="direct",
        ),
        Options().model_dump(),
    )
    j.update(state=state)
    main.jobs[j.id] = j
    return j


def test_group_transitions(monkeypatch):
    monkeypatch.setattr(main, "jobs", {})
    states = ["queued", "queued", "failed", "done", "cancelled"]
    items = [entry(s) for s in states]
    for operation, count in (("pause", 2), ("pause", 0), ("resume", 2), ("retry", 1)):
        assert client.post("/api/queue/" + operation).json() == count
    assert [j.data["state"] for j in items] == ["queued"] * 3 + ["done", "cancelled"]
