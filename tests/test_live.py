import numpy as np

from scenelog.gate import Gate
from scenelog.live import LiveGate

GATE = Gate("T", (600.0, 380.0), (600.0, 560.0), (300.0, 470.0))  # vertical line, In = moving left
RULES = [{"id": "any", "name": "Any", "type": "closed", "from": "00:00:00", "to": "23:59:59"}]
FPS = 5.0


def car_rows(x):
    return np.array([[2, 0.9, x, 420.0, x + 120.0, 500.0]])


def run(xs, idle_after=20):
    live = LiveGate(GATE, RULES, clock0_s=15 * 3600)
    got = []
    for n, x in enumerate(list(xs) + [None] * idle_after):
        t = n / FPS
        rows = car_rows(x) if x is not None else np.zeros((0, 6))
        got += [(t, a) for a in live.feed(t, rows)]
    return got


def test_car_crossing_gives_one_alert_soon_after():
    xs = np.linspace(900, 200, 40)  # 8 s driving left across the line: In
    got = run(xs)
    assert len(got) == 1
    t_alert, a = got[0]
    ev = a["event"]
    assert ev["dir"] == "in"
    assert abs(ev["s"] - (15 * 3600 + ev["time_s"])) < 0.01
    assert 0 < t_alert - ev["time_s"] <= 4.0  # waits for the colour pictures, then alerts


def test_parked_car_gives_no_alert():
    assert run([800.0] * 60) == []
