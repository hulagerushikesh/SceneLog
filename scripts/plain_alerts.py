"""SceneLog's diary beside what ordinary cameras already do (planning/PLAIN_ALERTS.md). Used video only.

  plain_alerts.py motion   how much of each drawn area changes, picture by picture (about 5 minutes)
  plain_alerts.py score    how many marked moments each kind of alert shows, and for how many seconds of watching
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import arrival_test as stops  # noqa: E402
from scenelog.areas import foot  # noqa: E402
from scenelog.stands import Spots  # noqa: E402
from scenelog.tracking import COCO_VEHICLE, Detections, _iou, frames, probe  # noqa: E402

OUT = ROOT / "runs/plain_alerts"
FPS, SIZE = 5.0, (640, 360)
DETS = ROOT / "runs/detector_stops/newer"
MIN_S, AROUND_S = 1.0, 5.0  # an alarm needs a second; a clip has this much before and after
QUIET, LONGEST = (30, 0, 10, 60), (30, 10, 60)  # the first of each is the main one
SHARES, SURE, STILL = (0.02, 0.01, 0.05), (0.5, 0.4, 0.6), (5, 10, 30)
SPOT = 0.7  # overlap of a vehicle that has not moved
EMPTY = 0.5  # a spot is empty when a vehicle was on it in at most this share of the pictures
DRAWS = 2000
CHANGED = 25  # of 255, the usual value for "this dot changed"


def clips() -> list[str]:
    return [p.stem for part in stops.practice_clips() for p in part]


def motion(clip: str) -> str:
    """The share of each area that changed: against the picture before, and against the learned background."""
    out = OUT / f"{clip}.npz"
    if out.exists():
        return clip + " was there"
    t0, video = time.time(), str(next(stops.DATA.glob(f"meva-video-*/{clip}*.avi")))
    assert "vehicles" not in Path(video).parent.name, "the videos of 8 January stay closed"
    cv2.setNumThreads(1)
    info, masks = probe(video), []
    for a in stops.areas_of(clip[-4:]):
        m = np.zeros(SIZE[::-1], np.uint8)
        cv2.fillPoly(m, [np.round(np.array(a.polygon) * np.array(SIZE) / (info.width, info.height)).astype(np.int32)], 1)
        masks.append(m.astype(bool))
    learned, before, rows = cv2.createBackgroundSubtractorMOG2(), None, []
    for picture in frames(video, FPS, SIZE):
        grey = cv2.GaussianBlur(cv2.cvtColor(np.ascontiguousarray(picture), cv2.COLOR_RGB2GRAY), (5, 5), 0)
        front = learned.apply(grey) == 255  # 127 is a shadow
        moved = np.zeros_like(front) if before is None else cv2.absdiff(grey, before) > CHANGED
        rows.append([[moved[m].mean(), front[m].mean()] for m in masks])
        before = grey
    np.savez_compressed(out, share=np.array(rows, np.float32))  # picture, area, (before, background)
    return f"{clip} {len(rows)} pictures in {time.time() - t0:.0f} s"


def read() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(3) as pool:
        for line in pool.map(motion, clips()):
            print(line, flush=True)
    print("all read")


def spans(on: np.ndarray) -> list[tuple[float, float]]:
    """(from, to) in seconds where ``on`` holds for at least MIN_S."""
    edge = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    return [(a / FPS, b / FPS) for a, b in edge.reshape(-1, 2) if (b - a) / FPS >= MIN_S]


def counted(n: np.ndarray) -> list[tuple[float, float]]:
    """The moments at which the number of vehicles became another one and stayed so for MIN_S."""
    k, now, out = round(MIN_S * FPS), None, []
    for i in range(len(n) - k + 1):
        if n[i] != now and (n[i:i + k] == n[i]).all():
            if now is not None:
                out.append((i / FPS, i / FPS))
            now = n[i]
    return out


def still(rows: np.ndarray, need_s: float, spots_of: Spots | None = None) -> list[dict]:
    """When a vehicle came to rest and when its spot was empty again, from single pictures, nobody followed.
    With ``spots_of``, the spot must also have been empty 2 to 8 seconds before or after, by every detection."""
    spots: list[dict] = []
    done: list[dict] = []
    for t in np.unique(rows[:, 0]):
        done += [s for s in spots if t - s["last"] > need_s]
        spots = [s for s in spots if t - s["last"] <= need_s]
        for box in rows[rows[:, 0] == t, 3:7]:
            on = _iou(box, np.array([s["box"] for s in spots])) if spots else np.zeros(0)
            if len(on) and on.max() >= SPOT:
                s = spots[int(on.argmax())]
                s["n"], s["last"] = s["n"] + (t > s["last"]), t
            else:
                spots.append({"box": box, "first": t, "last": t, "n": 1})
    out = []
    for s in done + spots:
        if s["last"] - s["first"] >= need_s and s["n"] >= (s["last"] - s["first"]) * FPS / 2:
            for event, t, is_one, a, b in (("stopped", s["first"], s["first"] >= MIN_S, -8, -2),
                                           ("left", s["last"], stops.LENGTH_S - s["last"] > need_s, 2, 8)):
                if is_one and (spots_of is None or (spots_of.share(s["box"], t + a, t + b) or 0.0) <= EMPTY):
                    out.append({"event": event, "time_s": float(t), "box": s["box"]})
    return sorted(out, key=lambda e: e["time_s"])


def quieted(alarms: list[tuple[float, float]], quiet_s: float) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for a, b in sorted(alarms):
        if not out or a - out[-1][1] >= quiet_s:
            out.append((a, b))
    return out


def watched(alarms: list[tuple[float, float]], longest_s: float) -> np.ndarray:
    """Which tenths of a second are in a clip."""
    w = np.zeros(int(stops.LENGTH_S * 10), bool)
    for a, b in alarms:
        start = a - AROUND_S
        w[max(0, round(start * 10)):max(0, round(min(b + AROUND_S, start + longest_s) * 10))] = True
    return w


def one(clip: str) -> dict:
    """{way: (alarms, shown moments, seconds, alarms whose clip has no marked moment)} and what is due."""
    areas = stops.areas_of(clip[-4:])
    labels = [m for m in stops.labels_of(clip) if m.box is not None and stops.inside(m.box, areas)]
    middle = lambda m: (m.start_s + m.end_s) / 2  # noqa: E731
    due = [middle(m) for m in labels if not m.pause]
    found = Detections.load(DETS / f"{clip}.npz")
    share = np.load(OUT / f"{clip}.npz")["share"]
    out: dict = {}

    def add(name: str, by_area: list[list[tuple[float, float]]], longest_s: float) -> None:
        alarms = [x for part in by_area for x in part]
        w = watched(alarms, longest_s)
        empty = sum(not any(watched([x], longest_s)[min(2999, int(middle(m) * 10))] for m in labels) for x in alarms)
        out[name] = (len(alarms), sum(bool(w[min(2999, int(t * 10))]) for t in due), float(w.sum() / 10), empty)

    log = stops.by_the_diary(found, areas)
    add("SceneLog", [[(e["time_s"], e["time_s"]) for e in log]], 2 * AROUND_S)
    raw: dict = {}
    lines = {"SceneLog": log}
    for k, how in enumerate(("picture before", "background")):
        for s in SHARES:
            raw[f"A movement, {how}, {s:.0%}"] = [spans(share[:, a, k] >= s) for a in range(len(areas))]
    vehicles = found.rows[np.isin(found.rows[:, 1], list(COCO_VEHICLE))]
    for s in SURE:
        sure = vehicles[vehicles[:, 2] >= s]
        here = [sure[a.contains(foot(sure[:, 3:7]))] if len(sure) else sure for a in areas]
        raw[f"B vehicles counted, {s}"] = [counted(np.array([(h[:, 0] == t).sum() for t in found.frame_times])) for h in here]
        if s == SURE[0]:
            for n in STILL:
                for name, spots in (("D standing still", None), ("F standing still, spot checked", Spots(found))):
                    events = [still(h, n, spots) for h in here]
                    raw[f"{name}, {n} s"] = [[(e["time_s"], e["time_s"]) for e in x] for x in events]
                    lines[f"{name}, {n} s"] = [e for x in events for e in x]
    for name, by_area in raw.items():
        for q in QUIET:
            for longest in LONGEST:
                add(f"{name}, quiet {q}, clip {longest}", [quieted(x, q) for x in by_area], longest)
    strict = {}  # as in the vehicle test: the right kind, time and vehicle. (found, real lines, lines)
    asked = {j for j, m in enumerate(labels) if not m.pause}
    for name, log in lines.items():
        got = stops.match(log, labels)
        strict[name] = (len(asked & set(got.values())), len(got), len(log))
        strict[name + ", missed by SceneLog"] = (len(asked & set(got.values()) - set(stops.match(lines["SceneLog"], labels).values())), 0, 0)
    return {"clip": clip, "due": len(due), "strict": strict, "ways": out}


def main_number(table: np.ndarray, names: list[str]) -> tuple[float | None, int | None]:
    """The cheapest other way that shows as many moments, in SceneLog's seconds. ``table``: way, (alarms, shown, seconds, empty)."""
    ok = [i for i in range(1, len(names)) if table[i, 1] >= table[0, 1]]
    if not ok or not table[0, 2]:
        return None, None
    best = min(ok, key=lambda i: table[i, 2])
    return table[best, 2] / table[0, 2], best


def report(rows: list[dict], title: str) -> dict:
    names = list(rows[0]["ways"])
    each = np.array([[r["ways"][n] for n in names] for r in rows])  # clip, way, number
    t, due, hours = each.sum(0), sum(r["due"] for r in rows), len(rows) * stops.LENGTH_S / 3600
    first = [i for i, n in enumerate(names) if not n.startswith("F")]  # the rules as first written, before F was added
    ratio, best = main_number(t, names)
    rng = np.random.default_rng(20270102)
    drawn = [main_number(each[rng.integers(0, len(rows), len(rows))].sum(0), names)[0] for _ in range(DRAWS)]
    some = [d for d in drawn if d is not None]
    clock = float(sum(r["due"] * r["ways"]["SceneLog"][2] for r in rows)) / stops.LENGTH_S  # as many seconds in each video
    even = due * t[0, 2] / (len(rows) * stops.LENGTH_S)  # the same seconds spread over all videos
    print(f"\n{title}: {due} moments, {hours:.1f} hours")
    for name in rows[0]["strict"]:
        print("   strict:", name, np.sum([r["strict"][name] for r in rows], 0).tolist())
    print(f"the clock shows {even:.1f} (or {clock:.1f} with SceneLog's seconds in each video)")
    shown = {0, *([best] if best else [])} | {i for i, n in enumerate(names) if n.endswith(f"quiet {QUIET[0]}, clip {LONGEST[0]}")}
    for i in sorted(shown):
        print(f"{names[i]:58} alarms/h {t[i, 0] / hours:6.0f}  shown {t[i, 1]:3.0f}  min/h {t[i, 2] / 60 / hours:5.1f}  no mark {t[i, 3] / max(1, t[i, 0]):4.0%}")
    most = {k: max((t[i, 1], -t[i, 2], names[i]) for i in range(len(names)) if names[i].startswith(k)) for k in "ABDF"}
    print("most shown by each:", {k: (int(v[0]), round(-v[1] / 60 / hours, 1), v[2]) for k, v in most.items()})
    for k in "ABDF":
        some_k = [0] + [i for i, n in enumerate(names) if n.startswith(k)]
        r, j = main_number(t[some_k], [names[i] for i in some_k])
        print(f"   cheapest {k} that shows as many:", r and round(r, 2), r and names[some_k[j]])
    print("   without F:", round(main_number(t[first], [names[i] for i in first])[0] or 0, 2))
    print("main number", ratio and round(ratio, 2), best and names[best], "range", np.percentile(some, [2.5, 97.5]).round(2).tolist() if some else None,
          f"none as good in {1 - len(some) / DRAWS:.0%} of the draws")
    return {"due": due, "clock": even, "main": ratio, "best": best and names[best], "ways": {n: t[i].tolist() for i, n in enumerate(names)}}


def score() -> None:
    with ProcessPoolExecutor(3) as pool:
        rows = list(pool.map(one, clips()))
    out = {"all": report(rows, "all"), "without G436": report([r for r in rows if not r["clip"].endswith("G436")], "without G436"), "clips": rows}
    (OUT / "practice.json").write_text(json.dumps(out) + "\n")


if __name__ == "__main__":
    modes = {"motion": read, "score": score}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        sys.exit(__doc__)
    modes[sys.argv[1]]()
