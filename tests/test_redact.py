import numpy as np

from scenelog.events import Track
from scenelog.redact import boxes_from_tracks, tiles


def test_tiles_cover_the_frame_and_overlap():
    ts = tiles(1920, 1080)
    assert len(ts) == 4
    assert min(t[0] for t in ts) == 0 and max(t[2] for t in ts) == 1920
    assert min(t[1] for t in ts) == 0 and max(t[3] for t in ts) == 1080
    left, right = sorted({t[0] for t in ts})
    assert left + (ts[0][2] - ts[0][0]) > right  # overlap in the middle


def test_only_nearby_person_samples_are_used():
    person = Track(1, "person", np.array([1.0, 1.2]), np.array([[100, 100, 120, 160], [102, 100, 122, 160]], float))
    car = Track(2, "vehicle", np.array([1.0]), np.array([[0, 0, 50, 50]], float))
    near = boxes_from_tracks([person, car], 1.05)
    assert len(near) == 1 and near[0][0] < 100  # widened a little
    assert boxes_from_tracks([person, car], 3.0) == []
