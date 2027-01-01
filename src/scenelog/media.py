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
from .which import shown

CLIP_FPS, CLIP_W = 10, 960
MARK_OUT, MARK_MIN, MARK_LEAST = 6, 40, 16  # corners in a clip: this far outside the vehicle, this wide at least, none when less than this shows
WHITE, BLACK, NUMBER = 3, 7, 32  # how thick the corners and their edge are, and the side of the square with the number
NEAR_S = 0.2  # a jump to a moment that lands this close is right: as often as a video is read, and never less than
NEAR_PICTURES = 2.5  # this many pictures: in some files a jump always lands one or two beside the moment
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


def corners(box, w: int, h: int) -> tuple[int, int, int, int] | None:
    """Where the corners around ``box`` go in a clip of ``w`` x ``h``: all inside it; None when too little of the vehicle shows."""
    x1, y1, x2, y2 = max(0.0, box[0]), max(0.0, box[1]), min(float(w), box[2]), min(float(h), box[3])
    if min(x2 - x1, y2 - y1) < MARK_LEAST:
        return None
    edge = BLACK // 2 + 1
    x1, y1, x2, y2 = max(edge, x1 - MARK_OUT), max(edge, y1 - MARK_OUT), min(w - 1 - edge, x2 + MARK_OUT), min(h - 1 - edge, y2 + MARK_OUT)
    if x2 - x1 < MARK_MIN:
        x1 = min(max(edge, (x1 + x2 - MARK_MIN) / 2), w - 1 - edge - MARK_MIN)
        x2 = x1 + MARK_MIN
    return round(x1), round(y1), round(x2), round(y2)


def draw_mark(img: np.ndarray, box, number: str = "") -> None:
    """Four white corners with a black edge around ``box``, so they show on light and on dark; ``number`` in a black square."""
    at = corners(box, img.shape[1], img.shape[0])
    if at is None:
        return
    x1, y1, x2, y2 = at
    arm = max(8, min(30, (x2 - x1) // 4, (y2 - y1) // 3))
    lines = [np.array([[x, y + dy * arm], [x, y], [x + dx * arm, y]], np.int32) for x, dx in ((x1, 1), (x2, -1)) for y, dy in ((y1, 1), (y2, -1))]
    for colour, thick in ((0, BLACK), (255, WHITE)):
        cv2.polylines(img, lines, False, (colour,) * 3, thick)
    if number:  # above the corner, or inside it at the top of the picture
        top = y1 - NUMBER if y1 >= NUMBER else y1
        cv2.rectangle(img, (x1, top), (x1 + NUMBER, top + NUMBER), (0, 0, 0), -1)
        (tw, th), _ = cv2.getTextSize(number, cv2.FONT_HERSHEY_SIMPLEX, 0.9, 2)
        cv2.putText(img, number, (x1 + (NUMBER - tw) // 2, top + (NUMBER + th) // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)


def pictures_from(cap, t: float, fps: float | None = None):
    """The pictures of an open video from the moment ``t`` on, each as (its time, the picture).

    A jump in a video counts pictures, so it can land seconds away from ``t`` where their rate changes.
    When it lands right, this gives just what the jump gives and what follows. When not, it goes back far
    enough and reads on to the picture that was on the screen at ``t``. ``fps``: pictures a second, when known."""
    ask = getattr(cap, "get", {cv2.CAP_PROP_POS_MSEC: t * 1000.0}.get)  # one that cannot say where it is, is where it was asked to be
    half = 0.5 / (fps or ask(cv2.CAP_PROP_FPS) or 30.0)

    def jump(to: float):
        cap.set(cv2.CAP_PROP_POS_MSEC, to * 1000.0)
        return cap.read()

    def at() -> float:
        return ask(cv2.CAP_PROP_POS_MSEC) / 1000.0

    ok, frame = jump(t)
    near, there = max(NEAR_S, 2 * NEAR_PICTURES * half), ok
    if not ok or abs(at() - t) > near:
        back, stood = 0.0, None
        while (not ok or at() > t + half) and back < t:
            back = back * 2 or 2.0
            ok, frame = jump(max(0.0, t - back))
        while ok and at() <= t + half:
            stood = at(), frame
            ok, frame = cap.read()
        if stood and (ok or there):  # past the end of the video there is no picture
            yield (stood[0] if stood[0] >= t - near else t), stood[1]  # one that stood still for longer is still the picture at ``t``
    while ok:
        yield at(), frame
        ok, frame = cap.read()


def write_clip(cap, fps_src: float, t0: float, t1: float, tracks, shapes, path: Path, marks=()) -> None:
    """``shapes``: lines (2 points) and areas (3+ points) to draw on the clip.
    ``tracks``: people's tracks, or a function (picture, time) -> boxes of people.
    ``marks``: the vehicles to show, each as (where it is over time, number or ""), see ``which``.
    The clip plays in real time: a video with fewer pictures a second than the clip has its pictures repeated."""
    w_out = CLIP_W
    h_out = int(round(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) * w_out / cap.get(cv2.CAP_PROP_FRAME_WIDTH) / 2) * 2)
    proc = subprocess.Popen(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{w_out}x{h_out}", "-r", str(CLIP_FPS), "-i", "-", "-c:v", *H264,
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
        stdin=subprocess.PIPE)
    start = max(0.0, t0)
    t_next, step, last, coming = start, 1.0 / CLIP_FPS, None, pictures_from(cap, start, fps_src)
    polys = [np.array(s, np.int32).reshape(-1, 1, 2) for s in shapes]
    while t_next <= t1:
        got = next(coming, None)
        if got is None:
            break
        t, frame = got
        if t + 0.5 / fps_src < t_next:
            continue
        frame = blurred(frame, _people(tracks, frame, t))
        for p in polys:
            cv2.polylines(frame, [p], len(p) > 2, (40, 40, 230), 3)
        small = cv2.resize(frame, (w_out, h_out), interpolation=cv2.INTER_AREA)
        scale = np.array([w_out / frame.shape[1], h_out / frame.shape[0]] * 2)
        for box, number in shown(marks, t):
            draw_mark(small, box * scale, number)
        small = small.tobytes()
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
    got = next(pictures_from(cap, t), None)
    if got is None:
        return False
    frame = blurred(got[1], _people(tracks, got[1], t))
    for out, width, near in ((near_path(path), NEAR_W, True), (path, THUMB_W, False)):
        x1, y1, x2, y2 = context_box(box, frame.shape[1], frame.shape[0], near)
        cut = frame[y1:y2, x1:x2]
        small = cv2.resize(cut, (width, int(width / ASPECT)), interpolation=cv2.INTER_AREA if cut.shape[1] > width else cv2.INTER_CUBIC)
        tmp = path.with_name(path.stem + ".part.jpg")
        cv2.imwrite(str(tmp), small, [cv2.IMWRITE_JPEG_QUALITY, 82])
        os.replace(tmp, out)
    return True
