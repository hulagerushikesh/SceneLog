"""Cut the three still frames the vision-language model looks at.

For a candidate at time t: frames at t-2 s, t and t+2 s from the full-size
video, cropped around the vehicle (and the person, if any) with a margin of
half the box size on each side, then shrunk so the longest side is at most
448 pixels. Settings are fixed in docs/MODEL_CHOICE.md.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

OFFSETS_S = (-2.0, 0.0, 2.0)
MARGIN = 0.5
MAX_SIDE = 448


def crop_box(
    box: tuple[float, float, float, float],
    frame_wh: tuple[int, int],
    extra: tuple[float, float, float, float] | None = None,
    margin: float = MARGIN,
) -> tuple[int, int, int, int]:
    """Grow ``box`` (joined with ``extra``) by ``margin`` per side, clip to the frame."""
    x1, y1, x2, y2 = box
    if extra is not None:
        x1, y1 = min(x1, extra[0]), min(y1, extra[1])
        x2, y2 = max(x2, extra[2]), max(y2, extra[3])
    w, h = x2 - x1, y2 - y1
    fw, fh = frame_wh
    return (
        int(max(0, np.floor(x1 - margin * w))),
        int(max(0, np.floor(y1 - margin * h))),
        int(min(fw, np.ceil(x2 + margin * w))),
        int(min(fh, np.ceil(y2 + margin * h))),
    )


def shrink(image: Image.Image, max_side: int = MAX_SIDE) -> Image.Image:
    w, h = image.size
    scale = max_side / max(w, h)
    if scale >= 1:
        return image
    return image.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.BILINEAR)


def frame_at(video: str, t: float, frame_wh: tuple[int, int]) -> np.ndarray:
    """One full-size RGB frame at ``t`` seconds (clamped to the start)."""
    import imageio_ffmpeg

    w, h = frame_wh
    gen = imageio_ffmpeg.read_frames(
        video, input_params=["-ss", f"{max(0.0, t):.3f}"], output_params=["-frames:v", "1"]
    )
    try:
        next(gen)
        buf = next(gen)
    finally:
        gen.close()
    return np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)


def event_stills(
    video: str, t: float, frame_wh: tuple[int, int],
    box: tuple[float, float, float, float],
    extra: tuple[float, float, float, float] | None = None,
    offsets_s: tuple[float, ...] = OFFSETS_S,
) -> list[Image.Image]:
    x1, y1, x2, y2 = crop_box(box, frame_wh, extra)
    out = []
    for dt in offsets_s:
        try:
            frame = frame_at(video, t + dt, frame_wh)
        except StopIteration:  # asked past the end of the clip: repeat the last frame
            if not out:
                raise
            out.append(out[-1])
            continue
        out.append(shrink(Image.fromarray(frame[y1:y2, x1:x2])))
    return out
