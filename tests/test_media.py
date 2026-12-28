import cv2
import numpy as np

from scenelog.media import context_box, near_path, write_thumb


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
