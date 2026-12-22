"""How long each vehicle stayed: match each gate-log In with the same vehicle's Out.

Each crossing gets an appearance description from a few crops of the
vehicle around the crossing: colour histograms, a coarse outline picture
(edge strength on a small grid, compared both ways round because a vehicle
leaving faces the other way), and the box height where it crosses (the line
is fixed, so height is comparable between crossings).
Each Out is matched to an earlier In of similar appearance. A match is kept
only when it is clearly better than the next best choice on both sides
(a ratio test), because a wrong stay is worse than no stay. Unmatched Ins
are "still inside", unmatched Outs "already inside".
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

H_BINS, S_BINS, V_BINS = 12, 4, 8
SHAPE_HW = (12, 24)  # outline grid, rows x columns (vehicles are wider than tall)


@dataclass(frozen=True)
class StayConfig:
    min_stay_s: float = 5.0  # an Out sooner than this after an In is not the same visit
    max_cost: float = 0.5  # appearance distance above this is never a match
    ratio: float = 0.85  # best cost must be below this share of the next best
    size_weight: float = 0.5  # weight of the box-height difference in the cost
    shape_weight: float = 0.5  # weight of the outline difference in the cost
    crops: int = 5  # pictures per crossing
    window_s: float = 2.0  # pictures taken within this time of the crossing
    shrink: float = 0.12  # crop this share off each side of the box (less road)


@dataclass
class Look:
    """Appearance of one crossing."""
    hist: np.ndarray  # normalised colour histogram
    height: float  # box height in pixels at the crossing
    shape: np.ndarray | None = None  # unit-length outline picture (SHAPE_HW)


@dataclass
class Stay:
    in_idx: int | None
    out_idx: int | None
    in_time: float | None
    out_time: float | None
    cost: float | None = None

    @property
    def stayed_s(self) -> float | None:
        if self.in_time is None or self.out_time is None:
            return None
        return self.out_time - self.in_time


def crop_shape(bgr: np.ndarray, box) -> np.ndarray | None:
    """Edge strength of the whole box on a small grid, mean removed, unit length."""
    import cv2

    h, w = bgr.shape[:2]
    x1, y1, x2, y2 = (int(v) for v in box)
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
    if x2 - x1 < 8 or y2 - y1 < 8:
        return None
    g = cv2.cvtColor(bgr[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY).astype(np.float32)
    rows, cols = SHAPE_HW
    g = cv2.resize(g, (cols * 2, rows * 2), interpolation=cv2.INTER_AREA)
    m = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    m = cv2.resize(m, (cols, rows), interpolation=cv2.INTER_AREA).astype(np.float64)
    m -= m.mean()
    n = np.linalg.norm(m)
    return m / n if n > 0 else None


def crop_hist(bgr: np.ndarray, box, shrink: float) -> np.ndarray | None:
    """HSV histogram of the middle of a box: hue x saturation for colourful
    pixels plus a brightness histogram (grey, white and black vehicles)."""
    import cv2

    h, w = bgr.shape[:2]
    x1, y1, x2, y2 = box
    dx, dy = (x2 - x1) * shrink, (y2 - y1) * shrink
    x1, x2 = int(max(0, x1 + dx)), int(min(w, x2 - dx))
    y1, y2 = int(max(0, y1 + dy)), int(min(h, y2 - dy))
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    hsv = cv2.cvtColor(bgr[y1:y2, x1:x2], cv2.COLOR_BGR2HSV)
    hs = cv2.calcHist([hsv], [0, 1], None, [H_BINS, S_BINS], [0, 180, 0, 256]).ravel()
    v = cv2.calcHist([hsv], [2], None, [V_BINS], [0, 256]).ravel()
    out = np.concatenate([hs, v]).astype(np.float64)
    s = out.sum()
    return out / s if s > 0 else None


def mean_look(hists: list[np.ndarray], height: float,
              shapes: list[np.ndarray | None] | None = None) -> Look | None:
    hists = [h for h in hists if h is not None]
    if not hists:
        return None
    m = np.mean(hists, axis=0)
    shape = None
    shapes = [s for s in (shapes or []) if s is not None]
    if shapes:
        sm = np.mean(shapes, axis=0)
        n = np.linalg.norm(sm)
        shape = sm / n if n > 0 else None
    return Look(m / m.sum(), float(height), shape)


def distance(a: Look, b: Look, cfg: StayConfig) -> float:
    """Hellinger distance of the histograms (0 same, 1 nothing in common) plus
    a size term and an outline term (1 - best correlation, either way round)."""
    bc = float(np.sum(np.sqrt(a.hist * b.hist)))
    hel = float(np.sqrt(max(0.0, 1.0 - bc)))
    size = abs(np.log(max(a.height, 1.0) / max(b.height, 1.0)))
    shape = 0.0
    if a.shape is not None and b.shape is not None:
        corr = max(float(np.sum(a.shape * b.shape)), float(np.sum(a.shape * b.shape[:, ::-1])))
        shape = 1.0 - corr
    return hel + cfg.size_weight * size + cfg.shape_weight * shape


def pair_stays(times: list[float], directions: list[str], looks: list[Look | None],
               cfg: StayConfig | None = None) -> list[Stay]:
    """Match Ins with later Outs. Returns one Stay per vehicle visit, in time order:
    matched pairs, unmatched Ins (out_time None) and unmatched Outs (in_time None)."""
    cfg = cfg or StayConfig()
    ins = [i for i, d in enumerate(directions) if d == "in" and looks[i] is not None]
    outs = [j for j, d in enumerate(directions) if d == "out" and looks[j] is not None]
    cost = {}
    for i in ins:
        for j in outs:
            if times[j] - times[i] >= cfg.min_stay_s:
                cost[i, j] = distance(looks[i], looks[j], cfg)

    def clear_best(c: float, others: list[float]) -> bool:
        return not others or c < cfg.ratio * min(others)

    # greedy, cheapest first; each crossing used once; ratio test on both sides
    matched: dict[int, tuple[int, float]] = {}
    used_i, used_j = set(), set()
    for (i, j), c in sorted(cost.items(), key=lambda kv: kv[1]):
        if c > cfg.max_cost or i in used_i or j in used_j:
            continue
        rival_outs = [v for (a, b), v in cost.items() if a == i and b != j and b not in used_j]
        rival_ins = [v for (a, b), v in cost.items() if b == j and a != i and a not in used_i]
        if clear_best(c, rival_outs) and clear_best(c, rival_ins):
            matched[j] = (i, c)
            used_i.add(i)
            used_j.add(j)
    stays = [Stay(i, j, times[i], times[j], c) for j, (i, c) in matched.items()]
    stays += [Stay(i, None, times[i], None) for i, d in enumerate(directions) if d == "in" and i not in used_i]
    stays += [Stay(None, j, None, times[j]) for j, d in enumerate(directions) if d == "out" and j not in used_j]
    stays.sort(key=lambda s: s.in_time if s.in_time is not None else s.out_time)
    return stays


@dataclass
class CropPlan:
    """Which frames to read for one crossing: (time, box) pairs."""
    samples: list[tuple[float, tuple[float, float, float, float]]] = field(default_factory=list)
    height: float = 0.0


def plan_crops(track_times: np.ndarray, track_boxes: np.ndarray, t_cross: float,
               cross_box, cfg: StayConfig) -> CropPlan:
    """Pick the largest boxes of the vehicle within ``window_s`` of the crossing."""
    near = np.where(np.abs(track_times - t_cross) <= cfg.window_s)[0]
    if len(near) == 0:
        near = np.array([int(np.argmin(np.abs(track_times - t_cross)))])
    b = track_boxes[near]
    area = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    pick = near[np.argsort(-area)[:cfg.crops]]
    pick = np.sort(pick)
    return CropPlan([(float(track_times[k]), tuple(float(v) for v in track_boxes[k])) for k in pick],
                    float(cross_box[3] - cross_box[1]))
