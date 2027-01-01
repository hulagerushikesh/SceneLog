"""Phone video: what is in the file, and how to cut an hour into parts.

A phone recording differs from MEVA's camera clips: it is one long file
(often an hour), compressed as HEVC, may be stored sideways with a "turn me"
note, may change frame rate as the light changes, may be HDR, and carries the
moment recording started. ``video_facts`` reads all of that so the run can use
the picture the right way up and on the clock it was filmed. It asks the ffmpeg
that comes with the Python packages, so nothing else has to be installed.

The files a CCTV recorder saves are read too. Those often say the start only in
their name, or (.dav) in the recorder's own clock, and some cannot be put on a
clock at all: ``trouble`` then says so.
"""
from __future__ import annotations

import datetime as dt
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

NO_LENGTH = "This file does not say how long it lasts, so SceneLog cannot put times to it. Save it again from the recorder as MP4 or AVI."
BROKEN_CLOCK = "The times inside this file are broken. Save it again from the recorder as MP4 or AVI."
JUMP_S = 5.0  # from one picture to the next: more than this, or back, and the file's clock is not to be trusted
STREAMS = {"mpegts", "mpeg"}  # .ts and .mpg: two of them can be glued together, and the second keeps its own clock
LEAST_KBIT = 8  # a second of video seldom takes less, so in any other file this little is looked into as well
DAV = "dhav"  # what ffmpeg calls a recorder's .dav file: it may leave out hours without movement, so its clock may jump
# 20261220090000, 20261220_090000, 2026-12-20 09-00-00 and the like, with no other digits against it
NAMED = re.compile(r"(?<!\d)(20\d\d)([-._]?)(\d\d)\2(\d\d)[-_. T]?(\d\d)([-._]?)(\d\d)\6(\d\d)(?!\d)")
# 20261220T033000Z, GMT20261220-033000, 2026-12-20 03-30-00 UTC: world time, not what the camera's clock showed
WORLD = re.compile(r"(?:gmt|utc)[-_. ]?20\d\d|\d{2}(?:\.\d+)?(?:z|[-_. ]?(?:gmt|utc))(?![a-z\d])", re.IGNORECASE)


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
    started_from: str = ""  # where that came from: "file", "recorder" (its clock, in a .dav) or "name"
    trouble: str = ""  # why this file cannot be used, in words for a person


def _number(text: str) -> float:
    """'29.97', or '15k' as ffmpeg writes large ones."""
    return float(text[:-1]) * 1000 if text.endswith("k") else float(text)


def _described(text: str) -> dict:
    """What ffmpeg says about a file, sorted into the file's facts and those of its first video."""
    fmt: dict = {"tags": {}}
    video: dict | None = None
    part: dict | None = fmt  # whose lines we are reading; None: a stream that is not the video
    for line in text.splitlines():
        kind = re.match(r"Input #0, (\S+), from ", line)
        if kind:
            fmt["kind"] = kind[1]
            continue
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
        length = re.match(r"  Duration: (\d+):(\d+):(\d+(?:\.\d+)?)(?:, start: (-?[\d.]+))?(?:, bitrate: (\d+) kb/s)?", line)
        if length and part is fmt:
            fmt["duration"] = int(length[1]) * 3600 + int(length[2]) * 60 + float(length[3])
            fmt["start"], fmt["kbit"] = float(length[4] or 0), int(length[5]) if length[5] else None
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


def _starts(fmt: dict, st: dict, name: str):
    """Every start the file gives, the surest first: (local time, where it comes from). iPhones write it
    with the time zone. A .dav counts its time on the recorder's own clock. Other phones often write only
    UTC 'creation_time', which is turned into this laptop's local time."""
    tags = {k.lower(): v for k, v in {**st.get("tags", {}), **fmt.get("tags", {})}.items()}
    ways = [("file", lambda: dt.datetime.fromisoformat(tags["com.apple.quicktime.creationdate"]).replace(tzinfo=None))]
    if fmt.get("kind") == DAV:
        ways.append(("recorder", lambda: dt.datetime(1970, 1, 1) + dt.timedelta(seconds=fmt["start"])))
    ways += [("name", lambda m=m: dt.datetime(*(int(m[i]) for i in (1, 3, 4, 5, 7, 8)))) for m in NAMED.finditer(name) if not WORLD.search(name)]
    ways.append(("file", lambda: dt.datetime.fromisoformat(tags["creation_time"].replace("Z", "+00:00")).astimezone().replace(tzinfo=None)))
    for where, start in ways:
        try:
            yield start(), where
        except (KeyError, ValueError, OverflowError):  # not there, or no real date
            pass


def _start(fmt: dict, st: dict, name: str = "") -> tuple[dt.datetime | None, str]:
    """The first start that can be true, and where it comes from: a recorder whose clock was never set says 1970 or 2000."""
    latest = dt.datetime.now() + dt.timedelta(days=1)
    return next(((t, where) for t, where in _starts(fmt, st, name) if dt.datetime(2010, 1, 1) <= t <= latest), (None, ""))


def _started(fmt: dict, st: dict) -> dt.datetime | None:
    return _start(fmt, st)[0]


def _clock_jumps(path: str) -> bool:
    """Whether the time of the pictures jumps somewhere in the file. Nothing is decoded: about a second for 1 GB.
    How far apart two pictures are is asked, not how many there are, so a changing picture rate is no trouble."""
    import imageio_ffmpeg

    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "warning", "-nostdin", "-copyts", "-i", str(path), "-map", "0:v:0", "-c", "copy",
           "-f", "mkvtimestamp_v2", "-"]
    with tempfile.TemporaryFile("w+", errors="replace") as said, subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=said, text=True) as p:
        before = None
        for line in p.stdout:  # every picture's time in ms; the first line is a heading
            now = int(line) if line.strip().lstrip("-").isdigit() else None
            if None not in (before, now) and now - before > JUMP_S * 1000:
                p.kill()
                return True
            before = now
        p.wait()
        said.seek(0)  # a clock that goes back is put right in what it writes, and said here
        back = (re.search(r"DTS; previous: (-?\d+), current: (-?\d+)", line) for line in said)
        return any(m and int(m[1]) - int(m[2]) > JUMP_S * 1000 for m in back)


def video_facts(path: str) -> VideoFacts:
    info = _ask(path)
    st, fmt = info["video"], info["format"]
    w, h = st["width"], st["height"]
    rot = _rotation(st)
    if rot in (90, 270):
        w, h = h, w
    avg, nominal, hdr = st["avg"], st["nominal"], st["hdr"]
    duration = fmt.get("duration", 0.0)
    started, where = _start(fmt, st, Path(path).name)
    small = fmt.get("kbit") is not None and fmt["kbit"] < LEAST_KBIT
    f = VideoFacts(path, w, h, duration, st["codec_name"], avg or nominal,
                   bool(avg and nominal and abs(avg - nominal) > 0.5), rot, hdr, started, started_from=where)
    if duration <= 0:
        f.trouble = NO_LENGTH
    elif fmt.get("kind") != DAV and (small or fmt.get("kind") in STREAMS) and _clock_jumps(path):
        f.trouble = BROKEN_CLOCK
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
