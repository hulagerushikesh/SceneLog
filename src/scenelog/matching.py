"""Match candidate events to MEVA's labelled events.

A candidate matches a labelled event when all of these hold:

* same event type;
* the candidate's time falls inside the labelled time span, widened by
  ``slack_s`` seconds on each side;
* when the labelled vehicle's boxes are known, the candidate's vehicle box
  overlaps the labelled vehicle's box (intersection over union at least
  ``min_iou``) at the labelled frame nearest the candidate's time.

Each labelled event can be matched once; candidates are taken in time order
and each takes the closest free labelled event. These settings are used for
the week-1 model choice; the week-2 protocol freezes its own copy.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .events import Candidate


@dataclass
class LabelledEvent:
    kind: str
    start_s: float
    end_s: float
    vehicle_boxes: dict[float, tuple] | None = None  # time (s) -> box; None if unknown
    label_id: int = -1


def from_meva(
    activities_path, types_path, geom_path, video_fps: float, kinds: set[str],
) -> list[LabelledEvent]:
    """Labelled events of the given kinds; vehicle boxes from geometry if given."""
    from .meva import is_vehicle, load_activities, load_geometry, load_types

    acts = load_activities(activities_path, kinds)
    types = load_types(types_path)
    vehicle_of = {}
    for a in acts:
        vids = [i for i in a.actor_ids if is_vehicle(types.get(i, ""))]
        vehicle_of[a.activity_id] = vids[0] if vids else None
    geom = None
    if geom_path is not None:
        wanted = {v for v in vehicle_of.values() if v is not None}
        geom = load_geometry(geom_path, ids=wanted)
    out = []
    for a in acts:
        boxes = None
        vid = vehicle_of[a.activity_id]
        if geom is not None and vid is not None:
            boxes = {f / video_fps: b for f, b in geom.get(vid, {}).items()
                     if a.start_frame - 2 * video_fps <= f <= a.end_frame + 2 * video_fps}
        out.append(LabelledEvent(a.name, a.start_frame / video_fps, a.end_frame / video_fps,
                                 boxes, a.activity_id))
    return out


def iou(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _box_near(boxes: dict[float, tuple], t: float, max_gap_s: float = 1.0) -> tuple | None:
    if not boxes:
        return None
    times = np.fromiter(boxes.keys(), float)
    i = int(np.argmin(np.abs(times - t)))
    return boxes[float(times[i])] if abs(times[i] - t) <= max_gap_s else None


def match(
    cands: list[Candidate], labels: list[LabelledEvent], slack_s: float = 2.0, min_iou: float = 0.1,
) -> dict[int, int]:
    """Return {candidate index: label index} for matched pairs."""
    used: set[int] = set()
    pairs: dict[int, int] = {}
    order = sorted(range(len(cands)), key=lambda i: cands[i].time_s)
    for ci in order:
        c = cands[ci]
        best, best_gap = None, np.inf
        for li, lab in enumerate(labels):
            if li in used or lab.kind != c.kind:
                continue
            if not (lab.start_s - slack_s <= c.time_s <= lab.end_s + slack_s):
                continue
            if lab.vehicle_boxes is not None:
                box = _box_near(lab.vehicle_boxes, c.time_s)
                if box is None or iou(box, c.vehicle_box) < min_iou:
                    continue
            mid = (lab.start_s + lab.end_s) / 2
            gap = abs(c.time_s - mid)
            if gap < best_gap:
                best, best_gap = li, gap
        if best is not None:
            used.add(best)
            pairs[ci] = best
    return pairs
