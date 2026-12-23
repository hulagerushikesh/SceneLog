import numpy as np

from scenelog.events import Track
from scenelog.tracking import TrackingResult, VideoInfo, detect_size, merge_people


def test_tracks_survive_save_and_load(tmp_path):
    boxes = np.array([[1, 2, 3, 4], [2, 3, 4, 5]], dtype=float)
    r = TrackingResult(
        [Track(3, "vehicle", np.array([0.0, 0.2]), boxes), Track(7, "person", np.array([1.0]), boxes[:1])],
        VideoInfo(1920, 1080, 30.0, 300.0), frames=1500, seconds=12.5,
    )
    path = tmp_path / "tracks.npz"
    r.save(path)
    q = TrackingResult.load(path)
    assert [(t.track_id, t.kind) for t in q.tracks] == [(3, "vehicle"), (7, "person")]
    assert np.array_equal(q.tracks[0].boxes, boxes)
    assert (q.info.width, q.info.height, q.frames) == (1920, 1080, 1500)


def test_detect_size_keeps_shape_and_even_sides():
    assert detect_size(VideoInfo(1920, 1080, 30.0, 0.0), 640) == (640, 360)
    assert detect_size(VideoInfo(1920, 1080, 30.0, 0.0), 416) == (416, 234)


def test_person_seen_by_whole_frame_and_enlarged_section_is_kept_once():
    rows = np.array([
        [1.0, 0, 0.4, 100, 100, 120, 150],  # whole frame, weak
        [1.0, 0, 0.8, 101, 99, 121, 151],  # enlarged section, same person
        [1.0, 0, 0.5, 400, 100, 420, 150],  # someone else
        [1.0, 2, 0.9, 100, 100, 300, 200],  # a car overlapping the first person stays
    ])
    out = merge_people(rows)
    people = out[out[:, 1] == 0]
    assert len(people) == 2 and 0.8 in people[:, 2]
    assert (out[:, 1] == 2).sum() == 1
