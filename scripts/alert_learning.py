"""Alerts that learn from clicks (planning/ALERT_LEARNING.md).

  alert_learning.py freeze   old labelled clips -> selection/alert_learning.json (starting knowledge and clicks)
  alert_learning.py old      how the frozen way does on the old clips it was chosen on
  alert_learning.py test     the one test, on the three clips kept closed until then

Alerts are the phase-1 rules' lines; MEVA's labels say which are real and stand in for a person's clicks.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.events import propose  # noqa: E402
from scenelog.learn import HIDE_BELOW, KINDS, after_clicks, begin, chance_useful, facts  # noqa: E402
from scenelog.matching import from_meva, match  # noqa: E402
from scenelog.tracking import Detections, detect_clip, gate_tracker_config, track_detections  # noqa: E402

DATA = ROOT.parent / "scenelog-data"
FROZEN, OUT = ROOT / "selection/alert_learning.json", ROOT / "runs/alert_learning"
CLICKS, EVERY = 20, 4  # 20 alerts in a row are clicked; a new run of 20 begins at every 4th alert
FALSE_BAR, REAL_BAR, ENOUGH = 0.5, 0.9, 10


def closed() -> list[str]:
    return [c["clip"] for c in json.loads((ROOT / "selection/fresh_clips.json").read_text())["closed"]]


def alerts_of(job: tuple[str, str]) -> list[dict]:
    clip, dets = job
    act = next((DATA / "meva-labels").rglob(f"{clip}.activities.yml"))
    geom = next(p for d in ("dev", "test", "fresh") for p in (DATA / f"meva-geom-{d}").rglob(f"{clip}.geom.yml"))
    labels = from_meva(act, act.with_name(f"{clip}.types.yml"), geom, 30.0, set(KINDS))
    tracks = track_detections(Detections.load(Path(dets)), gate_tracker_config())
    found = propose(tracks, (1920, 1080), 300.0)
    real = match(found, labels)
    return [{"clip": clip, "s": round(c.time_s, 1), "kind": c.kind, "real": i in real,
             "box": [round(v) for v in c.person_box or c.vehicle_box], "facts": [round(v, 4) for v in facts(c, tracks)]}
            for i, c in enumerate(found)]


def freeze() -> None:
    shut, jobs = set(closed()), []
    for d in ("dev", "test", "fresh"):
        for g in sorted((DATA / f"meva-geom-{d}").rglob("*.geom.yml")):
            clip = g.name[:-9]
            f = next((p for p in (ROOT / f"runs/chip_dets/{clip}.npz", ROOT / f"runs/arrival_test/{clip}.npz") if p.exists()), None)
            if clip not in shut and f:
                jobs.append((clip, str(f)))
    with ProcessPoolExecutor(3) as pool:
        rows = [a for some in pool.map(alerts_of, jobs) for a in some]
    rows.sort(key=lambda a: (a["clip"], a["s"]))
    start = {}
    for cam in sorted({a["clip"][-4:] for a in rows}):  # a camera's own video never shapes what it starts with
        others = [a for a in rows if a["clip"][-4:] != cam]
        start[cam] = begin([a["facts"] for a in others], [a["real"] for a in others])
    FROZEN.write_text(json.dumps({"_about": "Frozen before the three closed clips were opened (planning/ALERT_LEARNING.md).",
                                  "start": start, "old_alerts": rows}, indent=None, separators=(",", ":")) + "\n")
    print(len(rows), "alerts,", sum(a["real"] for a in rows), "real, from", len(jobs), "clips")


def judge(alerts: list[dict], frozen: dict, skip_clicked: bool) -> list[dict]:
    """Each alert with ``hidden``: in what share of the runs of 20 clicks on its camera it would be hidden."""
    out = []
    for cam in sorted({a["clip"][-4:] for a in alerts}):
        old = [a for a in frozen["old_alerts"] if a["clip"][-4:] == cam]
        here = [a for a in alerts if a["clip"][-4:] == cam]
        hid = np.zeros((0, len(here)))
        for i in range(0, len(old) - CLICKS + 1, EVERY):
            clicks = old[i:i + CLICKS]
            know = after_clicks(frozen["start"][cam], [a["facts"] for a in clicks], [a["real"] for a in clicks])
            row = (chance_useful(know, [a["facts"] for a in here]) < HIDE_BELOW).astype(float)
            if skip_clicked:
                row[[a["clip"] in {c["clip"] for c in clicks} for a in here]] = np.nan
            hid = np.vstack([hid, row])
        before = chance_useful(frozen["start"][cam], [a["facts"] for a in here]) < HIDE_BELOW
        for k, a in enumerate(here):
            col = hid[:, k][~np.isnan(hid[:, k])]
            if len(col):
                out.append(a | {"hidden": float(col.mean()), "no_clicks": bool(before[k]), "runs": hid[:, k].tolist()})
    return out


def show(rows: list[dict]) -> dict:
    def share(some, key):
        return float(np.mean([a[key] for a in some])) if some else float("nan")
    res = {}
    for cam in [*sorted({a["clip"][-4:] for a in rows}), "all"]:
        some = [a for a in rows if cam in ("all", a["clip"][-4:])]
        real, false = [a for a in some if a["real"]], [a for a in some if not a["real"]]
        res[cam] = {"real": len(real), "false": len(false), "false_hidden": round(share(false, "hidden"), 3),
                    "real_kept": round(1 - share(real, "hidden"), 3), "false_hidden_before_clicks": round(share(false, "no_clicks"), 3),
                    "real_kept_before_clicks": round(1 - share(real, "no_clicks"), 3)}
        print(cam, res[cam])
    return res


def test() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for clip in closed():
        f = OUT / f"{clip}.npz"
        if not f.exists():
            video = next((DATA / "meva-video-fresh").glob(f"{clip}*.avi"))
            detect_clip(str(video), str(DATA / "models/detector/yolox_s.onnx"), 5.0)[0].save(f)
        rows += alerts_of((clip, str(f)))
    rows = judge(rows, json.loads(FROZEN.read_text()), False)
    res = show(rows)
    a = res["all"]
    verdict = ("not enough evidence" if min(a["real"], a["false"]) < ENOUGH else
               "pass" if a["false_hidden"] >= FALSE_BAR and a["real_kept"] >= REAL_BAR else "miss")
    (OUT / "score.json").write_text(json.dumps({"verdict": verdict, "result": res, "alerts": rows}, indent=1) + "\n")
    print(verdict.upper())


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) == 2 else ""
    if what == "old":
        frozen = json.loads(FROZEN.read_text())
        show(judge(frozen["old_alerts"], frozen, True))
    elif what in ("freeze", "test"):
        {"freeze": freeze, "test": test}[what]()
    else:
        sys.exit(__doc__)
