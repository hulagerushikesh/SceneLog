"""Pictures and short clips of a moment, with every person's head blurred.

Used by the search and alerts pages (made in advance) and by the app (made
when a diary line is opened, then kept).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image

from .moments import AFTER_S, BEFORE_S  # noqa: F401 - how far a clip runs around its moment
from .privacy import blur_heads
from .redact import boxes_from_tracks

CLIP_FPS, CLIP_W = 10, 960
THUMB_W, MIN_W, ASPECT = 480, 560, 1.6
NEAR_W, NEAR_MIN_W = 256, 96  # the close-up: only the vehicle or person itself
# a Mac writes H.264 by itself, so the app needs no encoder of its own (the usual one is under the GPL)
H264 = (["h264_videotoolbox", "-allow_sw", "1", "-q:v", "65"] if sys.platform == "darwin"
        else ["libx264", "-preset", "veryfast", "-crf", "26"])


def context_box(box, fw, fh, near=False):
    """The part of the picture around ``box``, wide enough to see where it is, or ``near``: little more than the box."""
    x1, y1, x2, y2 = box
    if near:  # the part of the box inside the picture, so one that is half out of view still fills the close-up
        x1, x2, y1, y2 = max(0, x1), min(fw, x2), max(0, y1), min(fh, y2)
        w = min(max(NEAR_MIN_W, (x2 - x1) * 1.2, (y2 - y1) * 1.2 * ASPECT), fw, fh * ASPECT)
    else:
        w = min(max(MIN_W, (x2 - x1) * 2.2), fw, fh * ASPECT)
    h = w / ASPECT
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    left = min(max(0, cx - w / 2), fw - w)
    top = min(max(0, cy - h / 2), fh - h)
    return int(left), int(top), int(left + w), int(top + h)


def blurred(frame_bgr: np.ndarray, persons) -> np.ndarray:
    if not persons:
        return frame_bgr
    img = Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    return cv2.cvtColor(np.asarray(blur_heads(img, persons)), cv2.COLOR_RGB2BGR)


def _people(tracks, frame_bgr: np.ndarray, t: float):
    """Who to blur: from saved tracks, or from a function that also looks at the picture itself."""
    return tracks(frame_bgr, t) if callable(tracks) else boxes_from_tracks(tracks, t)


def write_clip(cap, fps_src: float, t0: float, t1: float, tracks, shapes, path: Path) -> None:
    """``shapes``: lines (2 points) and areas (3+ points) to draw on the clip.
    ``tracks``: people's tracks, or a function (picture, time) -> boxes of people.
    The clip plays in real time: a video with fewer pictures a second than the clip has its pictures repeated."""
    w_out = CLIP_W
    h_out = int(round(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) * w_out / cap.get(cv2.CAP_PROP_FRAME_WIDTH) / 2) * 2)
    proc = subprocess.Popen(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{w_out}x{h_out}", "-r", str(CLIP_FPS), "-i", "-", "-c:v", *H264,
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
        stdin=subprocess.PIPE)
    start = max(0.0, t0)
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000.0)
    t_next, step, last = start, 1.0 / CLIP_FPS, None
    polys = [np.array(s, np.int32).reshape(-1, 1, 2) for s in shapes]
    while t_next <= t1:
        ok, frame = cap.read()
        if not ok:
            break
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        if t + 0.5 / fps_src < t_next:
            continue
        frame = blurred(frame, _people(tracks, frame, t))
        for p in polys:
            cv2.polylines(frame, [p], len(p) > 2, (40, 40, 230), 3)
        small = cv2.resize(frame, (w_out, h_out), interpolation=cv2.INTER_AREA).tobytes()
        while t_next <= min(t1, t + 0.5 / fps_src):
            proc.stdin.write(last if last and t_next < t - 0.5 / fps_src else small)  # nothing new until this picture: the one before stays
            t_next += step
        last = small
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {path}")


def near_path(path: Path) -> Path:
    return path.with_name(path.stem + ".near.jpg")


def write_thumb(cap, t: float, box, tracks, path: Path) -> bool:
    """A picture of the moment ``t``, cut around ``box``, and a close-up beside it; False when the frame cannot be read."""
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
    ok, frame = cap.read()
    if not ok:
        return False
    frame = blurred(frame, _people(tracks, frame, t))
    for out, width, near in ((near_path(path), NEAR_W, True), (path, THUMB_W, False)):
        x1, y1, x2, y2 = context_box(box, frame.shape[1], frame.shape[0], near)
        cut = frame[y1:y2, x1:x2]
        small = cv2.resize(cut, (width, int(width / ASPECT)), interpolation=cv2.INTER_AREA if cut.shape[1] > width else cv2.INTER_CUBIC)
        tmp = path.with_name(path.stem + ".part.jpg")
        cv2.imwrite(str(tmp), small, [cv2.IMWRITE_JPEG_QUALITY, 82])
        os.replace(tmp, out)
    return True
