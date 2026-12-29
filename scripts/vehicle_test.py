"""The vehicle test: stops and departures on new video, as the app reads it (planning/VEHICLE_TEST.md).

  vehicle_test.py pick     the clips the rule gives, from the labels on disk; must equal selection/vehicle_test.json
  vehicle_test.py fetch    download the box files and the videos (batch 12 in docs/DOWNLOADS.md), after the owner's yes
  vehicle_test.py count    how many marked moments are due; opens no video
  vehicle_test.py detect   read the videos, one after another; stops after 30 minutes, run again
  vehicle_test.py score    the one scoring run
  vehicle_test.py practice the same reading and scoring on two clips already used, to check this script
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import arrival_test as stops  # noqa: E402

DATA, OUT = stops.DATA, ROOT / "runs/vehicle_test"
LIST = ROOT / "selection/vehicle_test.json"
VIDEOS, BOXES = "meva-video-vehicles", "meva-geom-vehicles"
CAMERA_MIN, CLIP_MIN = 60, 8  # marked moments: in all unseen clips of a camera, and in one clip
MIN_DUE = 40
WORK_MIN = 30
PRACTICE = ("2018-03-12.11-10-00.11-15-00.hospital.G436", "2018-03-12.10-05-01.10-10-01.school.G328")


def clips() -> list[dict]:
    return json.loads(LIST.read_text())["clips"]


def _when(clip: str) -> tuple[str, str, int, int]:
    day, a, b, _, cam = clip.split(".")
    s = [sum(int(v) * k for v, k in zip(x.split("-"), (3600, 60, 1), strict=True)) for x in (a, b)]
    return cam, day, *s


def pick() -> None:
    seen, unseen = defaultdict(list), defaultdict(list)
    for p in [*DATA.glob("meva-video-*/*.avi"), *DATA.glob("gate-count-videos/*.mp4")]:
        if p.parent.name != VIDEOS:
            cam, day, a, b = _when(re.sub(r"(\.r13)?\.(avi|mp4)$", "", p.name))
            seen[cam, day].append((a, b))
    for p in (DATA / "meva-labels").rglob("*.activities.yml"):
        clip = p.name.removesuffix(".activities.yml")
        cam, day, a, b = _when(clip)
        n = Counter(re.findall(r"act2['\"]?: *\{ *['\"]?([a-z_]+)", p.read_text()))
        if not any(min(b, y) > max(a, x) for x, y in seen[cam, day]):
            unseen[cam].append((-n["vehicle_stops"] - n["vehicle_starts"], clip, day))
    out = []
    for _, found in sorted(unseen.items()):
        found.sort()
        if -sum(n for n, *_ in found) >= CAMERA_MIN:
            first = found[0]
            out += [x[1] for x in (first, next(x for x in found if x[2] != first[2])) if -x[0] >= CLIP_MIN]
    print(*out, sep="\n")
    print("as listed" if out == [c["clip"] for c in clips()] else "NOT AS LISTED")


def fetch() -> None:
    from fetch_clips import API, BUCKET
    from fetch_stay import resume_download

    log = []
    for c in clips():
        for url, where, size in (
                (f"{API}/{urllib.parse.quote(c['geom_path'], safe='')}/raw?ref=master", f"{BOXES}/{c['geom_path']}", c["geom_bytes"]),
                (f"{BUCKET}/{c['video_key']}", f"{VIDEOS}/{Path(c['video_key']).name}", c["video_bytes"])):
            dest = DATA / where
            dest.parent.mkdir(parents=True, exist_ok=True)
            n, digest = resume_download(url, dest)
            if n != size:
                dest.unlink()
                raise SystemExit(f"not the file expected: {where}")
            log.append(f"{where}\t{n}\t{digest}")
            print(f"ok {dest.name} {n / 1e6:.1f} MB", flush=True)
    (DATA / VIDEOS / "manifest.tsv").write_text("path\tbytes\tsha256\n" + "\n".join(log) + "\n")


def count() -> None:
    n: Counter = Counter()
    for c in clips():
        areas, k = stops.areas_of(c["camera"]), Counter()
        for m in stops.labels_of(c["clip"]):
            k["no box" if m.box is None else "outside" if not stops.inside(m.box, areas) else "pauses" if m.pause else "due"] += 1
        print(c["clip"][:19], c["camera"], dict(k))
        n += k
    print("all", dict(n), "enough" if n["due"] >= MIN_DUE else "NOT ENOUGH")


def read(wanted: list[str]) -> None:
    """The app's own reading of a video, with the view at the start as the camera's home view."""
    from phone_run import NEWER, detect_part

    from scenelog.newer import Newer
    from scenelog.setup import picture
    from scenelog.tracking import probe
    from scenelog.view import edges

    OUT.mkdir(parents=True, exist_ok=True)
    todo = [c for c in wanted if not (OUT / f"{c}.npz").exists()]
    detector, began = Newer(NEWER) if todo else None, time.time()
    for clip in todo:
        if time.time() - began > WORK_MIN * 60:
            print("rest now, then run again")
            return
        video, t0 = next(DATA.glob(f"meva-video-*/{clip}*.avi")), time.time()
        part = detect_part(str(video), detector, probe(str(video)), [], 0.0, stops.LENGTH_S, 5.0, edges(picture(video, 0.0)))
        np.savez_compressed(OUT / f"{clip}.npz", **part)
        print(clip, f"{len(part['frame_times'])} pictures in {time.time() - t0:.0f} s", flush=True)
    print("all read")


def judge(clip: str) -> dict:
    from phone_run import VIEW_THRESHOLD

    from scenelog.scene import join_clips, load_scene, stand_events, stand_visits
    from scenelog.view import off_view_spans

    z = np.load(OUT / f"{clip}.npz")
    paused = off_view_spans(z["view_times"], z["view_scores"], VIEW_THRESHOLD)
    scene = load_scene(ROOT / f"selection/scenes/arrival_{clip[-4:].lower()}.json")

    def diary(found, _areas) -> list[dict]:
        out = []
        for v in stand_visits(scene, join_clips([(0.0, stops.LENGTH_S, stand_events(scene, found, paused))])):
            out += [{"event": "stopped", "time_s": v["start_s"], "place": v["place"], "box": v["box"]}] * v["arrived"]
            out += [{"event": "left", "time_s": v["end_s"], "place": v["place"], "box": v["end_box"]}] * v["departed"]
        return out

    return stops.judge(clip, OUT / f"{clip}.npz", diary, paused=paused) | {"paused": paused}


def show(rows: list[dict]) -> dict:
    for r in rows:
        print(r["clip"][:19], r["clip"][-4:], f"found {r['found']} of {r['due']}, real {r['real']} of {r['logged']}",
              f"looking elsewhere: {r['paused']}" if r["paused"] else "")
    for cam in sorted({r["clip"][-4:] for r in rows}):
        print(cam, stops.total([r for r in rows if r["clip"].endswith(cam)]))
    t = stops.total(rows)
    print("all", t)
    return t


def score() -> None:
    if (OUT / "score.json").exists():
        raise SystemExit("this test has been scored; it runs once")
    rows = [judge(c["clip"]) for c in clips()]
    t = show(rows)
    ok = (t["found_share"] or 0) >= stops.FOUND_BAR and (t["real_share"] or 0) >= stops.REAL_BAR
    verdict = "not enough evidence" if t["due"] < MIN_DUE else "pass" if ok else "miss"
    (OUT / "score.json").write_text(json.dumps({"verdict": verdict, "all": t, "clips": rows}, indent=1) + "\n")
    print(verdict)


def practice() -> None:
    read(list(PRACTICE))
    show([judge(c) for c in PRACTICE])


if __name__ == "__main__":
    modes = {"pick": pick, "fetch": fetch, "count": count, "detect": lambda: read([c["clip"] for c in clips()]), "score": score,
             "practice": practice}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        sys.exit(__doc__)
    modes[sys.argv[1]]()
