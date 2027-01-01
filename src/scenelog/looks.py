"""What a vehicle in a diary line looks like: its kind, its colour and its clearest moment.

A diary line holds one moment and one box. From there the same vehicle is
followed a few seconds back and forth through what the detector found, and its
clearest moments are looked at once more, enlarged (planning/VEHICLE_NAMES.md).
It works on lines written earlier too, as long as their video and its saved
boxes are kept.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import paint_rule
from .tracking import COCO_VEHICLE, Detections, _iou

LOOK_S = 6.0  # follow this long before and after the moment
LOST_S = 1.0  # not found for this long: gone, or another one
KINDS = {2: "car", 3: "motorbike", 5: "bus", 7: "truck"}
CROP, MARGIN = 640, 1.35  # an enlarged look is a square of this many dots, this much wider than the vehicle
KIND_LOOKS, COLOUR_LOOKS = 2, 5
SHOWS = 0.25  # share of the paint that must show for a colour (planning/HIDDEN_COLOUR.md)
TWICE = 0.9  # a box around this much of another one is the same vehicle, found twice
SURE = 0.5  # the diary leaves out a colour less sure than this (planning/COLOUR_TEST.md)


@dataclass
class Sighting:
    t: float
    box: np.ndarray
    votes: dict  # kind -> how sure the detector was


@dataclass
class Crop:
    picture: np.ndarray  # BGR, CROP x CROP
    real: np.ndarray  # True where the square lies inside the camera's picture and nothing stands in front
    box: tuple  # the vehicle in this square


# -- following ------------------------------------------------------------------------
def follow(dets: Detections, t: float, box, look_s: float = LOOK_S) -> list[Sighting]:
    """The sightings of the vehicle that is at ``box`` at time ``t``, in time order."""
    r = dets.rows
    r = r[np.isin(r[:, 1], list(COCO_VEHICLE)) & (np.abs(r[:, 0] - t) <= look_s)]
    out: list[Sighting] = []
    times = np.unique(r[:, 0])
    for way in (1, -1):
        at, seen = np.array(box, float), t
        move = np.zeros(4)  # per second, so a fast one is looked for where it should be by now
        for now in times[times >= t - 0.11] if way > 0 else times[times < t - 0.11][::-1]:
            if abs(now - seen) > LOST_S:
                break
            rows = r[r[:, 0] == now]
            same = _iou(at + move * (now - seen), rows[:, 3:7])
            if same.max() < 0.3:
                continue
            best = rows[np.argmax(same * (0.5 + rows[:, 2]))]
            votes: dict = {}
            for x in rows[_iou(best[3:7], rows[:, 3:7]) >= 0.6]:  # one vehicle is often found as two kinds
                votes[KINDS[int(x[1])]] = max(votes.get(KINDS[int(x[1])], 0.0), float(x[2]))
            if abs(now - seen) > 0.05 and out:
                move = 0.5 * move + 0.5 * (best[3:7] - at) / (now - seen)
            at, seen = best[3:7].copy(), now
            out.append(Sighting(float(now), at, votes))
    return sorted(out, key=lambda s: s.t)


def in_front(box, dets: Detections, t: float) -> np.ndarray:
    """The boxes of others found at ``t`` that are nearer to the camera than the vehicle at ``box``."""
    r = dets.rows[(np.abs(dets.rows[:, 0] - t) < 0.01) & (dets.rows[:, 2] >= 0.3)]
    return r[(r[:, 6] > box[3]) & (_iou(np.asarray(box, float), r[:, 3:7]) < 0.6), 3:7]


def clearness(path: list[Sighting], dets: Detections, size: tuple[int, int]) -> np.ndarray:
    """How well the vehicle can be seen at each sighting: large, whole, sure and with nothing in front."""
    w, h = size
    out = []
    for s in path:
        x1, y1, x2, y2 = s.box
        seen = max(0.0, min(w, x2) - max(0, x1)) * max(0.0, min(h, y2) - max(0, y1))
        cut = (x1 <= 3) + (y1 <= 3) + (x2 >= w - 3) + (y2 >= h - 3)
        hidden = 0.0
        for o in in_front(s.box, dets, s.t):
            hidden = max(hidden, share_inside(s.box, o))
        out.append(seen ** 0.5 * 0.5 ** cut * (1 - hidden) * (0.4 + max(s.votes.values())))
    return np.array(out)


def best_moments(path: list[Sighting], clear: np.ndarray, n: int, apart_s: float = 0.6) -> list[Sighting]:
    """The ``n`` clearest sightings, not all at the same moment; the clearest first."""
    out: list[Sighting] = []
    for i in np.argsort(-clear, kind="stable"):
        if all(abs(path[i].t - o.t) >= apart_s for o in out):
            out.append(path[i])
        if len(out) == n:
            break
    return out


def enlarge(frame: np.ndarray, box, others=()) -> Crop:
    """The vehicle at ``box`` in a square of its own; what ``others`` cover is not part of it."""
    import cv2

    x1, y1, x2, y2 = (float(v) for v in box)
    side = max(x2 - x1, y2 - y1, 8.0) * MARGIN
    k, cx, cy = CROP / side, (x1 + x2) / 2, (y1 + y2) / 2
    m = np.array([[k, 0, CROP / 2 - cx * k], [0, k, CROP / 2 - cy * k]])
    how = cv2.INTER_AREA if side > CROP else cv2.INTER_LINEAR
    picture = cv2.warpAffine(frame, m, (CROP, CROP), flags=how, borderValue=(114, 114, 114))
    real = cv2.warpAffine(np.ones(frame.shape[:2], np.uint8), m, (CROP, CROP), flags=cv2.INTER_NEAREST) > 0
    at = [(v - c) * k + CROP / 2 for v, c in zip((x1, y1, x2, y2), (cx, cy, cx, cy), strict=True)]
    for o in others:
        xa, ya, xb, yb = (int(np.clip((v - c) * k + CROP / 2, 0, CROP)) for v, c in zip(o, (cx, cy, cx, cy), strict=True))
        real[ya:yb, xa:xb] = False
    return Crop(picture, real, tuple(at))


# -- colour ---------------------------------------------------------------------------
def _ground(c: Crop) -> np.ndarray | None:
    """What grey looks like in this light: the ground beside the lower part of the vehicle, without grass."""
    x1, y1, x2, y2 = (int(v) for v in c.box)
    m = c.real.copy()
    m[max(0, y1 - 8):y2 + 8, max(0, x1 - 8):x2 + 8] = False
    m[:max(0, y1 + int(0.4 * (y2 - y1)))] = False
    p = c.picture[m].astype(float)
    if len(p) < 200:
        return None
    grey = p[(p[:, 1] - (p[:, 0] + p[:, 2]) / 2 < 8) & (p.max(1) > 50)]
    return np.median(grey if len(grey) > 200 else p, axis=0)


def _body(c: Crop) -> np.ndarray:
    """The paint that shows: a band below the windows and above the wheels; nothing when most of it is hidden."""
    x1, y1, x2, y2 = c.box
    w, h = x2 - x1, y2 - y1
    ya, yb = int(max(0, y1 + 0.38 * h)), int(min(CROP, y1 + 0.72 * h))
    xa, xb = int(max(0, x1 + 0.14 * w)), int(min(CROP, x2 - 0.14 * w))
    shows = c.real[ya:yb, xa:xb]
    return c.picture[ya:yb, xa:xb][shows if shows.size and shows.mean() >= SHOWS else np.zeros_like(shows)].astype(float)


def paint_numbers(crops: list[Crop]) -> np.ndarray | None:
    """16 numbers about the paint: how bright it is, the darkest and the brightest part of the vehicle, the
    ground, and how far the paint leans to red against green and against blue."""
    out = []
    for c in crops:
        body = _body(c)
        if len(body) < 50:
            continue
        ground = _ground(c)
        g = np.full(3, 125.0) if ground is None else np.maximum(ground, 20.0)
        x1, y1, x2, y2 = c.box
        w, h = x2 - x1, y2 - y1
        ya, yb, xa, xb = (int(np.clip(v, 0, CROP)) for v in (y1 + 0.05 * h, y1 + 0.95 * h, x1 + 0.1 * w, x1 + 0.9 * w))
        whole = c.picture[ya:yb, xa:xb][c.real[ya:yb, xa:xb]].astype(float).mean(1)
        px = body / (g / g.mean())  # the light evened out
        total = px.sum(1) + 15
        out.append(np.r_[np.percentile(px.mean(1), [15, 30, 50, 70, 85]) / 255, np.percentile(whole, [3, 97]) / 255,
                         g.mean() / 255, np.percentile((px[:, 2] - px[:, 1]) / total, [25, 50, 75, 90]),
                         np.percentile((px[:, 2] - px[:, 0]) / total, [10, 25, 50, 75])])
    return np.median(out, axis=0) if out else None


def paint(crops: list[Crop]) -> tuple[str | None, dict]:
    """The colour of the vehicle, by a small rule learned from practice vehicles (scripts/learn_colours.py)."""
    x = paint_numbers(crops)
    if x is None:
        return None, {}
    far = paint_rule.FAR  # one strange number must not decide alone
    z = np.r_[np.clip((x - paint_rule.MIDDLE) / paint_rule.SPREAD, -far, far), 1.0] @ paint_rule.WEIGHTS
    p = np.exp(z - z.max())
    p /= p.sum()
    return paint_rule.NAMES[int(p.argmax())], {"sure": round(float(p.max()), 2)}


def colour_of(look: dict | None) -> str | None:
    """The colour the diary may say: the one found, when it is sure enough."""
    look = look or {}
    return look.get("colour") if (look.get("numbers") or {}).get("sure", 0) >= SURE else None


def share_inside(box, o) -> float:
    """How much of ``box`` lies inside ``o``."""
    ix, iy = min(box[2], o[2]) - max(box[0], o[0]), min(box[3], o[3]) - max(box[1], o[1])
    return float(max(0.0, ix) * max(0.0, iy) / max(1.0, (box[2] - box[0]) * (box[3] - box[1])))


def paint_seen(crops: list[Crop], showing: list[Crop]) -> tuple[str | None, dict]:
    """The colour of a vehicle with something in front of it. ``showing``: the same looks without what is covered.

    No colour when too little of the paint shows, or when the part that shows is surely another colour.
    When both say the same, the surer one counts."""
    said, numbers = paint(crops)
    other, n = paint(showing)
    if other is None or other != said and n["sure"] >= SURE:
        return None, {}
    return said, n if other == said and n["sure"] > numbers["sure"] else numbers


# -- kind -----------------------------------------------------------------------------
class CloserLook:
    """RF-DETR small, asked only about one enlarged vehicle at a time."""

    SIDE, CLASSES = 512, {3: "car", 4: "motorbike", 6: "bus", 8: "truck"}
    MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)

    def __init__(self, model: Path, threads: int = 4):
        import onnxruntime as ort

        o = ort.SessionOptions()
        o.log_severity_level = 3
        o.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(model), o, providers=["CPUExecutionProvider"])

    def votes(self, c: Crop) -> dict:
        import cv2

        small = cv2.resize(c.picture, (self.SIDE, self.SIDE), interpolation=cv2.INTER_AREA)
        x = (cv2.cvtColor(small, cv2.COLOR_BGR2RGB).astype(np.float32) / 255 - self.MEAN) / self.STD
        boxes, logits = self.session.run(["pred_boxes", "logits"], {"pixel_values": x.transpose(2, 0, 1)[None]})
        b = boxes[0].astype(float) * CROP
        xy = np.column_stack([b[:, 0] - b[:, 2] / 2, b[:, 1] - b[:, 3] / 2, b[:, 0] + b[:, 2] / 2, b[:, 1] + b[:, 3] / 2])
        here = _iou(np.array(c.box), xy) > 0.55
        p = 1 / (1 + np.exp(-logits[0][here].astype(float)))
        return {name: float(p[:, k].max()) for k, name in self.CLASSES.items()} if len(p) else {}


def kind_of(votes: list[dict]) -> tuple[str | None, float]:
    """The kind with the surest sighting, and how sure it was."""
    best: dict = {}
    for v in votes:
        for k, p in v.items():
            best[k] = max(best.get(k, 0.0), p)
    if not best:
        return None, 0.0
    k = max(best, key=best.get)
    return k, best[k]


# -- all of it ------------------------------------------------------------------------
def look(cap, dets: Detections, t: float, box, closer: CloserLook | None = None) -> dict:
    """{kind, sure, colour, numbers, near: {clip_s, box}} of the vehicle at ``box`` at ``t`` in an open video."""
    import cv2

    from .media import pictures_from

    size = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    path = follow(dets, t, box)
    if not path:
        return {}
    crops, showing, hidden, near = [], [], False, None
    for s in best_moments(path, clearness(path, dets, size), COLOUR_LOOKS):
        got = next(pictures_from(cap, s.t), None)
        if got:
            frame = got[1]
            others = [o for o in in_front(s.box, dets, s.t) if 0 < share_inside(s.box, o) < TWICE]
            crops.append(enlarge(frame, s.box))
            showing.append(enlarge(frame, s.box, others) if others else crops[-1])
            hidden = hidden or bool(others)
            near = near or {"clip_s": round(s.t, 2), "box": [round(float(v), 1) for v in s.box]}
    if not crops:
        return {}
    kind, sure = kind_of([closer.votes(c) for c in crops[:KIND_LOOKS]] if closer else [])
    if kind is None:  # without the closer look, what was found while reading has to do
        kind, sure = kind_of([s.votes for s in path])
    said, numbers = paint_seen(crops, showing) if hidden else paint(crops)
    return {"kind": kind, "sure": round(sure, 2), "near": near, "colour": said, "numbers": numbers}
