"""Simple alerts on the gate log (planning/GATE_ALERTS.md).

Rules come from a small settings file. Each crossing is a dict with
``s`` (seconds since midnight), ``dir`` ("in" / "out") and ``colour``.

* ``closed``: any crossing between ``from`` and ``to``.
* ``busy``: the crossing that makes ``count`` crossings within ``minutes``;
  no new busy alert until the count in that window drops below ``count``.
* ``watch``: a crossing with the given colour (and direction, if set).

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


def like_key(rule_id: str, crossing: dict) -> str:
    return f"{rule_id}|{crossing['colour']}|{crossing['dir']}"


def alerts(crossings: list[dict], rules: list[dict], muted: set[str] | None = None) -> list[dict]:
    """Alerts in time order: {rule, name, index, s, key}. ``index`` points into ``crossings``."""
    muted = muted or set()
    order = sorted(range(len(crossings)), key=lambda i: crossings[i]["s"])
    out = []
    for rule in rules:
        kind = rule["type"]
        if kind == "closed":
            a, b = clock_s(rule["from"]), clock_s(rule["to"])
            hits = [i for i in order if a <= crossings[i]["s"] <= b]
        elif kind == "watch":
            hits = [i for i in order if crossings[i]["colour"] == rule["colour"]
                    and (not rule.get("dir") or crossings[i]["dir"] == rule["dir"])]
        elif kind == "busy":
            win, need = rule["minutes"] * 60, rule["count"]
            hits, armed = [], True
            for k, i in enumerate(order):
                t = crossings[i]["s"]
                n = sum(1 for j in order[: k + 1] if t - crossings[j]["s"] <= win)
                if n - 1 < need:  # just before this crossing the count was below the bar
                    armed = True
                if n >= need and armed:
                    hits.append(i)
                    armed = False
        else:
            raise ValueError(f"unknown rule type {kind!r}")
        for i in hits:
            key = like_key(rule["id"], crossings[i])
            if key not in muted:
                out.append({"rule": rule["id"], "name": rule["name"], "index": i,
                            "s": crossings[i]["s"], "key": key})
    out.sort(key=lambda a: (a["s"], a["rule"]))
    return out
