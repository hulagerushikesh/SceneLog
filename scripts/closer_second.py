"""The second zoom check (planning/SECOND_ZOOM_CHECK.md), on the parts of the clips the first one skipped.

``detect`` reads those parts, the whole picture and the enlarged square, and
keeps every detection. ``speed`` reads the same short pieces both ways, in
turn. ``score`` works out the rule's numbers. ``sheet`` makes pictures of 60
random extra tracks to look at by eye (kept on this laptop, never published).

Usage (isolated, it reads downloaded video and labels)::

    .venv/bin/python -I scripts/closer_second.py detect --videos DIR ... --out runs/closer2
"""
from __future__ import annotations

import argparse
import json
import resource
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import closer_look as first  # noqa: E402
from scenelog.areas import Area  # noqa: E402
from scenelog.tracking import closer_square, detect_size, detect_views, looks, make_detector, people_in, probe  # noqa: E402

FPS, LEAST_S, LINE_S = 5, 20, 2
WAYS = ("today", "place")


def pieces(args) -> list[tuple[str, str, Path, int, int]]:
    """(clip, camera, folder, start, length): what lies before and after the first check's 2.5 minutes."""
    out = []
    for clip, camera in first.clips():
        old = Path(args.first) / f"{clip}.npz"
        if not old.exists():
            continue  # no labelled people in this clip
        used = np.load(old)["frame_times"]
        end = int(probe(str(first.video_of(clip, args.videos))).duration_s) if args.videos else 300
        for part, a, b in (("before", 0, int(used[0])), ("after", int(np.ceil(used[-1])) + 1, end)):
            if b - a >= LEAST_S:
                out.append((clip, camera, Path(args.out) / part, a, b - a))
    return out


def done(args) -> list[tuple[str, str, Path]]:
    return [(c, cam, d) for c, cam in first.clips() for part in ("before", "after")
            if (d := Path(args.out) / part) and (d / f"{c}.npz").exists()]


def detect(args) -> int:
    detector = make_detector(str(first.DETECTOR))
    for clip, camera, folder, start, length in pieces(args):
        folder.mkdir(parents=True, exist_ok=True)
        f = folder / f"{clip}.npz"
        if f.exists():
            continue
        video = str(first.video_of(clip, args.videos))
        info = probe(video)
        size, small = (info.width, info.height), detect_size(info, detector.input_size)
        scale = np.array([size[0] / small[0], size[1] / small[1]] * 2)
        square, rows, times, t0 = closer_square(first.PLACES[camera], size), [], [], time.perf_counter()
        for n, (whole, (near,)) in enumerate(looks(video, FPS, small, [square], detector.input_size, start, length)):
            t = round(start + n / FPS, 1)
            times.append(t)
            rows += [[t, d.class_id, d.score, *(d.xyxy * scale), first.WHOLE] for d in detector.detect(whole)]
            rows += [[t, *r, first.PLACE] for r in people_in(detector, near, square, size)]
        np.savez_compressed(f, rows=np.array(rows, float).reshape(-1, 8), frame_times=np.array(times), size=size)
        print(json.dumps({"clip": clip, "from_s": start, "video_s": length, "seconds": round(time.perf_counter() - t0, 1)}),
              flush=True)
    return 0


def speed(args) -> int:
    """Both ways on the same 30 seconds of six pieces, taking turns at going first."""
    detector, spent = make_detector(str(first.DETECTOR)), {w: 0.0 for w in WAYS}
    for i, (clip, camera, _, start, _) in enumerate(pieces(args)[::3][:6]):
        video = str(first.video_of(clip, args.videos))
        info = probe(video)
        square = closer_square(first.PLACES[camera], (info.width, info.height))
        for way in WAYS[::-1] if i % 2 else WAYS:
            t0 = time.perf_counter()
            for _ in detect_views(detector, video, info, FPS, [square] if way == "place" else [], start, 30):
                pass
            spent[way] += time.perf_counter() - t0
    out = {"seconds": {w: round(s, 1) for w, s in spent.items()}, "ratio": round(spent["place"] / spent["today"], 2),
           "memory_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2)}
    (Path(args.out) / "speed.json").write_text(json.dumps(out) + "\n")
    print(out)
    return 0


def held(clip: str, camera: str, folder: Path, way: str = "place") -> dict:
    """Who was followed by which track, second by second, today and the other ``way``."""
    ways, f = ("today", way), folder / f"{clip}.npz"
    times, area = np.load(f)["frame_times"], Area(camera, tuple(map(tuple, first.PLACES[camera])))
    tracks = {w: first.follow(f, w) for w in ways}
    n, on = {w: [0, 0] for w in ways}, {w: {} for w in ways}
    near: dict[str, dict[int, int]] = {}
    for s, people in first.labels(clip).items():
        if not times[0] + 1 <= s <= times[-1]:
            continue
        for w in ways:
            here = first.at_second(tracks[w], s)
            got = first.pairs(people, here)
            for i, (oid, b) in enumerate(people):
                small = b[3] - b[1] < first.SMALL_PX and bool(area.contains(np.array([[(b[0] + b[2]) / 2, b[3]]]))[0])
                n[w][0] += small and i in got
                n[w][1] += small
                if i in got:
                    tid = here[got[i]][0]
                    on[w][oid, s] = tid
                    if small and w == way:
                        near.setdefault(oid, {})[tid] = near.setdefault(oid, {}).get(tid, 0) + 1
    both = on["today"].keys() & on[way].keys()
    one = {}
    for w in ways:
        per: dict[str, dict[int, int]] = {}
        for oid, s in both:
            t = on[w][oid, s]
            per.setdefault(oid, {})[t] = per.setdefault(oid, {}).get(t, 0) + 1
        one[w] = [sum(max(v.values()) for v in per.values()), len(both)]
    lines = [c for v in near.values() if (c := sum(k >= LINE_S for k in v.values()))]
    return {"camera": camera, "followed": n, "one_piece": one, "people": len(lines), "lines": sum(lines)}


def score(args) -> int:
    with ProcessPoolExecutor(3) as pool:
        got = list(pool.map(held, *zip(*done(args), strict=True)))
    out = summed(got, WAYS)
    (Path(args.out) / "score.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return 0


def summed(got: list[dict], ways: tuple[str, str]) -> dict:
    """The rule's numbers from every piece of video."""
    out: dict = {"pieces": len(got), "followed": {}, "one_piece": {}, "lines": {}}
    for w in ways:
        per = {c: np.sum([g["followed"][w] for g in got if g["camera"] == c] or [[0, 0]], axis=0).tolist() for c in first.PLACES}
        out["followed"][w] = {"cameras": per, "share": round(float(np.mean([a / b for a, b in per.values() if b])), 3)}
        a, b = np.sum([g["one_piece"][w] for g in got], axis=0).tolist()
        out["one_piece"][w] = [a, b, round(a / max(b, 1), 3)]
    for c in first.PLACES:
        out["lines"][c] = [sum(g[k] for g in got if g["camera"] == c) for k in ("people", "lines")]
    people, lines = (sum(v[i] for v in out["lines"].values()) for i in (0, 1))
    out["lines"]["all"] = [people, lines, round(lines / max(people, 1), 2)]
    return out


def sheet(args) -> int:
    first.make_sheet([(c, cam, str(d), "place") for c, cam, d in done(args)], args)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["detect", "speed", "score", "sheet"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--first", default=str(ROOT / "runs/closer"), help="where the first check kept its detections")
    ap.add_argument("--videos", nargs="*", default=[])
    ap.add_argument("--way", default="place")
    ap.add_argument("--count", type=int, default=60)
    args = ap.parse_args()
    return {"detect": detect, "speed": speed, "score": score, "sheet": sheet}[args.mode](args)


if __name__ == "__main__":
    sys.exit(main())
