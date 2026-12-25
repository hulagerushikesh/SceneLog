"""Phone video: what is in the file, and how to cut an hour into parts.

A phone recording differs from MEVA's camera clips: it is one long file
(often an hour), compressed as HEVC, may be stored sideways with a "turn me"
note, may change frame rate as the light changes, may be HDR, and carries the
moment recording started. ``video_facts`` reads all of that so the run can use
the picture the right way up and on the clock it was filmed. It asks the ffmpeg
that comes with the Python packages, so nothing else has to be installed.
"""
from __future__ import annotations

import datetime as dt
import re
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


def _number(text: str) -> float:
    """'29.97', or '15k' as ffmpeg writes large ones."""
    return float(text[:-1]) * 1000 if text.endswith("k") else float(text)


def _described(text: str) -> dict:
    """What ffmpeg says about a file, sorted into the file's facts and those of its first video."""
    fmt: dict = {"tags": {}}
    video: dict | None = None
    part: dict | None = fmt  # whose lines we are reading; None: a stream that is not the video
    for line in text.splitlines():
        stream = re.match(r"\s*Stream #\S+: (\w+): (.*)", line)
        if stream:
            part = None
            if stream[1] == "Video" and video is None and "(attached pic)" not in line:
                about = stream[2]
                size = re.search(r", (\d+)x(\d+)[ ,]", about + ",")
                if size:
                    fps, tbr = (re.search(rf", ([\d.]+k?) {unit}\b", about) for unit in ("fps", "tbr"))
                    video = part = {"codec_name": about.split()[0].strip(","), "width": int(size[1]), "height": int(size[2]),
                                    "avg": _number(fps[1]) if fps else 0.0, "nominal": _number(tbr[1]) if tbr else 0.0,
                                    "hdr": bool(re.search(r"\b(smpte2084|arib-std-b67)\b", about)),
                                    "side_data_list": [], "tags": {}}
            continue
        length = re.match(r"  Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", line)
        if length and part is fmt:
            fmt["duration"] = int(length[1]) * 3600 + int(length[2]) * 60 + float(length[3])
            continue
        turned = re.match(r"\s+Display ?Matrix: rotation of (-?[\d.]+) degrees", line, re.IGNORECASE)
        if turned and part is not None and part is not fmt:
            part["side_data_list"].append({"rotation": turned[1]})
            continue
        tag = re.match(r"\s{4,}([\w.-]+)\s*: (.*)", line)
        if tag and part is not None:
            part["tags"].setdefault(tag[1], tag[2].strip())
    if video is None:
        raise RuntimeError("no video could be read from this file")
    return {"format": fmt, "video": video}


def _ask(path: str) -> dict:
    import imageio_ffmpeg

    # ffmpeg ends with "no output file", which is fine: it has described the file by then
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-nostdin", "-i", str(path)], capture_output=True)
    return _described(r.stderr.decode("utf-8", "replace"))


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
    info = _ask(path)
    st, fmt = info["video"], info["format"]
    w, h = st["width"], st["height"]
    rot = _rotation(st)
    if rot in (90, 270):
        w, h = h, w
    avg, nominal, hdr = st["avg"], st["nominal"], st["hdr"]
    duration = fmt.get("duration", 0.0)
    f = VideoFacts(path, w, h, duration, st["codec_name"], avg or nominal,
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
