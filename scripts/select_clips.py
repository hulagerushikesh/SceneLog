"""Apply the clip selection rule in docs/DATA_SELECTION.md, mechanically.

Reads the batch-1 label folder, writes ``selection/clips.json`` (the rule's
output, committed) and prints a summary. With ``--s3-sizes`` it also looks up
each chosen clip's video file and size in the public MEVA bucket (a listing
only; nothing is downloaded).

Usage (isolated, it reads downloaded data)::

    .venv/bin/python -I scripts/select_clips.py LABEL_DIR [--s3-sizes]
"""
from __future__ import annotations

import argparse
import collections
import json
import random
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog import EVENT_TYPES  # noqa: E402
from scenelog.meva import Clip, load_activities  # noqa: E402

KITWARE = "annotation/DIVA-phase-2/MEVA/kitware"
IR_CAMERAS = {"G474", "G475", "G476", "G479"}
MIN_CAMERA_EVENTS = 20
CAMERAS_PER_SIDE = 3
BUSY_PER_CAMERA, QUIET_PER_CAMERA = 3, 1
SEED = 20261220
DEAL = ["test", "dev", "dev", "test"]  # repeats: test, dev, dev, test, test, dev, ...
BUCKET = "https://mevadata-public-01.s3.amazonaws.com"


def outdoor_colour_cameras(status_text: str) -> set[str]:
    seen: dict[str, set[str]] = {}
    for line in status_text.split()[1:]:
        cam, _date, ie = line.split("|")
        seen.setdefault(cam, set()).add(ie)
    return {c for c, v in seen.items() if v == {"ext"}} - IR_CAMERAS


def camera_sets(table_text: str) -> dict[str, str]:
    """Camera -> its most common camera set; 'skip'/'IR' become the camera itself."""
    votes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for line in table_text.splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[0].startswith("#"):
            continue
        try:
            clip = Clip.parse(parts[0])
        except ValueError:
            continue
        cset = parts[3]
        votes[clip.camera][cset if re.match(r"^\d+-\d+$", cset) else f"own-{clip.camera}"] += 1
    return {cam: c.most_common(1)[0][0] for cam, c in votes.items()}


def s3_video(clip: Clip) -> tuple[str, int] | None:
    for hour in dict.fromkeys([clip.end[:2], clip.start[:2]]):
        prefix = f"drops-123-r13/{clip.date}/{hour}/{clip.name}."
        url = f"{BUCKET}/?list-type=2&prefix={urllib.parse.quote(prefix)}"
        with urllib.request.urlopen(url, timeout=40) as r:
            xml = r.read().decode()
        for key, size in re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", xml):
            if key.endswith(".avi"):
                return key, int(size)
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("labels")
    ap.add_argument("--s3-sizes", action="store_true")
    args = ap.parse_args()
    root = Path(args.labels)

    cams = outdoor_colour_cameras((root / "metadata/meva-camera-daily-status.txt").read_text())
    sets = camera_sets((root / "metadata/meva-clip-camera-and-time-table.txt").read_text())

    per_clip: dict[str, dict[str, int]] = {}
    for path in sorted((root / KITWARE).glob("*/*/*.activities.yml")):
        clip = Clip.parse(path.name)
        if clip.camera not in cams:
            continue
        acts = load_activities(path, set(EVENT_TYPES))
        counts = collections.Counter(a.name for a in acts)
        per_clip[clip.name] = {k: counts.get(k, 0) for k in EVENT_TYPES}

    cam_total: collections.Counter = collections.Counter()
    cam_clips: dict[str, list[str]] = collections.defaultdict(list)
    for name, counts in per_clip.items():
        cam = Clip.parse(name).camera
        cam_total[cam] += sum(counts.values())
        cam_clips[cam].append(name)
    eligible = sorted(c for c in cam_clips if cam_total[c] >= MIN_CAMERA_EVENTS)

    group_total: collections.Counter = collections.Counter()
    for cam in eligible:
        group_total[sets.get(cam, f"own-{cam}")] += cam_total[cam]
    groups = sorted(group_total, key=lambda g: (-group_total[g], g))
    if len(groups) < 2:
        print("fewer than two eligible camera groups: stop and ask the owner")
        return 1
    side_of = {g: DEAL[i % 4] for i, g in enumerate(groups)}

    chosen: dict[str, list[dict]] = {"dev": [], "test": []}
    for side in ("dev", "test"):
        pool = [c for c in eligible if side_of[sets.get(c, f"own-{c}")] == side]
        pool.sort(key=lambda c: (-cam_total[c], c))
        for cam in pool[:CAMERAS_PER_SIDE]:
            rng = random.Random(f"{SEED}:{cam}")
            clips = sorted(cam_clips[cam])
            busy = [c for c in clips if sum(per_clip[c].values()) > 0]
            quiet = [c for c in clips if sum(per_clip[c].values()) == 0]
            pick_quiet = rng.sample(quiet, min(QUIET_PER_CAMERA, len(quiet)))
            n_busy = BUSY_PER_CAMERA + QUIET_PER_CAMERA - len(pick_quiet)
            pick = sorted(rng.sample(busy, min(n_busy, len(busy))) + pick_quiet)
            for c in pick:
                entry = {"clip": c, "camera": cam, "camera_set": sets.get(cam, f"own-{cam}"),
                         "events": per_clip[c], "quiet": c in pick_quiet}
                if args.s3_sizes:
                    found = s3_video(Clip.parse(c))
                    entry["video_key"], entry["video_bytes"] = found if found else (None, None)
                chosen[side].append(entry)

    out = {
        "rule": "docs/DATA_SELECTION.md",
        "seed": SEED,
        "outdoor_colour_clips": len(per_clip),
        "camera_event_totals": {c: cam_total[c] for c in sorted(cam_total)},
        "eligible_cameras": eligible,
        "camera_groups": [{"group": g, "events": group_total[g], "side": side_of[g],
                           "cameras": sorted(c for c in eligible if sets.get(c, f"own-{c}") == g)}
                          for g in groups],
        "dev": chosen["dev"],
        "test": chosen["test"],
    }
    dest = ROOT / "selection" / "clips.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(out, indent=2) + "\n")
    for side in ("dev", "test"):
        n_ev = sum(sum(e["events"].values()) for e in chosen[side])
        size = sum(e.get("video_bytes") or 0 for e in chosen[side])
        cams_side = sorted({e["camera"] for e in chosen[side]})
        print(f"{side}: {len(chosen[side])} clips, cameras {cams_side}, {n_ev} labelled events,"
              f" {size / 1e9:.2f} GB video")
    print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
