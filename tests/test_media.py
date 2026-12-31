import cv2
import numpy as np
import pytest

from scenelog.media import context_box, near_path, write_clip, write_thumb


class OneFrame:
    """A stand-in for an open video that always gives the same picture."""

    def __init__(self, frame):
        self.frame = frame

    def set(self, *_):
        pass

    def read(self):
        return self.frame is not None, self.frame


def test_the_close_up_is_little_more_than_the_box_and_inside_the_picture():
    x1, y1, x2, y2 = context_box((500, 400, 700, 500), 1920, 1080, near=True)
    assert x1 <= 500 and x2 >= 700 and y1 <= 400 and y2 >= 500 and x2 - x1 < 260
    assert context_box((500, 400, 700, 500), 1920, 1080)[2] - context_box((500, 400, 700, 500), 1920, 1080)[0] >= 560
    x1, y1, x2, y2 = context_box((-100, 900, 200, 1100), 1920, 1080, near=True)  # half out of view
    assert x1 == 0 and y2 <= 1080 and x2 - x1 <= 360


def test_a_close_up_is_made_with_the_picture_and_heads_are_blurred_in_both(tmp_path):
    rng = np.random.default_rng(0)
    frame = rng.integers(0, 255, (1080, 1920, 3), np.uint8)
    out, plain = tmp_path / "v_1_2.jpg", tmp_path / "w_1_2.jpg"
    box = (900, 400, 1000, 640)
    assert write_thumb(OneFrame(frame), 1.0, box, lambda f, t: [box], out)
    assert write_thumb(OneFrame(frame), 1.0, box, lambda f, t: [], plain)
    for a, b in ((out, plain), (near_path(out), near_path(plain))):
        a, b = cv2.imread(str(a)), cv2.imread(str(b))
        assert a.shape == b.shape and np.abs(a.astype(int) - b).max() > 60  # the head is no longer the same
    assert not write_thumb(OneFrame(None), 1.0, box, lambda f, t: [], tmp_path / "x.jpg")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["v_1_2.jpg", "v_1_2.near.jpg", "w_1_2.jpg", "w_1_2.near.jpg"]


def striped(path, fps, seconds=20):
    """A video that says its own time: a bright bar that is as far along the picture as the video has played."""
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (640, 360))
    for i in range(int(seconds * fps)):
        frame = np.zeros((360, 640, 3), np.uint8)
        frame[:, :int(640 * i / fps / seconds)] = 255
        out.write(frame)
    out.release()
    return cv2.VideoCapture(str(path))


@pytest.mark.parametrize("said", [None, 30.0])  # some cameras say a higher rate than they give
@pytest.mark.parametrize("fps", [5, 8, 10, 12.5, 15, 25, 30])
def test_a_clip_plays_in_real_time_whatever_the_rate_of_its_video(tmp_path, fps, said):
    cap = striped(tmp_path / "in.mp4", fps)
    write_clip(cap, said or fps, 5.0, 15.0, lambda f, t: [], [], tmp_path / "out.mp4")
    clip = cv2.VideoCapture(str(tmp_path / "out.mp4"))
    times = []
    while (got := clip.read())[0]:
        times.append((got[1][270, :, 0] > 127).sum() / got[1].shape[1] * 20)
    assert clip.get(cv2.CAP_PROP_FPS) == 10 and 100 <= len(times) <= 101
    assert max(abs(t - (5 + i / 10)) for i, t in enumerate(times)) <= 1 / fps + 0.1


def test_pictures_a_camera_dropped_do_not_shorten_the_clip(tmp_path):
    class Dropped:
        """Ten a second, but nothing between 7 and 10 seconds."""
        times = [i / 10 for i in range(50, 160) if not 70 < i < 100]
        now = -1

        def set(self, *_):
            pass

        def get(self, what):
            return {cv2.CAP_PROP_POS_MSEC: self.times[self.now] * 1000, cv2.CAP_PROP_FRAME_WIDTH: 640, cv2.CAP_PROP_FRAME_HEIGHT: 360}[what]

        def read(self):
            self.now += 1
            return True, np.full((360, 640, 3), 40 if self.times[self.now] < 8 else 200, np.uint8)

    write_clip(Dropped(), 10.0, 5.0, 15.0, lambda f, t: [], [], tmp_path / "out.mp4")
    clip, light = cv2.VideoCapture(str(tmp_path / "out.mp4")), []
    while (got := clip.read())[0]:
        light.append(got[1].mean() > 120)
    assert 100 <= len(light) <= 101 and 49 <= light.index(True) <= 51  # the picture before the gap stays until there is a new one
