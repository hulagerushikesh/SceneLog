"""Has the camera moved? Compare each moment's view with the camera's home view.

A gate line is drawn on the screen, so it only means "this spot on the road"
while the camera points where it did when the line was drawn. Some cameras
pan and zoom (MEVA's G339 patrols). Each sampled frame is shrunk to a tiny
picture of its edges (edges change little with sunlight and shadows) and
compared with the same picture of the home view. A low match means the
camera is looking somewhere else, and the gate log pauses.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter

SMALL = (160, 90)


def edges(frame: np.ndarray) -> np.ndarray:
    """Tiny, blurred edge picture of a frame, zero mean and unit spread."""
    im = Image.fromarray(frame).convert("L").resize(SMALL, Image.BILINEAR).filter(ImageFilter.GaussianBlur(1))
    a = np.asarray(im, dtype=np.float32)
    gx = np.zeros_like(a)
    gy = np.zeros_like(a)
    gx[:, 1:-1] = a[:, 2:] - a[:, :-2]
    gy[1:-1, :] = a[2:, :] - a[:-2, :]
    g = np.hypot(gx, gy)
    g -= g.mean()
    return g / (g.std() + 1e-6)


def match(a: np.ndarray, ref: np.ndarray) -> float:
    """Correlation between two edge pictures: about 1 for the same view."""
    return float((a * ref).mean())


def view_scores(video: str, ref: np.ndarray, fps: float = 2.0) -> tuple[np.ndarray, np.ndarray]:
    import imageio_ffmpeg

    gen = imageio_ffmpeg.read_frames(video, output_params=["-vf", f"fps={fps},scale=320:-2"])
    meta = next(gen)
    w, h = meta["size"]
    times, scores = [], []
    for n, buf in enumerate(gen):
        f = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)
        times.append(n / fps)
        scores.append(match(edges(f), ref))
    gen.close()
    return np.array(times), np.array(scores)


def off_view_spans(times: np.ndarray, scores: np.ndarray, threshold: float,
                   margin_s: float = 1.0) -> list[tuple[float, float]]:
    """Time spans when the view does not match home, widened by ``margin_s``."""
    spans = []
    for t, s in zip(times, scores):
        if s >= threshold:
            continue
        lo, hi = t - margin_s, t + margin_s
        if spans and lo <= spans[-1][1]:
            spans[-1] = (spans[-1][0], hi)
        else:
            spans.append((lo, hi))
    return spans
