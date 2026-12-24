import pytest

from backend.gallery import Instagram, parse_gallery


def test_profile():
    assert Instagram().inspect("https://instagram.com/example/")["type"] == "Profile"


def test_gallery():
    url = "https://www.instagram.com/p/xyz/"
    assert (
        parse_gallery(
            [
                [3, "https://example.com/1.jpg", {}],
                [3, "https://example.com/2.mp4", {}],
            ],
            url,
        )["type"]
        == "Carousel"
    )
    with pytest.raises(ValueError, match="401"):
        parse_gallery([[-1, {"message": "401 Unauthorized"}]], url)
