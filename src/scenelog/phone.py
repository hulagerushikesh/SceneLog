"""Phone video: what is in the file, and how to cut an hour into parts.

A phone recording differs from MEVA's camera clips: it is one long file
(often an hour), compressed as HEVC, may be stored sideways with a "turn me"
note, may change frame rate as the light changes, may be HDR, and carries the
moment recording started. ``video_facts`` reads all of that with ffprobe so
the run can use the picture the right way up and on the clock it was filmed.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
from dataclasses import dataclass, field


@dataclass
class VideoFacts:
    path: str
    width: int  # as shown, after turning
    height: int
    duration_s: float
    codec: str
    fps: float  # average
    variable_fps: bool
    rotation: int  # degrees the file asks to be turned
    hdr: bool
    started: dt.datetime | None  # local time recording started, when the file says
    warnings: list[str] = field(default_factory=list)


def _ffprobe(path: str) -> dict:
    exe = shutil.which("ffprobe")
    if not exe:
        raise RuntimeError("ffprobe is needed to read phone video (it comes with ffmpeg)")
    out = subprocess.run([exe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def _rate(s: str | None) -> float:
    if not s or s in ("0/0", "0"):
        return 0.0
    a, _, b = s.partition("/")
    return float(a) / float(b or 1)


def _rotation(st: dict) -> int:
    rot = 0
    for sd in st.get("side_data_list", []):
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    if not rot and "rotate" in st.get("tags", {}):
        rot = int(st["tags"]["rotate"])
    return rot % 360


def _started(fmt: dict, st: dict) -> dt.datetime | None:
    """Local start time. iPhones write it with the time zone; other phones often
    write only UTC 'creation_time', which is turned into this laptop's local time."""
    tags = {k.lower(): v for k, v in {**st.get("tags", {}), **fmt.get("tags", {})}.items()}
    apple = tags.get("com.apple.quicktime.creationdate")
    if apple:
        try:
            return dt.datetime.fromisoformat(apple).replace(tzinfo=None)
        except ValueError:
            pass
    utc = tags.get("creation_time")
    if utc:
        try:
            t = dt.datetime.fromisoformat(utc.replace("Z", "+00:00"))
            return t.astimezone().replace(tzinfo=None)
        except ValueError:
            pass
    return None


def video_facts(path: str) -> VideoFacts:
    info = _ffprobe(path)
    st = next(s for s in info["streams"] if s.get("codec_type") == "video")
    fmt = info.get("format", {})
    w, h = int(st["width"]), int(st["height"])
    rot = _rotation(st)
    if rot in (90, 270):
        w, h = h, w
    avg, nominal = _rate(st.get("avg_frame_rate")), _rate(st.get("r_frame_rate"))
    duration = float(st.get("duration") or fmt.get("duration") or 0.0)
    hdr = st.get("color_transfer") in ("smpte2084", "arib-std-b67")
    f = VideoFacts(path, w, h, duration, st.get("codec_name", "?"), avg or nominal,
                   bool(avg and nominal and abs(avg - nominal) > 0.5), rot, hdr, _started(fmt, st))
    if h > w:
        f.warnings.append("the video is upright (portrait); sideways (landscape) shows more of a car park")
    if max(w, h) > 1920:
        f.warnings.append(f"the video is {w}x{h}; 1080p is enough and much quicker to read")
    if hdr:
        f.warnings.append("the video is HDR; colours may look washed out (it still runs)")
    if duration < 30 * 60:
        f.warnings.append(f"the video is only {duration / 60:.0f} minutes; about an hour is needed for 6 complete visits")
    if f.started is None:
        f.warnings.append("the file does not say when recording started; give the start time by hand")
    return f


def parts(duration_s: float, part_s: float = 300.0) -> list[tuple[float, float]]:
    """(start, length) of each part; a last scrap under 10 s is added to the part before."""
    out, t = [], 0.0
    while t < duration_s - 1e-6:
        n = min(part_s, duration_s - t)
        if out and n < 10.0:
            s, ln = out[-1]
            out[-1] = (s, ln + n)
        else:
            out.append((t, n))
        t += part_s
    return out
