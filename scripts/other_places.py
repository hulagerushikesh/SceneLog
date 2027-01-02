"""The test in places SceneLog has never seen (planning/OTHER_PLACES.md): VIRAT Ground, 34 clips.

  other_places.py labels   fetch the label files (batch 13 in docs/DOWNLOADS.md), after the owner's yes
  other_places.py count    how many stops and departures are marked; opens no video
  other_places.py videos   fetch the videos, only when enough are marked
  other_places.py stills   the first picture of every recording, to draw the areas on; nothing else is looked at
  other_places.py due      how many marked moments lie in the drawn areas
  other_places.py detect   read the videos as the app does; refuses before the 8 January test is scored
  other_places.py score    the one scoring run
  other_places.py practice the same scoring on two used clips, which must give the vehicle test's own numbers
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402

import arrival_test as stops  # noqa: E402
import vehicle_test  # noqa: E402
from fetch_stay import resume_download  # noqa: E402
from scenelog import meva  # noqa: E402
from scenelog.matching import LabelledEvent  # noqa: E402

LIST = ROOT / "selection/other_places.json"
LABELS, VIDEOS = stops.DATA / "virat-labels", stops.DATA / "virat-video"
LABEL_URL = "https://gitlab.kitware.com/api/v4/projects/viratdata%2Fviratannotations/repository/files"
VIDEO_URL = "https://data.kitware.com/api/v1/item"
NAMES = {"vehicle_stopping": "vehicle_stops", "vehicle_starting": "vehicle_starts"}  # VIRAT's names, and MEVA's
VEHICLES = meva.VEHICLE_TYPES | {"construction_vehicle"}
STAND_S, STILL = 5.0, 0.25  # a stop is due when its own boxes stay within a quarter of their size for this long
MIN_DUE = 40
OUT = ROOT / "runs/other_places"
EDGE_S = 8.0  # as far as SceneLog looks before and after a stand: nearer to a clip's start or end is counted apart


def clips() -> list[dict]:
    return json.loads(LIST.read_text())["clips"]


def _keep(where: Path, log: list[tuple]) -> None:
    (where / "manifest.tsv").write_text("".join(f"{n}\t{size}\t{digest}\n" for n, size, digest in sorted(log)))


def labels() -> None:
    LABELS.mkdir(parents=True, exist_ok=True)

    def one(name: str) -> tuple:
        path = urllib.parse.quote(f"validate/{name}", safe="")
        return (name, *resume_download(f"{LABEL_URL}/{path}/raw?ref=master", LABELS / name))

    with ThreadPoolExecutor(4) as pool:
        log = list(pool.map(one, [f"{c['clip']}.{k}.yml" for c in clips() for k in ("activities", "types", "geom")]))
    _keep(LABELS, log)
    print(len(log), "label files,", sum(n for _, n, _ in log), "bytes")


@dataclass
class Mark(stops.Moment):
    by_marks: bool = False  # a pause by the 8 January rule: a stop and a start on the same spot within 5 seconds


def fps_of(clip: str) -> float:
    return 30.0 if clip[8:12] == "0002" else 30000 / 1001  # as the videos say; the marks count pictures


def stands(track: dict[int, tuple], at: float, event: str, fps: float = 30.0) -> bool:
    """Whether the marked boxes stay in one place for STAND_S, from about the moment of rest (or until the start)."""
    t = np.array(sorted(track)) / fps
    box = np.array([track[round(x * fps)] for x in t], float)
    middle, size = (box[:, :2] + box[:, 2:]) / 2, box[:, 2:] - box[:, :2]
    for late in np.arange(-2.0, 3.01, 0.2):
        a = at + late if event == "stopped" else at - late - STAND_S
        on = (t >= a) & (t <= a + STAND_S)
        if on.sum() >= 2 * STAND_S and t[on][0] <= a + 0.5 and t[on][-1] >= a + STAND_S - 0.5:
            away = np.abs(middle[on] - np.median(middle[on], axis=0)) / np.median(size[on], axis=0)
            if away.max() <= STILL:
                return True
    return False


def _read_marks(clip: str) -> list[dict]:
    """The marks of one clip, kept in runs/ since the box files are slow to read."""
    kept = OUT / "marks" / f"{clip}.json"
    if kept.exists():
        return json.loads(kept.read_text())
    fps = fps_of(clip)
    at = {k: LABELS / f"{clip}.{k}.yml" for k in ("activities", "types", "geom")}
    acts, types = meva.load_activities(at["activities"], set(NAMES)), meva.load_types(at["types"])
    who = {a.activity_id: next((i for i in a.actor_ids if types.get(i, "").lower() in VEHICLES), None) for a in acts}
    geom = meva.load_geometry(at["geom"], ids={v for v in who.values() if v is not None})
    found = []
    for a in acts:
        track = geom.get(who[a.activity_id], {})
        near = {f / fps: b for f, b in track.items() if a.start_frame - 2 * fps <= f <= a.end_frame + 2 * fps}
        found.append(LabelledEvent(NAMES[a.name], a.start_frame / fps, a.end_frame / fps, near, a.activity_id))
    out = [{"event": m.event, "start_s": m.start_s, "end_s": m.end_s, "boxes": list(m.boxes.items()), "at": m.at, "box": m.box,
            "by_marks": m.pause, "stands": m.box is not None and stands(geom[who[a.activity_id]], m.at, m.event, fps)}
           for a, m in zip(acts, stops.moments(found), strict=True)]
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(out))
    return out


def labels_of(clip: str) -> list[Mark]:
    return [Mark(m["event"], m["start_s"], m["end_s"], {t: tuple(b) for t, b in m["boxes"]}, m["at"], m["box"] and tuple(m["box"]),
                 m["by_marks"] or not m["stands"], m["by_marks"]) for m in _read_marks(clip)]


def count() -> int:
    """Over the whole picture; the drawn areas and the clip edges will take some away."""
    n: dict[str, Counter] = {}
    with ProcessPoolExecutor(3) as pool:
        found = list(pool.map(labels_of, [c["clip"] for c in clips()]))
    for c, marked in zip(clips(), found, strict=True):
        k = Counter("no box" if m.box is None else "pauses by the marks" if m.by_marks else "never stands" if m.pause else "stands" for m in marked)
        n.setdefault(c["scene"], Counter()).update(k)
    for scene, k in sorted(n.items()):
        print(scene, dict(k))
    k = sum(n.values(), Counter())
    print("all", dict(k), "enough" if k["stands"] >= MIN_DUE else "NOT ENOUGH")
    return k["stands"]


def videos() -> None:
    VIDEOS.mkdir(parents=True, exist_ok=True)
    if count() < MIN_DUE:
        raise SystemExit("too few marked moments: no video is fetched")
    log = []
    for c in clips():
        dest = VIDEOS / f"{c['clip']}.mp4"
        n, digest = resume_download(f"{VIDEO_URL}/{c['item']}/download", dest)
        if n != c["video_bytes"]:
            dest.unlink()
            raise SystemExit(f"{dest.name}: {n} bytes, {c['video_bytes']} expected")
        log.append((dest.name, n, digest))
        print("ok", dest.name, f"{n / 1e6:.0f} MB", flush=True)
        _keep(VIDEOS, log)
    print("all", len(log), "videos,", sum(n for _, n, _ in log), "bytes")


def recording(clip: str) -> str:
    return clip[:14]  # VIRAT_S_000200


def stills() -> None:
    import cv2

    from scenelog.setup import picture

    (OUT / "stills").mkdir(parents=True, exist_ok=True)
    seen = set()
    for c in clips():
        if recording(c["clip"]) not in seen and (VIDEOS / f"{c['clip']}.mp4").exists():
            seen.add(recording(c["clip"]))
            still = picture(VIDEOS / f"{c['clip']}.mp4", 0.0)
            cv2.imwrite(str(OUT / "stills" / f"{recording(c['clip'])}.png"), still[:, :, ::-1])
            print(recording(c["clip"]), still.shape)


def areas_of(scene_file: Path) -> list:
    from scenelog.areas import Area
    from scenelog.scene import load_scene

    return [Area(p["name"], tuple(tuple(q) for q in p["polygon"]), ("vehicle",)) for p in load_scene(scene_file)["places"]]


def scene_of(clip: str) -> Path:
    return ROOT / f"selection/scenes/virat_{clip[8:12]}.json"


def _due(clip: str) -> tuple[str, Counter, Counter]:
    from scenelog.tracking import probe

    areas, length = areas_of(scene_of(clip)), probe(str(VIDEOS / f"{clip}.mp4")).duration_s
    k, first = Counter(), Counter()
    for m in labels_of(clip):
        where = "no box" if m.box is None else "outside" if not stops.inside(m.box, areas) else None
        first[where or ("pauses" if m.by_marks else "due")] += 1
        k[where or ("pauses" if m.pause else "due" if EDGE_S <= m.at <= length - EDGE_S else "near an edge")] += 1
    return clip, k, first


def due() -> None:
    n: dict[str, Counter] = {}
    first = Counter()
    with ProcessPoolExecutor(3) as pool:
        for clip, k, f in pool.map(_due, [c["clip"] for c in clips()]):
            n.setdefault(clip[8:12], Counter()).update(k)
            first += f
    for scene, k in sorted(n.items()):
        print(scene, dict(k))
    k = sum(n.values(), Counter())
    print("all", dict(k), "enough" if k["due"] >= MIN_DUE else "NOT ENOUGH")
    print("scenes with 5 or more:", sum(x["due"] >= 5 for x in n.values()), "; by the 8 January rule:", dict(first))


def after_the_first_test() -> None:
    if not (vehicle_test.OUT / "score.json").exists():
        raise SystemExit("the test of 8 January comes first; these videos stay unread until it is scored")


def detect() -> None:
    after_the_first_test()
    from phone_run import NEWER, detect_part

    from scenelog.newer import Newer
    from scenelog.setup import picture
    from scenelog.tracking import probe
    from scenelog.view import edges

    OUT.mkdir(parents=True, exist_ok=True)
    detector, began = Newer(NEWER), time.time()
    for c in clips():
        out, video = OUT / f"{c['clip']}.npz", VIDEOS / f"{c['clip']}.mp4"
        if out.exists():
            continue
        if time.time() - began > vehicle_test.WORK_MIN * 60:
            print("rest now, then run again")
            return
        info = probe(str(video))
        part = detect_part(str(video), detector, info, [], 0.0, info.duration_s, 5.0, edges(picture(video, 0.0)))
        np.savez_compressed(out, **part, length_s=info.duration_s)
        print(c["clip"], len(part["frame_times"]), "pictures", flush=True)
    print("all read")


def judge(clip: str, dets: Path, scene_file: Path, labels: list, length_s: float, edge_s: float = EDGE_S) -> dict:
    """What the app's diary says, beside the marks. Marks and lines nearer than ``edge_s`` to a clip's end are left out."""
    from phone_run import VIEW_THRESHOLD

    from scenelog.scene import join_clips, load_scene, stand_events, stand_visits
    from scenelog.tracking import Detections
    from scenelog.view import off_view_spans

    z, scene, areas = np.load(dets), load_scene(scene_file), areas_of(scene_file)
    paused = off_view_spans(z["view_times"], z["view_scores"], VIEW_THRESHOLD)
    log = []
    for v in stand_visits(scene, join_clips([(0.0, length_s, stand_events(scene, Detections.load(dets), paused))])):
        log += [{"event": "stopped", "time_s": v["start_s"], "place": v["place"], "box": v["box"]}] * v["arrived"]
        log += [{"event": "left", "time_s": v["end_s"], "place": v["place"], "box": v["end_box"]}] * v["departed"]
    got = stops.match(log, labels)
    asked = [j for j, m in enumerate(labels) if m.box is not None and not m.pause and stops.inside(m.box, areas)
             and edge_s <= m.at <= length_s - edge_s and not any(a <= m.at <= b for a, b in paused)]
    lines = [i for i, e in enumerate(log) if edge_s <= e["time_s"] <= length_s - edge_s]
    row = lambda m: {"event": m.event, "at": round(m.at, 1), "box": [round(v) for v in m.box]}  # noqa: E731
    return {"clip": clip, "due": len(asked), "found": sum(j in got.values() for j in asked), "logged": len(lines), "real": sum(i in got for i in lines),
            "paused": paused, "missed": [row(labels[j]) for j in asked if j not in got.values()], "not_labelled": [log[i] for i in lines if i not in got]}


def _one(clip: str) -> tuple[dict, dict]:
    """The number that counts, and the one by the 8 January rule with every mark and line in it."""
    dets = OUT / f"{clip}.npz"
    marks, length = labels_of(clip), float(np.load(dets)["length_s"])
    main = judge(clip, dets, scene_of(clip), marks, length)
    return main, judge(clip, dets, scene_of(clip), [replace(m, pause=m.by_marks) for m in marks], length, 0.0)


def spread(rows: list[dict]) -> dict:
    """The 95% range of both shares when whole recordings are drawn again: clips of one recording are not independent."""
    names = sorted({recording(r["clip"]) for r in rows})
    each = np.array([[sum(r[k] for r in rows if recording(r["clip"]) == n) for k in ("due", "found", "logged", "real")] for n in names])
    drawn = each[np.random.default_rng(20270102).integers(0, len(names), (2000, len(names)))].sum(1)
    share = lambda a, b: np.percentile(drawn[drawn[:, b] > 0][:, a] / drawn[drawn[:, b] > 0][:, b], [2.5, 97.5]).round(2).tolist()  # noqa: E731
    return {"recordings": len(names), "found": share(1, 0), "right": share(3, 2)}


def score() -> None:
    after_the_first_test()
    if (OUT / "score.json").exists():
        raise SystemExit("this test has been scored; it runs once")
    with ProcessPoolExecutor(3) as pool:
        rows, first = zip(*pool.map(_one, [c["clip"] for c in clips()]), strict=True)
    scenes = {n: stops.total([r for r in rows if r["clip"][8:12] == n]) for n in sorted({r["clip"][8:12] for r in rows})}
    for n, t in scenes.items():
        print(n, t)
    t, old, wide = stops.total(rows), stops.total(first), spread(rows)
    print("all", t, "range", wide, "\nby the 8 January rule", old)
    ok = (t["found_share"] or 0) >= stops.FOUND_BAR and (t["real_share"] or 0) >= stops.REAL_BAR
    verdict = "not enough evidence" if t["due"] < MIN_DUE else "met the bars here" if ok else "miss"
    few = sum(s["due"] >= 5 for s in scenes.values()) < 3
    (OUT / "score.json").write_text(json.dumps({"verdict": verdict, "too few scenes": few, "all": t, "range": wide, "by the 8 January rule": old,
                                                "scenes": scenes, "clips": rows}, indent=1, default=float) + "\n")
    print(verdict, "(fewer than three scenes with 5 or more)" if few else "")


def practice() -> None:
    for clip in vehicle_test.PRACTICE:
        scene = ROOT / f"selection/scenes/arrival_{clip[-4:].lower()}.json"
        mine = judge(clip, vehicle_test.OUT / f"{clip}.npz", scene, stops.labels_of(clip), stops.LENGTH_S, 0.0)
        theirs = vehicle_test.judge(clip)
        keys = ("due", "found", "logged", "real")
        print(clip, [mine[k] for k in keys], "the same" if all(mine[k] == theirs[k] for k in keys) else "NOT THE SAME")


if __name__ == "__main__":
    modes = {"labels": labels, "count": count, "videos": videos, "stills": stills, "due": due, "detect": detect, "score": score, "practice": practice}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        sys.exit(__doc__)
    modes[sys.argv[1]]()
