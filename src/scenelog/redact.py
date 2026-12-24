"""Find every person in a full-size frame so their head can be blurred.

Used for anything that may leave the laptop (timeline thumbnails, the demo
video). Two sources are joined, so one missing a person is covered by the
other:

1. the saved person tracks at that moment, and
2. a fresh person search on the full frame cut into four overlapping tiles,
   at a low confidence cut-off, so small, far-away people are found more
   often than in the 5-frames-per-second tracking pass.

Blurring too much is preferred to too little.
"""
from __future__ import annotations

import numpy as np

from .events import Track
from .tracking import COCO_PERSON

TRACK_SLACK_S = 0.5  # use a track's box if it was seen this close in time
GROW = 0.10  # widen boxes from tracks a little, since people move between samples
OVERLAP = 0.15  # tiles overlap by this share of their size


def boxes_from_tracks(tracks: list[Track], t: float) -> list[tuple[float, float, float, float]]:
    out = []
    for tr in tracks:
        if tr.kind != "person" or t < tr.start - TRACK_SLACK_S or t > tr.end + TRACK_SLACK_S:
            continue
        i = int(np.argmin(np.abs(tr.times - t)))
        if abs(tr.times[i] - t) > TRACK_SLACK_S:
            continue
        x1, y1, x2, y2 = (float(v) for v in tr.boxes[i])
        gw, gh = GROW * (x2 - x1), GROW * (y2 - y1)
        out.append((x1 - gw, y1 - gh, x2 + gw, y2 + gh))
    return out


def boxes_from_sightings(dets, t: float, slack_s: float = TRACK_SLACK_S) -> list[tuple[float, float, float, float]]:
    """Every saved sighting of a person near ``t``, also the unsure ones no track was made of."""
    r = dets.rows
    r = r[(np.abs(r[:, 0] - t) <= slack_s) & np.isin(r[:, 1], list(COCO_PERSON))]
    gw, gh = GROW * (r[:, 5] - r[:, 3]), GROW * (r[:, 6] - r[:, 4])
    return [tuple(map(float, b)) for b in np.stack([r[:, 3] - gw, r[:, 4] - gh, r[:, 5] + gw, r[:, 6] + gh], axis=1)]


def tiles(width: int, height: int, overlap: float = OVERLAP):
    """Four overlapping quarter tiles, as (x0, y0, x1, y1)."""
    tw, th = int(width / 2 * (1 + overlap)), int(height / 2 * (1 + overlap))
    return [(x0, y0, x0 + tw, y0 + th)
            for x0 in (0, width - tw) for y0 in (0, height - th)]


def boxes_from_detector(detector, frame: np.ndarray) -> list[tuple[float, float, float, float]]:
    h, w = frame.shape[:2]
    out = []
    for x0, y0, x1, y1 in tiles(w, h):
        for d in detector.detect(np.ascontiguousarray(frame[y0:y1, x0:x1])):
            if d.class_id in COCO_PERSON:
                bx1, by1, bx2, by2 = (float(v) for v in d.xyxy)
                out.append((bx1 + x0, by1 + y0, bx2 + x0, by2 + y0))
    return out


def person_boxes(frame: np.ndarray, t: float, tracks: list[Track], detector=None):
    boxes = boxes_from_tracks(tracks, t)
    if detector is not None:
        boxes += boxes_from_detector(detector, frame)
    return boxes
