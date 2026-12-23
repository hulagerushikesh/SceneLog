"""Simple alerts on SceneLog events (planning/GATE_ALERTS.md, planning/GENERIC.md).

Rules come from a settings file (a scene's ``rules``). Each event is a dict
with ``s`` (seconds since midnight), ``event`` ("cross" or "stay"; plain
gate-log crossings without ``event`` are crossings), ``dir``, ``colour`` and,
when there is more than one place, ``place``. A rule with ``place`` only looks
at events there.

* ``closed``: any crossing between ``from`` and ``to`` (past midnight when ``to`` is earlier).
* ``busy``: the crossing that makes ``count`` crossings within ``minutes``;
  no new busy alert until the count in that window drops below ``count``.
* ``watch``: a crossing with the given colour (and direction, if set).
* ``stay_longer``: a stay in an area that lasts ``minutes`` or more; the
  alert is raised the moment it passes that time.

"Not useful" mutes alerts *like* the one marked: same rule, colour and
direction (``like_key``).
"""
from __future__ import annotations


def clock_s(text: str) -> int:
    parts = [int(p) for p in text.split(":")]
    while len(parts) < 3:
        parts.append(0)
    h, m, s = parts
    return h * 3600 + m * 60 + s


def like_key(rule_id: str, e: dict) -> str:
    return f"{rule_id}|{e.get('colour', '')}|{e.get('dir', '')}"


def _is_cross(e: dict) -> bool:
    return e.get("event", "cross") == "cross"


def alerts(events: list[dict], rules: list[dict], muted: set[str] | None = None) -> list[dict]:
    """Alerts in time order: {rule, name, index, s, key}. ``index`` points into ``events``;
    ``s`` is when the alert is raised."""
    muted = muted or set()
    out = []
    for rule in rules:
        kind = rule["type"]
        here = [i for i in sorted(range(len(events)), key=lambda i: events[i]["s"])
                if not rule.get("place") or events[i].get("place", rule["place"]) == rule["place"]]
        cross = [i for i in here if _is_cross(events[i])]
        raised: list[tuple[int, float]] = []
        if kind == "closed":
            a, b = clock_s(rule["from"]), clock_s(rule["to"])
            raised = [(i, events[i]["s"]) for i in cross
                      if (a <= events[i]["s"] <= b if a <= b else events[i]["s"] >= a or events[i]["s"] <= b)]
        elif kind == "watch":
            raised = [(i, events[i]["s"]) for i in cross if events[i].get("colour") == rule["colour"]
                      and (not rule.get("dir") or events[i]["dir"] == rule["dir"])]
        elif kind == "busy":
            win, need, armed = rule["minutes"] * 60, rule["count"], True
            for k, i in enumerate(cross):
                t = events[i]["s"]
                n = sum(1 for j in cross[: k + 1] if t - events[j]["s"] <= win)
                if n - 1 < need:  # just before this crossing the count was below the bar
                    armed = True
                if n >= need and armed:
                    raised.append((i, t))
                    armed = False
        elif kind == "stay_longer":
            limit = rule["minutes"] * 60
            raised = [(i, events[i]["start_s"] + limit) for i in here
                      if events[i].get("event") == "stay" and events[i]["duration"] >= limit]
        else:
            raise ValueError(f"unknown rule type {kind!r}")
        for i, t in raised:
            key = like_key(rule["id"], events[i])
            if key not in muted:
                out.append({"rule": rule["id"], "name": rule["name"], "index": i, "s": t, "key": key})
    out.sort(key=lambda a: (a["s"], a["rule"]))
    return out
