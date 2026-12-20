from scenelog.events import Candidate
from scenelog.matching import LabelledEvent, iou, match

CAR = (100.0, 100.0, 300.0, 200.0)


def cand(kind, t, box=CAR):
    return Candidate(kind, t, vehicle_track_id=1, vehicle_box=box)


def test_iou_basics():
    assert iou(CAR, CAR) == 1.0
    assert iou(CAR, (400, 400, 500, 500)) == 0.0


def test_match_needs_same_type_and_time_window():
    labels = [LabelledEvent("vehicle_stops", 10.0, 14.0)]
    assert match([cand("vehicle_stops", 15.5)], labels) == {0: 0}  # inside +2 s slack
    assert match([cand("vehicle_stops", 17.0)], labels) == {}
    assert match([cand("vehicle_starts", 12.0)], labels) == {}


def test_each_label_matches_once():
    labels = [LabelledEvent("vehicle_stops", 10.0, 14.0)]
    pairs = match([cand("vehicle_stops", 11.0), cand("vehicle_stops", 12.0)], labels)
    assert len(pairs) == 1


def test_vehicle_box_must_overlap_when_known():
    labels = [LabelledEvent("vehicle_stops", 10.0, 14.0, vehicle_boxes={12.0: CAR})]
    assert match([cand("vehicle_stops", 12.0)], labels) == {0: 0}
    far = (1000.0, 1000.0, 1200.0, 1100.0)
    assert match([cand("vehicle_stops", 12.0, far)], labels) == {}
