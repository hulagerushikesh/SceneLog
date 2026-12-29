"""Arrival and leaving test (planning/ARRIVAL_TEST.md).

  arrival_test.py old      the rule on the old labelled clips (what it was settled on)
  arrival_test.py count    how many labelled moments the new clips hold; opens no video
  arrival_test.py detect   today's detector on the new test clips, one after another
  arrival_test.py score    the one scoring run
  arrival_test.py practice today's rule and the app's diary on every labelled clip already used (docs/STOPS_MISSES.md)

The three clips marked "closed" in selection/fresh_clips.json are never touched here.
"""
from __future__ import annotations

import json
import resource
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.areas import Area  # noqa: E402
from scenelog.matching import _box_near, from_meva, iou  # noqa: E402
from scenelog.scene import join_clips, load_scene, stand_events, stand_visits  # noqa: E402
from scenelog.stands import Spots, inside, stops_and_leaves  # noqa: E402
from scenelog.tracking import Detections, detect_clip, stand_tracker_config, track_detections  # noqa: E402

DATA = ROOT.parent / "scenelog-data"
DETECTOR = DATA / "models/detector/yolox_s.onnx"
OLD_DETS, OUT = ROOT / "runs/chip_dets", ROOT / "runs/arrival_test"
KINDS = {"vehicle_stops": "stopped", "vehicle_starts": "left"}
LENGTH_S, SLACK_S, MIN_IOU = 300.0, 2.0, 0.1
PAUSE_S = 5.0  # a labelled stop followed by a labelled start on the same spot within this is a pause
MIN_LABELS = 20
FOUND_BAR, REAL_BAR = 0.8, 0.9


@dataclass
class Moment:
    """One labelled stop or start."""
    event: str
    start_s: float
    end_s: float
    boxes: dict
    at: float  # when it stood still (a stop) or began to move (a start)
    box: tuple | None
    pause: bool = False


def moments(labels) -> list[Moment]:
    out = []
    for x in labels:
        at = x.end_s if x.kind == "vehicle_stops" else x.start_s
        boxes = x.vehicle_boxes or {}
        out.append(Moment(KINDS[x.kind], x.start_s, x.end_s, boxes, at, _box_near(boxes, at)))
    for m in out:
        for o in out:
            if o.event == m.event or m.box is None or o.box is None or iou(m.box, o.box) < 0.3:
                continue
            stood = o.at - m.at if m.event == "stopped" else m.at - o.at
            m.pause |= -1.0 <= stood < PAUSE_S
    return out


def match(log: list[dict], labels: list[Moment]) -> dict[int, int]:
    """{log line: label}, best overlap first, each used once."""
    pairs = []
    for i, e in enumerate(log):
        for j, m in enumerate(labels):
            if m.event == e["event"] and m.start_s - SLACK_S <= e["time_s"] <= m.end_s + SLACK_S:
                box = _box_near(m.boxes, e["time_s"])
                if box is not None and iou(box, e["box"]) >= MIN_IOU:
                    pairs.append((-iou(box, e["box"]), i, j))
    got: dict[int, int] = {}
    for _, i, j in sorted(pairs):
        if i not in got and j not in got.values():
            got[i] = j
    return got


def areas_of(cam: str) -> list[Area]:
    scene = load_scene(ROOT / f"selection/scenes/arrival_{cam.lower()}.json")
    return [Area(p["name"], tuple(tuple(q) for q in p["polygon"]), ("vehicle",)) for p in scene["places"]]


def labels_of(clip: str) -> list[Moment]:
    acts = next((DATA / "meva-labels").rglob(f"{clip}.activities.yml"))
    geom = next(p for d in ("meva-geom-dev", "meva-geom-test", "meva-geom-fresh", "meva-geom-vehicles") for p in (DATA / d).rglob(f"{clip}.geom.yml"))
    return moments(from_meva(acts, acts.with_name(f"{clip}.types.yml"), geom, 30.0, set(KINDS)))


def by_the_rule(found: Detections, areas: list[Area]) -> list[dict]:
    return stops_and_leaves(track_detections(found, stand_tracker_config()), areas, LENGTH_S, spots=Spots(found))


def by_the_diary(found: Detections, areas: list[Area]) -> list[dict]:
    """The comings and goings in the visits the app writes down."""
    scene = {"places": [{"name": a.name, "type": "area", "polygon": a.polygon, "look_for": ["vehicle"]} for a in areas]}
    out = []
    for v in stand_visits(scene, join_clips([(0.0, LENGTH_S, stand_events(scene, found))])):
        out += [{"event": "stopped", "time_s": v["start_s"], "place": v["place"], "box": v["box"]}] * v["arrived"]
        out += [{"event": "left", "time_s": v["end_s"], "place": v["place"], "box": v["end_box"]}] * v["departed"]
    return out


def judge(clip: str, dets: Path, logged=by_the_rule, areas: list[Area] | None = None, paused=()) -> dict:
    areas, labels = areas or areas_of(clip[-4:]), labels_of(clip)
    log = logged(Detections.load(dets), areas)
    got = match(log, labels)
    due = [j for j, m in enumerate(labels) if m.box is not None and not m.pause and inside(m.box, areas)
           and not any(a <= m.at <= b for a, b in paused)]
    row = lambda m: {"event": m.event, "at": round(m.at, 1), "place": inside(m.box, areas), "box": [round(v) for v in m.box]}  # noqa: E731
    return {"clip": clip, "due": len(due), "found": sum(j in got.values() for j in due), "logged": len(log), "real": len(got),
            "found_list": [row(labels[j]) for j in due if j in got.values()],
            "missed": [row(labels[j]) for j in due if j not in got.values()],
            "not_labelled": [e for i, e in enumerate(log) if i not in got]}


def total(rows: list[dict]) -> dict:
    s = {k: sum(r[k] for r in rows) for k in ("due", "found", "logged", "real")}
    s["found_share"] = round(s["found"] / s["due"], 3) if s["due"] else None
    s["real_share"] = round(s["real"] / s["logged"], 3) if s["logged"] else None
    return s


def show(rows: list[dict]) -> None:
    for r in rows:
        print(r["clip"][:19], r["clip"][-4:], f"found {r['found']} of {r['due']}, real {r['real']} of {r['logged']}")
        for name in ("missed", "not_labelled"):
            for e in r[name]:
                print("   ", name, e["event"], e.get("at", e.get("time_s")), e["place"], [round(v) for v in e["box"]])
    for cam in ("G424", "G436"):
        print(cam, total([r for r in rows if r["clip"].endswith(cam)]))
    print("all", total(rows))


def test_clips() -> list[str]:
    return [c["clip"] for c in json.loads((ROOT / "selection/fresh_clips.json").read_text())["test"]]


def old() -> None:
    boxed = {p.name[:-9] for d in ("meva-geom-dev", "meva-geom-test") for p in (DATA / d).rglob("*.geom.yml")}
    show([judge(p.stem, p) for p in sorted(OLD_DETS.glob("*.npz")) if p.stem in boxed and p.stem[-4:] in ("G424", "G436")])


def count() -> int:
    n = {"due": 0, "pauses": 0, "outside": 0, "no box": 0}
    for clip in test_clips():
        areas, k = areas_of(clip[-4:]), dict.fromkeys(n, 0)
        for m in labels_of(clip):
            k["no box" if m.box is None else "outside" if not inside(m.box, areas) else "pauses" if m.pause else "due"] += 1
        print(clip[:19], clip[-4:], k)
        n = {x: n[x] + k[x] for x in n}
    print("all", n, "enough" if n["due"] >= MIN_LABELS else "NOT ENOUGH")
    return n["due"]


def detect() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    began = time.time()
    for clip in test_clips():
        out = OUT / f"{clip}.npz"
        if out.exists():
            continue
        if time.time() - began > 35 * 60:
            print("rest now, then run again")
            return
        video = next((DATA / "meva-video-fresh").glob(f"{clip}*.avi"))
        dets, info, secs = detect_clip(str(video), str(DETECTOR), 5.0)
        dets.save(out)
        print(clip, f"{info.width}x{info.height}", f"{secs / 60:.1f} min",
              f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9:.2f} GB", flush=True)


def score() -> None:
    rows = [judge(c, OUT / f"{c}.npz") for c in test_clips()]
    show(rows)
    t = total(rows)
    ok = t["due"] >= MIN_LABELS and t["found_share"] >= FOUND_BAR and (t["real_share"] or 0) >= REAL_BAR
    verdict = "not enough evidence" if t["due"] < MIN_LABELS else "pass" if ok else "miss"
    (OUT / "score.json").write_text(json.dumps({"verdict": verdict, "all": t, "clips": rows}, indent=1) + "\n")
    print(verdict)


WHOLE = [Area("whole picture", ((-1e4, -1e4), (1e5, -1e4), (1e5, 1e5), (-1e4, 1e5)), ("vehicle",))]


def practice_clips() -> tuple[list[Path], list[Path]]:
    """Today's saved detections of every labelled clip already used: the two cameras with a drawn
    area, and the others, whose whole picture counts. G339 of 11 March turns all the time and is
    left out, as the app does."""
    boxed = {p.name[:-9] for d in ("meva-geom-dev", "meva-geom-test") for p in (DATA / d).rglob("*.geom.yml")}
    used = [p for p in sorted(OLD_DETS.glob("*.npz")) if p.stem in boxed and not (p.stem[-4:] == "G339" and "03-11" in p.stem)]
    two = [OUT / f"{c}.npz" for c in test_clips()] + [p for p in used if p.stem[-4:] in ("G424", "G436")]
    return two, [p for p in used if p not in two]


def practice() -> None:
    """All of these clips were looked at while the rule was made, so this is no test."""
    two, other = practice_clips()
    with ProcessPoolExecutor(3) as pool:
        for name, way in (("the rule", by_the_rule), ("the diary", by_the_diary)):
            here = [pool.submit(judge, p.stem, p, way) for p in two]
            there = [pool.submit(judge, p.stem, p, way, WHOLE) for p in other]
            print(name, "G424 and G436:", total([r.result() for r in here]))
            print(name, "other cameras:", total([r.result() for r in there]), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("old", "count", "detect", "score", "practice"):
        sys.exit(__doc__)
    {"old": old, "count": count, "detect": detect, "score": score, "practice": practice}[sys.argv[1]]()
