"""The test in other places: VIRAT's marks read as MEVA's, and nothing read before the 8 January test."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import other_places as places  # noqa: E402

ACTS = """- { meta: "x events" }
- { act: { act2: { vehicle_stopping: 1.0 } , id2: 1, timespan: [{tsr0: [30, 90]}], src: truth, actors: [{ id1: 7, timespan: [{tsr0: [30, 90]}]} ,  ]} }
- { act: { act2: { Opening: 1.0 } , id2: 2, timespan: [{tsr0: [95, 99]}], src: truth, actors: [{ id1: 7, timespan: [{tsr0: [95, 99]}]} ,  ]} }
- { act: { act2: { vehicle_starting: 1.0 } , id2: 3, timespan: [{tsr0: [600, 660]}], src: truth, actors: [{ id1: 7, timespan: [{tsr0: [600, 660]}]} ,  ]} }
"""


def test_virats_names_become_a_stop_and_a_departure(tmp_path, monkeypatch):
    monkeypatch.setattr(places, "LABELS", tmp_path)
    monkeypatch.setattr(places, "OUT", tmp_path)
    (tmp_path / "VIRAT_S_000200.activities.yml").write_text(ACTS)
    (tmp_path / "VIRAT_S_000200.types.yml").write_text("- { types: { id1: 7, cset3: { Vehicle: 1.0 } } }\n")
    (tmp_path / "VIRAT_S_000200.geom.yml").write_text("".join(
        f"- {{ geom: {{ id1: 7, id0: {i}, ts0: {f}, g0: 100 100 200 160, src: truth }} }}\n" for i, f in enumerate(range(0, 700, 10))))
    a, b = places.labels_of("VIRAT_S_000200")
    assert [(a.event, a.pause), (b.event, b.pause)] == [("stopped", False), ("left", False)]
    assert a.at == pytest.approx(3.0) and b.at == pytest.approx(20.0)
    assert a.box == (100, 100, 200, 160)


def track(at):
    return {f: (x := at(f / 30), 100, x + 100, 160) for f in range(0, 900)}


def test_a_car_that_only_slows_down_is_not_a_stop():
    assert places.stands(track(lambda t: min(t, 10) * 60), 10.0, "stopped")
    assert not places.stands(track(lambda t: t * 60 if t < 10 else 600 + (t - 10) * 15), 10.0, "stopped")
    assert places.stands(track(lambda t: max(0, t - 10) * 60), 10.0, "left")
    assert not places.stands(track(lambda t: max(0, t - 2) * 60), 2.0, "left")  # stood for 2 seconds only


def test_the_range_comes_from_whole_recordings():
    row = lambda clip, found: {"clip": clip, "due": 10, "found": found, "logged": 10, "real": 9}  # noqa: E731
    got = places.spread([row("VIRAT_S_000200_00", 10), row("VIRAT_S_000200_01", 10), row("VIRAT_S_040000_00", 5)])
    assert got["recordings"] == 2 and got["found"] == [0.5, 1.0] and got["right"] == [0.9, 0.9]


def test_nothing_is_read_or_scored_before_the_test_of_8_january(tmp_path, monkeypatch):
    monkeypatch.setattr(places.vehicle_test, "OUT", tmp_path)
    for step in (places.detect, places.score):
        with pytest.raises(SystemExit, match="comes first"):
            step()


def test_the_list_is_the_whole_validate_part():
    clips = json.loads(places.LIST.read_text())["clips"]
    assert len({c["clip"] for c in clips}) == 34 and sum(c["video_bytes"] for c in clips) == 6264443182
    assert len({places.recording(c["clip"]) for c in clips}) == 12 and all(places.scene_of(c["clip"]).exists() for c in clips)
