"""A rough colour name for a vehicle, from a few pictures of it.

Only the middle of the box is used (less road, sky and tyres). This camera,
like many outdoor cameras, gives shadows a strong blue cast, so hue alone
calls almost every car blue and turns maroon into purple. The rules below
use what held up on the tuning half-hour (planning/GATE_SEARCH.md):

* light vehicles have many bright pixels; warm light ones are beige;
* red and maroon are the only paints where red is not below green;
* dark blue has blue well above red, more than black does.

White and silver could not be told apart reliably, so light vehicles are
called "white or silver".
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

LIGHT, BEIGE, RED, BLUE, BLACK = "white or silver", "beige", "red", "blue", "black"
COLOURS = (LIGHT, BEIGE, RED, BLUE, BLACK)


@dataclass(frozen=True)
class ColourConfig:
    shrink_x: float = 0.15  # crop this share off the left and right
    top: float = 0.15  # keep the box from this share of its height ...
    bottom: float = 0.70  # ... down to this share (above the wheels)
    bright_v: int = 170  # a pixel brighter than this (max of B, G, R) is "bright"
    light_share: float = 0.10  # share of bright pixels that makes a vehicle light
    beige_rb: float = -15.0  # light and red minus blue above this -> beige
    red_rg: float = -3.0  # red minus green at or above this -> red
    blue_rb: float = -40.0  # red minus blue at or below this -> blue
    min_v: int = 50  # pixels darker than this are left out of the colour differences


def body_pixels(bgr: np.ndarray, box, cfg: ColourConfig) -> np.ndarray | None:
    """BGR pixels of the middle of the box, shape (N, 3), as floats."""
    h, w = bgr.shape[:2]
    x1, y1, x2, y2 = box
    bw, bh = x2 - x1, y2 - y1
    xa, xb = int(max(0, x1 + bw * cfg.shrink_x)), int(min(w, x2 - bw * cfg.shrink_x))
    ya, yb = int(max(0, y1 + bh * cfg.top)), int(min(h, y1 + bh * cfg.bottom))
    if xb - xa < 4 or yb - ya < 4:
        return None
    return bgr[ya:yb, xa:xb].reshape(-1, 3).astype(np.float64)


def name_colour(px: np.ndarray, cfg: ColourConfig | None = None) -> tuple[str, dict]:
    cfg = cfg or ColourConfig()
    v = px.max(axis=1)
    b, g, r = px[:, 0], px[:, 1], px[:, 2]
    lit = v > cfg.min_v
    if not lit.any():
        lit = np.ones_like(v, bool)
    rb, rg = float(np.median((r - b)[lit])), float(np.median((r - g)[lit]))
    bright = float((v > cfg.bright_v).mean())
    info = {"bright": round(bright, 3), "r_minus_b": round(rb, 1), "r_minus_g": round(rg, 1)}
    if bright >= cfg.light_share:
        return (BEIGE if rb > cfg.beige_rb else LIGHT), info
    if rg >= cfg.red_rg:
        return RED, info
    if rb <= cfg.blue_rb:
        return BLUE, info
    return BLACK, info


def vehicle_colour(samples, cfg: ColourConfig | None = None) -> tuple[str, dict]:
    """``samples``: list of (bgr frame, box). Pixels of all pictures are pooled."""
    cfg = cfg or ColourConfig()
    parts = [p for f, b in samples if (p := body_pixels(f, b, cfg)) is not None]
    if not parts:
        return "unknown", {}
    return name_colour(np.concatenate(parts), cfg)
