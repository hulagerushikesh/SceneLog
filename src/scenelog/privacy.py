"""Blur people's heads in any image that might be published.

MEVA's licence does not cover the privacy of the people filmed, so every
still, thumbnail or demo frame that leaves the laptop has heads blurred.
Faces in these wide outdoor views are often only a few pixels, too small for
a face detector to be trusted, so SceneLog blurs the top part of every person
box instead (no extra model needed). Blurring too much is preferred to too
little.
"""
from __future__ import annotations

from PIL import Image, ImageFilter

HEAD_SHARE = 0.30  # top share of a person box treated as the head
WIDEN = 0.15  # extra width per side, for heads turned sideways
MIN_RADIUS = 4


def head_region(box, image_wh, head_share: float = HEAD_SHARE, widen: float = WIDEN):
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    W, H = image_wh
    return (
        int(max(0, x1 - widen * w)),
        int(max(0, y1 - 0.05 * h)),
        int(min(W, x2 + widen * w)),
        int(min(H, y1 + head_share * h)),
    )


def blur_heads(image: Image.Image, person_boxes) -> Image.Image:
    """Return a copy with every person's head region strongly blurred."""
    out = image.copy()
    for box in person_boxes:
        r = head_region(box, out.size)
        if r[2] <= r[0] or r[3] <= r[1]:
            continue
        patch = out.crop(r)
        radius = max(MIN_RADIUS, (r[2] - r[0]) // 3)
        out.paste(patch.filter(ImageFilter.GaussianBlur(radius)), r[:2])
    return out
