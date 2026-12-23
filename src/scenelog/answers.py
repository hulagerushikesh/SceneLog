"""Compare two sets of SceneLog answers (planning/TWO_WEEK_PLAN.md, D1).

An answer is one line of a log: ``{"t": seconds, "what": text, "end": seconds or None}``.
A set of answers is ``{job: {unit: [answer, ...]}}``, where a unit is a clip or
a whole recording. ``compare`` pairs answers with the same ``what`` closest in
time, each used once, and lists everything that has no partner.
"""
from __future__ import annotations


def pair_answers(old: list[dict], new: list[dict], slack_s: float) -> list[tuple[int, int]]:
    cands = []
    for i, a in enumerate(old):
        for j, b in enumerate(new):
            if a["what"] != b["what"] or (a.get("end") is None) != (b.get("end") is None):
                continue
            gap = max(abs(a["t"] - b["t"]), abs((a.get("end") or 0.0) - (b.get("end") or 0.0)))
            if gap <= slack_s + 1e-9:
                cands.append((gap, i, j))
    used_i, used_j, out = set(), set(), []
    for _, i, j in sorted(cands):
        if i not in used_i and j not in used_j:
            used_i.add(i)
            used_j.add(j)
            out.append((i, j))
    return out


def compare(old: dict, new: dict, slack_s: float = 0.0) -> dict:
    """``{job: {"old", "new", "same", "gone": [...], "extra": [...]}}`` for every job in either set."""
    out = {}
    for job in sorted(set(old) | set(new)):
        o, n = old.get(job, {}), new.get(job, {})
        row = {"old": 0, "new": 0, "same": 0, "gone": [], "extra": []}
        for unit in sorted(set(o) | set(n)):
            a, b = o.get(unit, []), n.get(unit, [])
            pairs = pair_answers(a, b, slack_s)
            row["old"] += len(a)
            row["new"] += len(b)
            row["same"] += len(pairs)
            row["gone"] += [{"unit": unit, **x} for i, x in enumerate(a) if i not in {p[0] for p in pairs}]
            row["extra"] += [{"unit": unit, **x} for j, x in enumerate(b) if j not in {p[1] for p in pairs}]
        out[job] = row
    return out


def unchanged(result: dict) -> bool:
    return all(not r["gone"] and not r["extra"] for r in result.values())
