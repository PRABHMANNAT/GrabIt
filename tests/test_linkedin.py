from backend.linkedin import embed, post


def test_public():
    url = "https://www.linkedin.com/posts/user-activity-7151241570371948544-4Gu7"
    assert embed(url).endswith("activity:7151241570371948544")
    rows, title = post(
        """<meta property="og:title" content="Author on LinkedIn"><div class="update-components-text">Hello</div><code>{"pageUrls":["https://example.com/page.jpg"]}</code><video data-sources='[{"src":"https://example.com/video.mp4"}]'></video>""",
        url,
    )
    assert [x["ext"] for x in rows] == ["mp4", "pdf", "txt", "md"]
    assert rows[-1]["body"] == "Hello"
    assert not post("<title>Sign in</title>", url)[0]
