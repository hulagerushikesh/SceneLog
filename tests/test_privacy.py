import numpy as np
from PIL import Image

from scenelog.privacy import blur_heads, head_region


def test_head_region_is_top_of_box_and_clipped():
    assert head_region((100, 100, 140, 200), (1920, 1080)) == (94, 95, 146, 130)
    assert head_region((0, 0, 40, 100), (1920, 1080))[:2] == (0, 0)


def test_blur_changes_head_and_leaves_rest():
    rng = np.random.default_rng(0)
    img = Image.fromarray(rng.integers(0, 255, (300, 300, 3), dtype=np.uint8))
    out = blur_heads(img, [(100, 100, 160, 260)])
    a, b = np.asarray(img).astype(int), np.asarray(out).astype(int)
    head = (slice(100, 140), slice(100, 160))
    assert np.abs(a[head] - b[head]).mean() > 20  # noise got smoothed
    assert (a[250:, :] == b[250:, :]).all()  # below the head untouched
