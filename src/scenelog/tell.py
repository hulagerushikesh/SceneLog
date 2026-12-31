"""Which alerts of a live camera are worth a notice on the Mac, each once.

The diary of a live camera is written anew every few seconds, and a line may get
another number or a slightly other time on the way. So what was already told is
remembered by its rule, name and time (setting ``told``), not by its number.
A notice is given as on the page: alerts of one rule and name that are close
together are one, and vehicles that were there when the video began are one of
their own. A live camera begins a new day at midnight: what was standing there and
had its notice in the evening gets no other one. Kinds a person chose to hide, and removed lines, stay quiet. So does
what went off too long ago: after a restart the whole day is written again.
"""
from __future__ import annotations

import datetime as dt

from .moments import GROUP_S, began, from_start
from .store import Store

LATE_S = 600.0  # what went off longer ago than this is only in the diary
AHEAD_S = 60.0  # a video of later today, read meanwhile, is no news
KEPT_S = 2 * 86400.0
NIGHT_S = 60.0  # this close to midnight, two days are one stretch of watching


def clock(s: float) -> str:
    h, m = int(s) // 3600 % 24, int(s) // 60 % 60
    return f"{h % 12 or 12}:{m:02d} {'am' if h < 12 else 'pm'}"


def news(store: Store, camera_id: int, camera: str, date: str, now: dt.datetime | None = None) -> list[dict]:
    """The alerts of this camera and day that were not told yet, as notices: {alert, camera, date, s, title, text}.
    They count as told from now on."""
    now = now or dt.datetime.now()
    midnight = dt.datetime.fromisoformat(date)
    seconds = (now - midnight).total_seconds()  # by the clock on the wall, as the diary's own times
    late = [a for a in store.alerts(camera, date) if not a["hidden"] and -AHEAD_S <= seconds - a["s"] <= LATE_S]
    if not late:
        return []
    lines = {e["id"]: e for e in store.diary(camera, date)}
    recordings = {r["id"]: r for r in store.recordings(camera, date)}
    told = [t for t in store.setting("told", []) if abs((now - dt.datetime.fromisoformat(t["at"])).total_seconds()) < KEPT_S]
    out = []
    for a in (a for a in late if a["entry_id"] in lines):
        e = lines[a["entry_id"]]
        at = midnight + dt.timedelta(seconds=a["s"])
        begin = began(recordings[e["recording_id"]], e["start_s"])
        there = f"{date} {begin:.0f}" if from_start(e, begin) else None
        alike = [t for t in told if (t["camera"], t["rule"], t["name"]) == (camera_id, a["rule"], a["name"])]
        same = [t for t in alike if t["there"] == there]
        near = [t for t in alike if abs((at - dt.datetime.fromisoformat(t["at"])).total_seconds()) <= GROUP_S]
        if (there is not None and same) or any(t in same or t["alert"] == a["id"] for t in near):
            continue
        told.append({"camera": camera_id, "rule": a["rule"], "name": a["name"], "there": there, "at": at.isoformat(), "alert": a["id"]})
        overnight = there is not None and begin <= NIGHT_S and _until_midnight(store, camera, midnight)
        if overnight and _all_told_yesterday(store, camera, midnight, a["rule"], e["place"], begin, lines.values()):
            continue
        out.append({"alert": a["id"], "camera": camera, "date": date, "s": a["s"], "title": a["name"],
                    "text": f"{camera}, {clock(a['s'])}" + ("" if there is None else ". Already there at midnight" if overnight else ". Already there when the video began")})
    if told != store.setting("told", []):
        store.set_setting("told", told)
    return out


def _yesterday(midnight: dt.datetime) -> str:
    return (midnight - dt.timedelta(days=1)).date().isoformat()


def _until_midnight(store: Store, camera: str, midnight: dt.datetime) -> bool:
    """A live camera's day ends at midnight and the next one begins, though nobody stopped watching."""
    return any(r["end_s"] >= 86400 - NIGHT_S for r in store.recordings(camera, _yesterday(midnight)))


def _all_told_yesterday(store: Store, camera: str, midnight: dt.datetime, rule: str, place: str, begin: float, today) -> bool:
    """Whether everything that stood in this place at midnight had set off this alert before. When in doubt, no."""
    rang = {a["entry_id"] for a in store.alerts(camera, _yesterday(midnight)) if a["rule"] == rule}
    stood = [e["id"] in rang for e in store.diary(camera, _yesterday(midnight))
             if e["place"] == place and e["kind"] == "visit" and (e["end_s"] is None or e["end_s"] >= 86400 - NIGHT_S)]
    now = [e for e in today if e["place"] == place and from_start(e, begin)]
    return bool(stood) and all(stood) and len(now) <= len(stood)
