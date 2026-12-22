import numpy as np

from scenelog.stay import Look, StayConfig, crop_hist, mean_look, pair_stays, plan_crops


def look(hot_bin: int, height: float = 60.0, n: int = 56) -> Look:
    h = np.full(n, 0.002)
    h[hot_bin] = 1.0
    return Look(h / h.sum(), height)


def test_pairs_same_looking_vehicle_and_lists_the_rest():
    times = [10.0, 20.0, 100.0, 130.0]
    dirs = ["in", "in", "out", "out"]
    looks = [look(3), look(30), look(30), look(50)]
    stays = pair_stays(times, dirs, looks)
    pairs = [(s.in_idx, s.out_idx) for s in stays]
    assert (1, 2) in pairs
    assert (0, None) in pairs  # still inside
    assert (None, 3) in pairs  # already inside
    s = next(s for s in stays if s.in_idx == 1)
    assert s.stayed_s == 80.0


def test_out_before_in_or_too_soon_is_never_a_pair():
    stays = pair_stays([50.0, 10.0, 52.0], ["in", "out", "out"], [look(3), look(3), look(3)])
    assert all(s.in_idx is None or s.out_idx is None for s in stays)


def test_two_look_alikes_are_left_unmatched():
    times = [10.0, 20.0, 100.0]
    dirs = ["in", "in", "out"]
    stays = pair_stays(times, dirs, [look(7), look(7), look(7)])
    assert all(s.in_idx is None or s.out_idx is None for s in stays)


def test_size_difference_separates_same_colour():
    cfg = StayConfig()
    times = [10.0, 20.0, 100.0]
    stays = pair_stays(times, ["in", "in", "out"], [look(7, 40), look(7, 120), look(7, 118)], cfg)
    assert any(s.in_idx == 1 and s.out_idx == 2 for s in stays)


def test_outline_matches_mirror_image_and_separates_other_shapes():
    from scenelog.stay import crop_shape, distance

    img = np.full((60, 120, 3), 128, np.uint8)
    img[30:50, 10:110] = 40  # long low body
    img[15:30, 10:50] = 40  # cab at the left end
    flipped = img[:, ::-1].copy()
    other = np.full((60, 120, 3), 128, np.uint8)
    other[10:50, 30:90] = 40  # tall box
    a, b, c = (crop_shape(x, (0, 0, 120, 60)) for x in (img, flipped, other))
    hist = np.full(56, 1 / 56)
    cfg = StayConfig()
    same = distance(Look(hist, 60, a), Look(hist, 60, b), cfg)
    diff = distance(Look(hist, 60, a), Look(hist, 60, c), cfg)
    assert same < 0.01 < diff


def test_crop_hist_and_plan():
    img = np.zeros((100, 100, 3), np.uint8)
    img[20:80, 20:80] = (0, 0, 255)  # red square
    h = crop_hist(img, (20, 20, 80, 80), 0.1)
    assert h is not None and abs(h.sum() - 1) < 1e-9
    assert crop_hist(img, (10, 10, 11, 11), 0.1) is None
    lk = mean_look([h, None, h], 60)
    assert lk is not None and lk.height == 60
    times = np.arange(0, 10, 0.2)
    boxes = np.stack([np.array([0, 0, 10 + t, 10 + t]) for t in times])
    p = plan_crops(times, boxes, 5.0, boxes[25], StayConfig(crops=3, window_s=1.0))
    assert len(p.samples) == 3 and all(abs(t - 5) <= 1.0 for t, _ in p.samples)
