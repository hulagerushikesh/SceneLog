"""Set up a camera from the app: choose a video, look at a still, draw where to look.

Turns what was drawn on the still into the same scene settings the runs have
always used (``scenelog.scene``), and says in plain words what is wrong when a
drawing cannot work. Stills shown for drawing have heads blurred too.
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import numpy as np

from .alerts import clock_s
from .phone import VideoFacts, video_facts

VIDEO = {".mov", ".mp4", ".m4v", ".avi", ".mkv", ".dav", ".ts", ".mpg", ".asf"}
UNREADABLE = "SceneLog cannot read this file. It may have been cut off while copying. Copy it again, or save it from the recorder as MP4 or AVI."
SAME_TIME = "Some of these videos were filmed at the same time, so they are not from one camera. Choose the videos of one camera."
SAME_TIME_S = 60.0  # recorders let one file run a little into the next; of a short file at most half
KINDS = {"vehicle", "person"}
EDGE_SHARE = 0.02  # a corner this close to the picture's edge means "up to the edge"
MIN_LINE_PX, MIN_AREA_SHARE, MAX_POINTS, MAX_PLACES = 40, 0.002, 24, 8


class SetupProblem(ValueError):
    """Something the person can fix; the text is shown as it is."""


@lru_cache(maxsize=200)
def _facts(path: str, changed: int, size: int) -> VideoFacts:
    return video_facts(path)


def facts_of(path: Path) -> VideoFacts:
    st = path.stat()
    return _facts(str(path), st.st_mtime_ns, st.st_size)


def about(p: Path) -> dict:
    """What matters about a video before drawing, or its problem."""
    one = {"name": p.name, "gb": round(p.stat().st_size / 1e9, 2)}
    try:
        f = facts_of(p)
    except Exception:  # noqa: BLE001 - a half-copied or damaged file must not hide the others
        return one | {"problem": "This file cannot be read. If it is still being copied, look again in a moment."}
    if f.trouble:
        return one | {"problem": f.trouble}
    # the length warning is about testing with 6 visits, not about using the app
    notes = [w for w in f.warnings if not w.startswith("the video is only")]
    return one | {"minutes": round(f.duration_s / 60, 1), "seconds": f.duration_s, "size": [f.width, f.height],
                  "started": f.started.isoformat(timespec="seconds") if f.started else None,
                  "started_from": f.started_from, "notes": notes}


def videos(folder: Path) -> list[dict]:
    """The videos in the folder, newest first."""
    files = [p for p in Path(folder).iterdir()
             if p.suffix.lower() in VIDEO and p.is_file() and not p.name.startswith(".")]
    return [about(p) for p in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)]


def at_once(a: tuple[dt.datetime, float], b: tuple[dt.datetime, float]) -> bool:
    """Whether two videos, each (start, seconds), were filmed at the same time: one camera cannot have both."""
    (a0, a_s), (b0, b_s) = a, b
    both = min((a0 - b0).total_seconds() + a_s, b_s) - max((a0 - b0).total_seconds(), 0.0)
    return both > min(SAME_TIME_S, a_s / 2, b_s / 2)


def trouble_with(path: Path) -> str:
    """Why this file cannot be used, in words for a person; empty when what it says about itself is in order."""
    try:
        return facts_of(path).trouble
    except Exception:  # noqa: BLE001 - whether it can be read at all shows when a picture is taken from it
        return ""


def pick(folder: Path, name: str) -> Path:
    """The named video; only files directly in the folder can be asked for."""
    p = Path(folder) / name
    if p.name != name or name.startswith(".") or p.suffix.lower() not in VIDEO or not p.is_file():
        raise SetupProblem("That video is no longer in the folder")
    return as_kept(p)


def as_kept(p: Path) -> Path:
    """The file with its name as it stands in the folder: a Mac finds Yard.dav under YARD.DAV too, and é written in two ways."""
    there = list(p.parent.iterdir())
    return p if p in there else next((q for q in there if not q.is_symlink() and q.samefile(p)), p)


def plain(name: str) -> str:
    """Names that are equal by this may be one file on a Mac."""
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", name).casefold())


def picture(path: Path, at_s: float) -> np.ndarray:
    """One full-size RGB picture, turned the right way up."""
    from .tracking import frames

    f = facts_of(path)
    at = min(max(0.0, at_s), max(0.0, f.duration_s - 1))
    got = next(frames(str(path), 1.0, (f.width, f.height), start_s=at, duration_s=1.5), None)
    if got is None:
        raise SetupProblem("No picture could be read at that moment; choose another")
    return got


def _crosses(p, q, r, s) -> bool:
    def side(a, b, c):
        return np.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
    return side(p, q, r) * side(p, q, s) < 0 and side(r, s, p) * side(r, s, q) < 0


def _points(raw, size, what: str) -> list[list[float]]:
    pts = [[float(x), float(y)] for x, y in raw]
    if any(not (0 <= x <= size[0] and 0 <= y <= size[1]) for x, y in pts):
        raise SetupProblem(f"{what} goes outside the picture")
    return pts


def _to_edge(pts, size) -> list[list[float]]:
    """Push corners drawn at the picture's edge a little outside it. The box of a vehicle that is
    partly out of the picture touches the ground at, or just past, the edge; it is still in the bay."""
    def push(v, full):
        near = EDGE_SHARE * full
        return -near if v <= near else full + near if v >= full - near else v
    return [[push(x, size[0]), push(y, size[1])] for x, y in pts]


def _named(name: str) -> None:
    if not name:
        raise SetupProblem("Give every place a name, such as bay 1 or main gate")


def _place(d: dict, size) -> dict:
    name = str(d.get("name", "")).strip()[:60]
    what = name or ("the line" if d.get("type") == "line" else "the area")  # drawing comes first on the page, names after
    look = sorted(set(d.get("look_for") or ["vehicle"]))
    if not set(look) <= KINDS:
        raise SetupProblem("SceneLog can look for vehicles and people")
    if d.get("type") == "line":
        pts = _points(d.get("line", []), size, what)
        if len(pts) != 2 or np.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]) < MIN_LINE_PX:
            raise SetupProblem(f"Draw {what} on the picture: click its two ends, right across the way in")
        (ax, ay), (bx, by) = pts
        ix, iy = (float(v) for v in d["in_point"])
        if abs((bx - ax) * (iy - ay) - (by - ay) * (ix - ax)) < MIN_LINE_PX:
            raise SetupProblem(f"Say which side of {what} is in")
        _named(name)
        return {"name": name, "type": "line", "line": pts, "in_point": [ix, iy], "look_for": look,
                "in_word": "in", "out_word": "out"}
    if d.get("type") != "area":
        raise SetupProblem("A place is an area or a line")
    pts = _points(d.get("polygon", []), size, what)
    if not 3 <= len(pts) <= MAX_POINTS:
        raise SetupProblem(f"Draw {what} on the picture: click at least 3 corners" if len(pts) < 3 else f"There are too many corners on {what}")
    n = len(pts)
    if any(_crosses(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]) for i in range(n) for j in range(i + 1, n)):
        raise SetupProblem(f"The sides of {what} cross each other; drag a corner until they do not")
    x, y = np.array(pts).T
    if abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2 < MIN_AREA_SHARE * size[0] * size[1]:
        raise SetupProblem(f"There is no room for anything to stop: {what} is too small")
    _named(name)
    return {"name": name, "type": "area", "polygon": _to_edge(pts, size), "look_for": look}


def _rule(d: dict, place: dict, i: int) -> list[dict]:
    a = d.get("alert") or {}
    if place["type"] == "area" and a.get("minutes"):
        minutes = float(a["minutes"])
        if not 0 < minutes <= 24 * 60:
            raise SetupProblem("An alert time must be between 1 minute and 24 hours")
        return [{"id": f"long_{i}", "name": f"In {place['name']} over {minutes:g} minute{'' if minutes == 1 else 's'}", "type": "stay_longer",
                 "minutes": minutes, "place": place["name"]}]
    if place["type"] == "line" and a.get("from") and a.get("to"):
        if not all(re.fullmatch(r"\d{2}:\d{2}", str(a[k])) for k in ("from", "to")) or clock_s(a["from"]) == clock_s(a["to"]):
            raise SetupProblem("Give the alert hours as two different times, like 20:00 and 06:00")
        return [{"id": f"hours_{i}", "name": f"{place['name']} used between {a['from']} and {a['to']}", "type": "closed",
                 "from": a["from"], "to": a["to"], "place": place["name"]}]
    return []


def scene_from(body: dict, size: tuple[int, int]) -> dict:
    """The camera's scene settings from what was drawn; ``SetupProblem`` when it cannot work."""
    drawn = body.get("places") or []
    if not 1 <= len(drawn) <= MAX_PLACES:
        raise SetupProblem("Draw at least one place to watch" if not drawn else "That is too many places for one camera")
    places = [_place(d, size) for d in drawn]
    if len({p["name"].lower() for p in places}) < len(places):
        raise SetupProblem("Two places have the same name")
    camera = str(body.get("camera", "")).strip()[:60]
    if not camera:
        raise SetupProblem("Give the camera a name, such as Loading bay")
    rules = [r for i, (d, p) in enumerate(zip(drawn, places, strict=True), 1) for r in _rule(d, p, i)]
    return {"camera": camera, "size": [int(size[0]), int(size[1])], "places": places, "rules": rules}


def start_of(body: dict, facts: VideoFacts) -> dt.datetime:
    """When filming started: what the person typed, else what the file says."""
    try:
        typed = dt.datetime.fromisoformat(body["started"]) if body.get("started") else None
    except ValueError:
        typed = None
    start = typed or facts.started
    if start is None:
        raise SetupProblem("Give the day and time when filming started")
    return start.replace(tzinfo=None)
