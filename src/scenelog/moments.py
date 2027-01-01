"""The few moments of a day that are worth watching, for "Watch the day" in the app.

A moment is one thing that happened in one diary line: an arrival or a departure
that was seen, a stop, or a gate crossing. Not every line is a moment to show:
ordinary crossings only count when an alert went off, and a vehicle never seen
coming or going has nothing to show at all. Everything here works on plain
lists, so the choice can be tested without video.

It also joins repeated alerts into one (``joined``), for every screen. The saved
alerts themselves are never changed.

Order of importance: seen arrivals and departures; then one moment for each
joined alert, the kinds taking turns; then stops, longest first. When not
all arrivals and departures fit, they are taken from all over the day, so the
film is not only about the morning.
"""
from __future__ import annotations

BEFORE_S, AFTER_S = 4.0, 6.0  # a clip runs from this long before its moment to this long after
MOST_S = 150.0  # the film is never longer than this
TOGETHER_S = 4.0  # moments this close share one clip
GROUP_S = 300.0  # alerts of one rule, each this close to the first of them, are shown as one
THERE_S = 60  # not seen arriving and first noticed this soon: it was there when the video began
CUT_S = 2.0  # a stop that begins or ends this close to the edge of the video goes on beyond it
STOP_S = 30.0  # the diary folds shorter stops away
FRESH_S = 90.0  # a live camera's newest clips are not ready yet
PARTS = {"crossing": (3.0, 4.0), "start": (1.0, 6.0), "end": (4.0, 1.0)}  # what is played before and after a moment


def span_of(s: float, source: dict) -> tuple[float, float]:
    """From when to when the clip of the moment ``s`` runs: shorter near the edge of its video file."""
    return max(source["start_s"], s - BEFORE_S), min(source["end_s"], s + AFTER_S)


def never(e: dict) -> bool:
    """There, but seen neither coming nor going."""
    return e["kind"] == "visit" and not e["arrival_seen"] and not e["leaving_seen"]


def began(recording: dict, s: float) -> float:
    """When the unbroken video around the moment ``s`` began: a camera that was away for a while begins again."""
    start = end = None
    for x in sorted((x for x in recording["sources"] if x["start_s"] <= s), key=lambda x: x["start_s"]):
        if end is None or x["start_s"] - end > THERE_S:
            start = x["start_s"]
        end = x["end_s"] if end is None else max(end, x["end_s"])
    return recording["start_s"] if start is None else start


def ended(recording: dict, s: float) -> float:
    """When the unbroken video around the moment ``s`` ended, as in ``began``."""
    end = None
    for x in sorted(recording["sources"], key=lambda x: x["start_s"]):
        if end is not None and x["start_s"] - end > THERE_S:
            if x["start_s"] > s:
                break
            end = None
        end = x["end_s"] if end is None else max(end, x["end_s"])
    return recording["end_s"] if end is None else end


def cut(e: dict, recording: dict) -> dict:
    """Whether the video began or ended in the middle of a stop, so that it lasted longer than was seen. For a visit
    ``arrival_seen`` and ``leaving_seen`` say this; a time that a person gave is taken as it is."""
    stop, theirs = e["kind"] == "stay" and not e.get("by_person"), e.get("original") or {}
    return {"cut_start": stop and "start_s" not in theirs and e["start_s"] <= began(recording, e["start_s"]) + CUT_S,
            "cut_end": stop and "end_s" not in theirs and e["end_s"] is not None and e["end_s"] >= ended(recording, e["end_s"]) - CUT_S}


def whole(e: dict) -> bool:
    """Both ends were seen, so it is known how long it stayed; a stop has been through ``cut``. The page's ``whole`` says the same."""
    if e["kind"] == "stay":
        return not (e.get("cut_start") or e.get("cut_end"))
    return e["kind"] == "visit" and bool(e["arrival_seen"] and e["leaving_seen"])


def from_start(e: dict, begin_s: float) -> bool:
    """There already when its video (``began``) began."""
    return e["kind"] == "visit" and not e["arrival_seen"] and e["start_s"] <= begin_s + THERE_S


def spread(rows: list) -> list:
    """The same rows in an order in which the first few come from all over the list."""
    bits = max(1, (len(rows) - 1).bit_length())
    return [rows[i] for i in sorted(range(len(rows)), key=lambda i: f"{i:0{bits}b}"[::-1])]


def moment(e: dict, end: bool, clips: dict, until: float | None = None) -> dict | None:
    """The start or end of a line, with the stretch of its clip to play; None when there is no clip that shows it."""
    clip, at = clips.get((e["id"], end)), e["end_s"] if end else e["start_s"]
    if clip is None or not clip[0] <= at <= clip[1] or (until is not None and at > until):
        return None  # a corrected time, or one just past the end of the video file, that this clip does not reach
    before, after = PARTS["crossing" if e["kind"] == "crossing" else "end" if end else "start"]
    part = max(clip[0], at - before), min(clip[1], at + after)
    return {"entry": e["id"], "end": end, "at": at, "clip": clip, "part": part, "alerts": []} if part[1] - part[0] >= 1 else None


def share(moments: list[dict]) -> list[dict]:
    """Clips in time order: {entry, end} says which clip, ``from`` and ``to`` which seconds of it,
    ``moments`` what is seen in it. Moments close together share the clip that shows most of them."""
    groups: list[list[dict]] = []
    for m in sorted(moments, key=lambda m: (m["at"], m["entry"])):
        near = bool(groups) and m["at"] - groups[-1][0]["at"] <= TOGETHER_S
        if near and _holder([*groups[-1], m]):
            groups[-1].append(m)
        else:
            groups.append([m])
    out = []
    for g in groups:
        m, a, b = _holder(g)
        out.append({"entry": m["entry"], "end": m["end"], "from": round(a - m["clip"][0], 2), "to": round(b - m["clip"][0], 2),
                    "moments": [{"entry": x["entry"], "end": x["end"], "alerts": x["alerts"], "at": round(x["at"] - m["clip"][0], 2)}
                                for x in g]})
    return out


def _holder(group: list[dict]) -> tuple[dict, float, float] | None:
    """Of the clips that hold every moment of the group and what is to be seen after it, the one that shows most of their parts."""
    a, b = min(m["part"][0] for m in group), max(m["part"][1] for m in group)
    fits = [(m, max(a, m["clip"][0]), min(b, m["clip"][1])) for m in group
            if all(m["clip"][0] <= x["at"] and x["part"][1] <= m["clip"][1] for x in group)]
    return max(fits, key=lambda f: f[2] - f[1], default=None)


def seconds(clips: list[dict]) -> float:
    return round(sum(c["to"] - c["from"] for c in clips), 1)


def joined(alerts: list[dict], entries: list[dict]) -> list[dict]:
    """The saved alerts of one camera and day as they are shown: repeated ones as one, in time order.

    Alerts of one rule and name (a rule may mean another place once the drawing was changed) are one while they are
    within GROUP_S of the first of them. That is the first, not the
    one before: a car every 4 minutes would otherwise make one alert until morning, with a stranger somewhere in it.
    Vehicles that were already there when a video began (``from_start``) are one alert of their own for each rule and
    video. Hidden and shown ones are never joined, and those of removed lines are left out. ``id`` is the first
    saved alert: it stays the same when a live camera adds another one."""
    lines = {e["id"]: e for e in entries if not e["removed"]}
    out: list[dict] = []
    newest: dict[tuple, dict] = {}
    for a in sorted((a for a in alerts if a["entry_id"] in lines), key=lambda a: (a["s"], a["id"])):
        e = lines[a["entry_id"]]
        key = a["rule"], a["name"], a["hidden"], (e["recording_id"], e.get("began")) if e["from_start"] else None
        one = newest.get(key)
        if one is None or (not e["from_start"] and a["s"] - one["s"] > GROUP_S):
            one = newest[key] = {"id": a["id"], "s": a["s"], "rule": a["rule"], "name": a["name"], "hidden": a["hidden"], "from_start": e["from_start"], "alerts": []}
            out.append(one)
        one["alerts"].append(a["id"])
    return out


def film(entries: list[dict], alerts: list[dict], clips: dict, until: float | None = None) -> dict:
    """What "Watch the day" plays, and the counts its last card needs.

    ``entries`` and ``alerts`` as in the day's answer; ``clips``: (line, end or not) -> when that clip
    begins and ends; ``until``: leave out what happened later, because its clip is not ready."""
    rows = [e for e in entries if not e["removed"]]
    by_id = {e["id"]: e for e in rows}
    shown, saved = [j for j in joined(alerts, rows) if not j["hidden"]], {a["id"]: a for a in alerts}

    def seen(e: dict) -> list[dict]:
        """The moments of a line that can be shown, its coming first."""
        ends = [end for end, there in ((False, e["arrival_seen"]), (True, e["leaving_seen"])) if there or (e["kind"] != "visit" and not end)]
        return [m for m in (moment(e, end, clips, until) for end in ends) if m]

    helps = [j for j in shown if any(saved[i]["useful"] is not False for i in j["alerts"])]  # not useful only when all of it is
    firsts = {i: m[0] for j in helps for i in j["alerts"] if (m := seen(by_id[saved[i]["entry_id"]]))}
    kinds: dict[tuple, list] = {}
    for j in helps:
        if there := [i for i in j["alerts"] if i in firsts]:
            kinds.setdefault((j["rule"], j["name"]), []).append(there)
    queues = [spread(k) for k in kinds.values()]
    picked: dict[tuple, dict] = {}
    full = False

    def add(m: dict) -> None:
        nonlocal full
        key = (m["entry"], m["end"])
        if full or key in picked:
            return
        full = seconds(share([*picked.values(), m])) > MOST_S
        if not full:
            picked[key] = m

    for m in spread(sorted((m for e in rows if e["kind"] == "visit" for m in seen(e)), key=lambda m: m["at"])):
        add(m)
    for one in (q[n] for n in range(max(map(len, queues), default=0)) for q in queues if n < len(q)):  # the kinds take turns
        if not any((firsts[i]["entry"], firsts[i]["end"]) in picked for i in one):  # else: one that may help, seen arriving if any was
            add(firsts[min(one, key=lambda i: (saved[i]["useful"] is False, firsts[i]["end"]))])
    for e in sorted((e for e in rows if e["kind"] == "stay" and e["end_s"] is not None), key=lambda e: e["start_s"] - e["end_s"]):
        if e["end_s"] - e["start_s"] >= STOP_S:
            for m in seen(e):
                add(m)
    for i, m in firsts.items():  # whatever is shown says so when an alert went off for it
        p = picked.get((m["entry"], m["end"]))
        if p:
            p["alerts"].append(i)
    chosen, still = share(list(picked.values())), [e for e in rows if never(e)]
    return {"clips": chosen, "seconds": seconds(chosen), "counts": {
        "moves": sum(bool(e["arrival_seen"]) + bool(e["leaving_seen"]) for e in rows if e["kind"] == "visit"),
        "crossings": sum(e["kind"] == "crossing" for e in rows), "stops": sum(e["kind"] == "stay" for e in rows),
        "still": len(still), "all_along": all(e["all_day"] for e in still), "alerts": len(shown),
        "by_hand": any(e["by_person"] or e["corrected_by"] for e in rows)}}
