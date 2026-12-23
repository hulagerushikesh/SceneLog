import json

from scenelog.remember import clip_span, entries_from, remember_run
from scenelog.store import Store

CLIP = "2018-03-11.11-15-01.11-20-01.school.G424"
STAY = {"place": "bay", "event": "stay", "kind": "vehicle", "time_s": 10.0, "s": 40511.0, "start_s": 40511.0,
        "end_s": 40711.0, "duration": 200.0, "clip": CLIP, "box": [1, 2, 3, 4], "end_box": [1, 2, 3, 4]}
CROSS = {"place": "gate", "event": "cross", "kind": "vehicle", "time_s": 5.0, "s": 40506.0, "dir": "in",
         "dir_word": "in", "clip": CLIP, "box": [1, 2, 3, 4]}
VISIT = STAY | {"arrived": True, "departed": False}
RULES = [{"id": "long", "name": "Stayed long", "type": "stay_longer", "minutes": 2, "place": "bay"},
         {"id": "shut", "name": "After hours", "type": "closed", "from": "11:00:00", "to": "12:00:00", "place": "gate"}]


def test_crossings_and_visits_become_diary_lines_with_their_alerts():
    gate, bay = entries_from([CROSS, STAY], [VISIT], RULES)
    assert (gate["kind"], gate["direction"], [a["rule"] for a in gate["alerts"]]) == ("crossing", "in", ["shut"])
    assert (bay["kind"], bay["arrival_seen"], bay["leaving_seen"]) == ("visit", True, False)
    assert bay["alerts"] == [{"rule": "long", "name": "Stayed long", "s": 40631.0}]


def test_a_long_visit_hidden_for_a_while_still_raises_its_alert():
    pieces = [STAY | {"end_s": 40571.0, "duration": 60.0}, STAY | {"s": 40651.0, "start_s": 40651.0, "duration": 60.0}]
    (bay,) = entries_from(pieces, [VISIT], RULES)  # neither piece is 2 minutes long, the visit is
    assert [a["s"] for a in bay["alerts"]] == [40631.0]


def test_without_a_visit_log_stays_are_shown():
    assert [e["kind"] for e in entries_from([STAY], None, [])] == ["stay"]


def test_clip_span_comes_from_its_name():
    assert clip_span(CLIP) == (40501, 40801)


def test_a_run_folder_is_remembered_once_even_when_saved_twice(tmp_path):
    run = tmp_path / "run"
    (run / CLIP).mkdir(parents=True)
    (run / CLIP / "events.json").write_text(json.dumps({"paused": [[1.0, 4.0]]}))
    (run / "all_events.json").write_text(json.dumps(
        {"camera": "G424", "date": "2018-03-11", "clips": [CLIP], "events": [CROSS, STAY]}))
    (run / "visits.json").write_text(json.dumps({"visits": [VISIT]}))
    s = Store(tmp_path / "x.db")
    first = remember_run(s, run, {"places": [], "rules": RULES}, "Loading bay")
    assert remember_run(s, run, {"places": [], "rules": RULES}, "Loading bay") == first
    assert first[1] == 2 and len(s.diary("Loading bay")) == 2 and len(s.alerts()) == 2
    s.close()
