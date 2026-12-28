"""The newer detector for vehicles: its answers on the usual scale, and when it is used."""
import sys
from pathlib import Path

import numpy as np
import pytest

from scenelog import newer
from scenelog.newer import Newer, boxes, only_vehicles
from scenelog.tracking import VideoInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import phone_run  # noqa: E402

INFO = VideoInfo(1000, 500, 30.0, 1.0)


def answer(*found):
    """The model's answer for (its class, score, centre x, centre y, width, height)."""
    logits = np.full((len(found) + 1, 91), -20.0)
    for i, (k, p, *_) in enumerate(found):
        logits[i, k] = np.log(p / (1 - p))
    return np.array([f[2:] for f in found] + [(0, 0, 0, 0)], float), logits


def test_boxes_come_in_picture_points_and_on_the_usual_scale():
    (car,) = boxes(*answer((3, 0.5472, 0.5, 0.5, 0.2, 0.4)), (1000, 500))
    assert car[0] == 2 and car[1] == pytest.approx(0.5) and car[2:] == pytest.approx([400, 150, 600, 350])


def test_doubles_faint_ones_and_other_things_are_dropped():
    got = boxes(*answer((3, 0.9, 0.5, 0.5, 0.2, 0.4), (8, 0.8, 0.51, 0.5, 0.2, 0.4),  # one vehicle, called car and truck
                        (3, 0.05, 0.1, 0.1, 0.1, 0.1), (17, 0.9, 0.9, 0.9, 0.1, 0.1), (1, 0.6, 0.2, 0.8, 0.05, 0.2)), (1000, 500))
    assert [g[0] for g in got] == [2, 0]


def test_only_where_nothing_but_vehicles_is_looked_for():
    assert only_vehicles({"places": [{"look_for": ["vehicle"]}, {}]})
    assert not only_vehicles({"places": [{"look_for": ["vehicle"]}, {"look_for": ["vehicle", "person"]}]})
    assert not only_vehicles({"places": []})


class Session:
    def run(self, names, given):
        assert given["pixel_values"].shape == (1, 3, 512, 512) and given["pixel_values"].dtype == np.float32
        a, b = answer((3, 0.9, 0.5, 0.5, 0.2, 0.4))
        return a[None], b[None]


def eyes():
    n = Newer.__new__(Newer)
    n.session = Session()
    return n


def test_every_picture_is_looked_at_in_order(monkeypatch):
    monkeypatch.setattr(newer, "frames", lambda *a: (np.full((512, 512, 3), i, np.uint8) for i in range(30)))
    got = list(eyes().views("v", INFO, 5.0))
    assert [p[0, 0, 0] for p, _ in got] == list(range(30)) and all(len(r) == 1 for _, r in got)


def test_a_video_that_breaks_off_is_not_taken_for_a_finished_one(monkeypatch):
    def broken(*a):
        yield np.zeros((512, 512, 3), np.uint8)
        raise OSError("cannot read")

    monkeypatch.setattr(newer, "frames", broken)
    with pytest.raises(OSError):
        list(eyes().views("v", INFO, 5.0))


def test_parts_read_by_another_detector_are_read_again(tmp_path):
    part = tmp_path / "part-000.npz"
    part.write_text("x")
    phone_run.same_eyes(tmp_path, "yolox_s.onnx")  # from before there was a choice
    assert part.exists()
    phone_run.same_eyes(tmp_path, "rfdetr_small.onnx")
    assert not part.exists()
    part.write_text("y")
    phone_run.same_eyes(tmp_path, "rfdetr_small.onnx")
    assert part.exists()
