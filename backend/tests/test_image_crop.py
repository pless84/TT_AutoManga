"""Image crop/placement parity with the frontend (image_crop_cases.json).

The same fixture is checked by frontend/src/components/composer/imageRects.test.ts.
Run: python -m pytest backend/tests/test_image_crop.py -q
"""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from backend.render.renderer import _draw_image, image_rects  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "image_crop_cases.json"
CASES = json.loads(FIXTURE.read_text())["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_image_rects_match_fixture(case):
    (ew, eh), (iw, ih) = case["box"], case["image"]
    src, dst = image_rects(case["element"], ew, eh, iw, ih)
    assert src == pytest.approx(case["expect"]["source"], abs=1e-4)
    assert dst == pytest.approx(case["expect"]["dest"], abs=1e-4)


def _quadrants(w, h):
    """A picture with four flat colours, so a wrong crop shows in the corners."""
    img = Image.new("RGBA", (w, h))
    colours = [(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (255, 255, 0, 255)]
    for i, c in enumerate(colours):
        x0, y0 = (i % 2) * w // 2, (i // 2) * h // 2
        img.paste(c, (x0, y0, x0 + w // 2, y0 + h // 2))
    return img


@pytest.mark.parametrize("case", [c for c in CASES if all(isinstance(v, int) for v in c["box"])],
                         ids=lambda c: c["name"])
def test_draw_image_uses_the_rects(case):
    """_draw_image pastes source -> dest (before the frame clip and border).
    Within a few levels per channel, not byte for byte: the renderer may
    box-reduce a big source before LANCZOS, which shifts edge pixels slightly."""
    (ew, eh), (iw, ih) = case["box"], case["image"]
    img = _quadrants(iw, ih)
    el = {"type": "page-image", "src": "x", "frameBorderWidth": 0, **case["element"]}
    got = _draw_image(el, ew, eh, 1.0, lambda _src: img)

    (sx, sy, sw, sh), (dx, dy, dw, dh) = case["expect"]["source"], case["expect"]["dest"]
    want = Image.new("RGBA", (ew, eh), (0, 0, 0, 0))
    crop = img.crop((int(sx), int(sy), max(1, int(sx + sw)), max(1, int(sy + sh))))
    crop = crop.resize((max(1, int(round(dw))), max(1, int(round(dh)))), Image.LANCZOS)
    want.alpha_composite(crop, (int(round(dx)), int(round(dy))))
    assert got.size == want.size
    diff = ImageChops.difference(got, want)
    assert max(hi for _lo, hi in diff.getextrema()) <= 8
