from pathlib import Path

import pytest
from PIL import Image

from backend.core import Options, newjob
from backend.files import convert_image


@pytest.mark.parametrize(
    ("extension", "format_name"), [("jpg", "JPEG"), ("png", "PNG"), ("webp", "WEBP")]
)
def test_still_conversion(extension, format_name):
    source = Path(__file__).resolve().parents[1] / "docs" / "workspace.png"
    job = newjob({"kind": "image"}, Options(image=extension).model_dump())
    with (
        Image.open(source) as original,
        Image.open(convert_image(job, source)) as result,
    ):
        result.load()
        assert result.size == original.size
        assert result.format == format_name
        if extension == "jpg":
            assert result.mode == "RGB"
