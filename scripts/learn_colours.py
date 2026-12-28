"""Learn the small rule that names a vehicle's colour, from practice vehicles named by eye.

The practice vehicles are kept as numbers only (selection/colour_practice.json): no pictures.

Usage::

    python -I scripts/learn_colours.py           # each camera judged by a rule that never saw it
    python -I scripts/learn_colours.py --write   # learn from all of them, into src/scenelog/paint_rule.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
NAMES = ("white or silver", "dark", "grey", "red", "blue", "beige")
HOLD, STEPS = 0.01, 500  # how strongly the rule is kept simple
FAR = 2.0  # a number stranger than this many spreads counts as this strange, not more


def steady(x: np.ndarray, middle: np.ndarray, spread: np.ndarray) -> np.ndarray:
    return np.c_[np.clip((x - middle) / spread, -FAR, FAR), np.ones(len(x))]


def learn(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(middle, spread, weights) of a logistic rule."""
    middle, spread = x.mean(0), x.std(0) + 1e-6
    a = steady(x, middle, spread)
    w, hold = np.zeros((a.shape[1], y.shape[1])), np.r_[np.full(x.shape[1], HOLD), 0][:, None]
    for _ in range(STEPS):
        z = a @ w
        p = np.exp(z - z.max(1, keepdims=True))
        w -= 0.5 * (a.T @ (p / p.sum(1, keepdims=True) - y) / len(x) + hold * w)
    return middle, spread, w


def main(write: bool) -> int:
    rows = json.loads((ROOT / "selection/colour_practice.json").read_text())["vehicles"]
    x = np.array([r["numbers"] for r in rows])
    y = np.array([[n in r["colour"] for n in NAMES] for r in rows], float)
    y /= y.sum(1, keepdims=True)
    cams = np.array([r["camera"] for r in rows])
    right = 0
    for cam in np.unique(cams):
        middle, spread, w = learn(x[cams != cam], y[cams != cam])
        said = (steady(x, middle, spread) @ w).argmax(1)
        ok = [y[i, said[i]] > 0 for i in np.flatnonzero(cams == cam)]
        right += sum(ok)
        print(f"{cam}: {sum(ok)} of {len(ok)}")
    print(f"all: {right} of {len(rows)}, {right / len(rows):.0%}")
    if write:
        middle, spread, w = learn(x, y)

        def lines(v):
            return "[" + ", ".join(f"{n:.4f}" for n in v) + "]"

        text = ('"""Written by scripts/learn_colours.py; do not edit by hand."""\n'
                f"import numpy as np\n\nNAMES = {NAMES!r}\n".replace("'", '"')
                + f"FAR = {FAR}\nMIDDLE = np.array({lines(middle)})\nSPREAD = np.array({lines(spread)})\n"
                + "WEIGHTS = np.array([\n" + "".join(f"    {lines(r)},\n" for r in w) + "])\n")
        (ROOT / "src/scenelog/paint_rule.py").write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--write" in sys.argv[1:]))
