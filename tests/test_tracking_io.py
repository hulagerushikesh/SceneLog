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


def test_enlarged_squares_come_from_the_same_moment_and_place(tmp_path):
    import subprocess

    import imageio_ffmpeg

    from scenelog.tracking import frames, looks

    video = tmp_path / "v.mp4"  # grey, with a red block at (200, 100)-(240, 140)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi", "-i",
                    "color=c=gray:s=640x360:r=10:d=2,drawbox=x=200:y=100:w=40:h=40:color=red:t=fill", str(video)], check=True)
    plain = list(frames(str(video), 5, (320, 180)))
    both = list(looks(str(video), 5, (320, 180), [(180, 80, 260, 160), (400, 100, 480, 180)], side=320))
    assert len(plain) == len(both) and all((a == b).all() for a, (b, _) in zip(plain, both, strict=True))
    red, empty = both[3][1]
    assert red.shape == (320, 320, 3) and red[160, 160, 0] > 200 and red[160, 160, 1] < 60 and np.ptp(empty.astype(int)) < 12
    assert red[20, 20, 1] > 90  # the block starts a quarter of the way in, so the corner is still grey


class FakeDetector:
    """Sees one person and one car in whatever it is shown, at fixed places."""

    input_size = 64

    def detect(self, picture):
        from types import SimpleNamespace

        return [SimpleNamespace(class_id=0, score=0.5, xyxy=np.array([20.0, 20, 30, 40])),
                SimpleNamespace(class_id=2, score=0.9, xyxy=np.array([1.0, 30, 30, 50]))]


def test_a_closer_look_takes_only_whole_people_from_the_square():
    from types import SimpleNamespace

    from scenelog.tracking import people_in

    picture = np.zeros((64, 64, 3), np.uint8)
    (one,) = people_in(FakeDetector(), picture, (100, 200, 228, 328), (1920, 1080))
    assert one == [0, 0.5, 140.0, 240.0, 160.0, 280.0]  # twice as large in the source, from the square's corner
    cut = SimpleNamespace(detect=lambda p: [SimpleNamespace(class_id=0, score=0.9, xyxy=np.array([0.0, 20, 9, 40]))])
    assert people_in(cut, picture, (100, 200, 228, 328), (1920, 1080)) == []
    assert people_in(cut, picture, (0, 200, 128, 328), (1920, 1080))  # the picture's own edge cuts nobody off


def test_the_square_holds_the_place_and_stays_in_the_picture():
    from scenelog.tracking import closer_square, closer_squares

    assert closer_square([[1000, 600], [1200, 600]], (1920, 1080)) == (780, 280, 1420, 920)
    assert closer_square([[-30, -20], [50, 40]], (1920, 1080)) == (0, 0, 640, 640)
    x1, y1, x2, y2 = closer_square([[100, 100], [1800, 100], [1800, 900]], (1920, 1080))
    assert (x2 - x1, y2 - y1) == (1080, 1080) and y1 == 0
    line = {"type": "line", "line": [[1000, 600], [1200, 600]]}
    scene = {"places": [line | {"look_for": ["person"]}, line | {"look_for": ["vehicle"]}, line]}
    assert closer_squares(scene, (1920, 1080)) == []  # only when asked for
    assert closer_squares(scene | {"closer_look": True}, (1920, 1080)) == [(780, 280, 1420, 920)]
