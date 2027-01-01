import pytest

from scenelog.moments import MOST_S, cut, film, joined, span_of, spread, whole

FILE = {"start_s": 0.0, "end_s": 36000.0}


def line(i, kind, start, end=None, came=None, left=None, **more):
    return {"id": i, "kind": kind, "start_s": float(start), "end_s": None if end is None else float(end), "arrival_seen": came, "leaving_seen": left,
            "removed": False, "all_day": False, "by_person": False, "corrected_by": None, "from_start": False, "recording_id": 1, **more}


def visit(i, start, end, came=True, left=True, **more):
    return line(i, "visit", start, end, came, left, **more)


def alert(i, entry, s, rule="busy", useful=None, hidden=False, name=None):
    return {"id": i, "entry_id": entry, "rule": rule, "name": name or rule, "s": float(s), "useful": useful, "hidden": hidden}


def show(entries, alerts=(), file=FILE, without=(), until=None):
    clips = {(e["id"], end): span_of(s, file) for e in entries for end, s in ((False, e["start_s"]), (True, e["end_s"]))
             if s is not None and e["id"] not in without}
    return film(entries, list(alerts), clips, until)


def shown(f):
    return [(m["entry"], "left" if m["end"] else "came") for c in f["clips"] for m in c["moments"]]


def rung(f):
    return {m["entry"]: m["alerts"] for c in f["clips"] for m in c["moments"]}


def test_a_visit_seen_coming_and_going_gives_two_clips_in_time_order():
    f = show([visit(2, 500, 900), visit(1, 100, 700), visit(3, 300, 400, left=False)])
    assert shown(f) == [(1, "came"), (3, "came"), (2, "came"), (1, "left"), (2, "left")]
    assert f["counts"]["moves"] == 5


def test_a_stop_is_cut_off_by_the_edge_of_the_video_but_not_by_the_edge_of_a_file():
    parts = [(0, 100), (100, 200), (240, 300), (400, 500)]  # the next file, one 40 seconds later, and one after a real break
    video = {"start_s": 0.0, "end_s": 500.0, "sources": [{"start_s": float(a), "end_s": float(b)} for a, b in parts[::-1]]}

    def edges(start, end, **more):
        e = line(1, "stay", start, end, **more)
        return tuple(cut(e, video).values()), whole(e | cut(e, video))

    assert edges(50, 60) == edges(50, 99.9) == edges(100, 150) == edges(150, 199.9) == edges(240, 250) == ((False, False), True)
    assert edges(0.2, 60) == edges(401, 450) == ((True, False), False)
    assert edges(150, 299.8) == edges(450, 499.8) == ((False, True), False) and edges(0, 300) == ((True, True), False)
    assert edges(3, 295) == ((False, False), True)  # it was seen to stop, and to go
    assert edges(0, 300, original={"start_s": 5, "end_s": 300}) == edges(0, 300, by_person=True) == ((False, False), True)  # a person knows
    for e in (visit(1, 0, 300), line(1, "crossing", 0)):
        assert not any(cut(e, video).values())
    assert whole(visit(1, 0, 300)) and not whole(visit(1, 0, 300, left=False)) and not whole(line(1, "crossing", 0))


def test_removed_lines_and_lines_without_video_are_left_out():
    f = show([visit(1, 100, 200, removed=True), visit(2, 300, 400), visit(3, 500, 600)], without=[2])
    assert shown(f) == [(3, "came"), (3, "left")]
    assert f["counts"]["moves"] == 4  # the one without video did happen; the removed one did not


def test_a_vehicle_there_all_along_is_never_a_clip_even_with_an_alert():
    there = visit(1, 0, 36000, came=False, left=False, all_day=True)
    f = show([there], [alert(1, 1, 600)])
    assert f["clips"] == [] and f["seconds"] == 0
    assert (f["counts"]["still"], f["counts"]["all_along"], f["counts"]["alerts"]) == (1, True, 1)
    assert not show([there, visit(2, 700, 900, came=False, left=False)])["counts"]["all_along"]  # first seen after a while: not said of it


def test_ordinary_crossings_are_counted_but_never_shown():
    f = show([line(1, "crossing", 100), line(2, "crossing", 200)], [alert(5, 2, 200)])
    assert shown(f) == [(2, "came")] and rung(f) == {2: [5]} and f["counts"]["crossings"] == 2


@pytest.mark.parametrize("off", [{"useful": False}, {"hidden": True}])
def test_an_alert_that_does_not_help_is_no_reason(off):
    f = show([line(1, "crossing", 100), visit(2, 300, 400, left=False)], [alert(1, 1, 100, **off), alert(2, 2, 300, **off)])
    assert shown(f) == [(2, "came")] and rung(f) == {2: []}  # the coming itself still is one


def test_one_clip_for_each_joined_alert():
    rows = [line(i, "crossing", s) for i, s in enumerate((100, 390, 680, 900))]  # each is less than 5 minutes after the one before
    f = show(rows, [alert(i, i, e["start_s"]) for i, e in enumerate(rows)])
    assert shown(f) == [(0, "came"), (2, "came")] and f["counts"]["alerts"] == 2


def groups(alerts, entries):
    return [j["alerts"] for j in joined(alerts, entries)]


def test_alerts_join_within_five_minutes_of_the_first_one():
    rows = [line(i, "crossing", 0) for i in range(6)]
    assert groups([alert(1, 1, 1000), alert(2, 2, 1300)], rows) == [[1, 2]]
    assert groups([alert(1, 1, 1000), alert(2, 2, 1301)], rows) == [[1], [2]]
    every4 = [alert(i, i, 1000 + 240 * i) for i in range(6)]
    assert groups(every4, rows) == [[0, 1], [2, 3], [4, 5]]  # a car every 4 minutes is not one alert until morning
    assert groups([alert(1, 1, 1000), alert(2, 1, 1000, "late")], rows) == [[1], [2]]  # another rule is another alert


def test_vehicles_that_were_already_there_are_one_alert_of_their_own():
    there = [visit(i, 5, 9000, came=False, left=False, from_start=True) for i in (1, 2, 3)]
    later, arrived = visit(4, 730, 9000, came=False, left=False), visit(5, 200, 9000, left=False)
    got = joined([alert(1, 1, 1805), alert(2, 2, 1805), alert(3, 3, 2300), alert(4, 4, 1806), alert(5, 5, 2107)], [*there, later, arrived])
    assert [(j["alerts"], j["from_start"], j["id"]) for j in got] == [([1, 2, 3], True, 1), ([4], False, 4), ([5], False, 5)]
    second = visit(9, 20000, 21000, came=False, left=False, from_start=True, recording_id=2)  # it may have come between the two videos
    assert groups([alert(1, 1, 1805), alert(9, 9, 21800)], [*there, second]) == [[1], [9]]


def test_hidden_and_shown_alerts_are_never_joined():
    rows = [line(i, "crossing", 100) for i in (1, 2, 3)]
    got = joined([alert(1, 1, 100), alert(2, 2, 110, hidden=True), alert(3, 3, 120)], rows)
    assert [(j["alerts"], j["hidden"]) for j in got] == [([1, 3], False), ([2], True)]


def test_one_rule_that_came_to_mean_another_place_is_not_joined():
    lines = [line(1, "crossing", 100), line(2, "crossing", 200, recording_id=2)]
    alerts = [alert(1, 1, 100, "hours_1", name="Gate used at night"), alert(2, 2, 200, "hours_1", name="Back door used at night")]
    assert groups(alerts, lines) == [[1], [2]]


def test_a_removed_line_is_taken_out_before_joining():
    rows = [line(1, "crossing", 100), line(2, "crossing", 390), line(3, "crossing", 450)]
    rang = [alert(1, 1, 100), alert(2, 2, 390), alert(3, 3, 450)]
    assert groups(rang, rows) == [[1, 2], [3]]
    rows[0]["removed"] = True
    assert groups(rang, rows) == [[2, 3]]


def test_one_that_joins_after_not_useful_is_shown():
    rows = [line(i, "crossing", 100 * i) for i in (1, 2, 3)]
    judged = [alert(1, 1, 100, useful=False), alert(2, 2, 200, useful=False)]
    assert shown(show(rows, judged)) == []
    f = show(rows, [*judged, alert(3, 3, 300)])
    assert shown(f) == [(3, "came")] and f["counts"]["alerts"] == 1  # the one nobody has judged is the one to see


def test_the_kinds_of_alert_take_turns():
    rows = [line(i, "crossing", 400 * i) for i in range(1, 60)]
    f = show(rows, [*(alert(i, i, 400 * i) for i in range(1, 59)), alert(59, 59, 23600, "late")])
    assert 59 in rung(f) and f["seconds"] <= MOST_S


def test_a_short_stop_with_an_alert_is_shown_for_its_alert():
    f = show([visit(1, 100, 3000, came=False), line(2, "stay", 150, 160), line(3, "stay", 200, 210)], [alert(2, 2, 150), alert(3, 3, 200)])
    assert rung(f) == {1: [], 2: [2]}  # and one is enough for the two alerts, 50 seconds apart


def test_a_line_with_two_alerts_is_shown_for_both():
    f = show([line(1, "crossing", 100)], [alert(1, 1, 100), alert(2, 1, 100, "late"), alert(3, 1, 100, "red", useful=False)])
    assert rung(f) == {1: [1, 2]} and f["counts"]["alerts"] == 3


def test_stops_of_half_a_minute_or_more_come_last_and_longest_first():
    stops = [line(i, "stay", 100 * i, 100 * i + 29 + i) for i in range(40)]
    f = show([*stops, visit(99, 9000, 9500)])
    ids = [i for i, _ in shown(f)]
    assert 0 not in ids and 99 in ids  # 29 seconds is a short stop
    assert ids[:-2] == list(range(40 - len(ids[:-2]), 40)) and f["seconds"] <= MOST_S  # the longest ones, played in time order


def test_moments_within_four_seconds_share_one_clip_that_shows_both():
    f = show([visit(1, 100, 900, left=False), visit(2, 104, 900, left=False)])
    (c,) = f["clips"]
    assert [(m["entry"], m["at"]) for m in c["moments"]] == ([(1, 4.0), (2, 8.0)] if c["entry"] == 1 else [(1, 0.0), (2, 4.0)])
    assert c["to"] - c["from"] == f["seconds"] and len(show([visit(1, 100, 900, left=False), visit(2, 104.5, 900, left=False)])["clips"]) == 2


def test_never_longer_than_the_limit_and_then_from_all_over_the_day():
    rows = [visit(i, 300 * i, 300 * i + 100) for i in range(1, 100)]
    f = show(rows)
    times = [rows[i - 1]["start_s"] for i, _ in shown(f)]
    assert MOST_S - 7 < f["seconds"] <= MOST_S
    assert times == sorted(times) and times[0] < 3000 and times[-1] > 27000
    assert spread([]) == [] and sorted(spread(list(range(11)))) == list(range(11))


def test_the_part_that_is_played():
    def part(e, alerts=(), **more):
        (c,) = show([e], alerts, **more)["clips"]
        return c["from"], c["to"]

    assert part(line(1, "crossing", 100), [alert(1, 1, 100)]) == (1.0, 8.0)
    assert part(visit(1, 100, 900, left=False)) == (3.0, 10.0) == part(line(1, "stay", 100, 200))
    assert part(visit(1, 100, 900, came=False)) == (0.0, 5.0)


def test_near_the_edge_of_a_video_file_the_clip_is_shorter():
    early = show([visit(1, 1.5, 900, left=False)])["clips"][0]
    assert (early["from"], early["to"], early["moments"][0]["at"]) == (0.5, 7.5, 1.5)
    late = show([visit(1, 100, 35999, came=False)])["clips"][0]
    assert (late["from"], late["to"]) == (0.0, 5.0)
    assert show([visit(1, 36000, 36000, came=True, left=False)], file={"start_s": 36000.0, "end_s": 36000.5})["clips"] == []


def test_a_time_corrected_to_outside_the_clip_is_not_shown():
    e = visit(1, 100, 900, left=False)
    moved = {**e, "start_s": 160.0, "corrected_by": "Asha"}
    f = film([moved], [], {(1, False): span_of(100.0, FILE)})
    assert f["clips"] == [] and f["counts"]["by_hand"]


def test_what_a_live_camera_saw_just_now_waits():
    assert shown(show([visit(1, 100, 500), visit(2, 480, 900, left=False)], until=450)) == [(1, "came")]
    assert shown(show([visit(1, 100, None, left=False)], until=450)) == [(1, "came")]  # still there


def test_two_video_files_that_meet_do_not_share_a_clip():
    a, b = line(1, "crossing", 599.9), line(2, "crossing", 601)
    clips = {(1, False): span_of(599.9, {"start_s": 0.0, "end_s": 600.0}), (2, False): span_of(601.0, {"start_s": 600.0, "end_s": 1200.0})}
    f = film([a, b], [alert(1, 1, 599.9), alert(2, 2, 601, "late")], clips)
    assert [(c["entry"], c["from"], c["to"], len(c["moments"])) for c in f["clips"]] == [(1, 1.0, 4.1, 1), (2, 0.0, 5.0, 1)]


def test_a_moment_just_past_the_end_of_its_video_file_is_not_shown():
    f = show([line(1, "crossing", 600.5)], [alert(1, 1, 600.5)], file={"start_s": 0.0, "end_s": 600.0})
    assert f["clips"] == [] and f["counts"]["alerts"] == 1


def test_a_camera_that_was_away_begins_again():
    from scenelog.moments import began
    parts = [{"start_s": a, "end_s": b} for a, b in ((100, 160), (160, 220), (225, 300), (400, 500))]
    assert [began({"start_s": 100, "sources": parts}, s) for s in (130, 290, 450, 50)] == [100, 100, 400, 100]
    there = [visit(i, s, 9000, came=False, left=False, from_start=True, began=b) for i, s, b in ((1, 100, 100), (2, 401, 400))]
    assert len(joined([alert(1, 1, 2000), alert(2, 2, 2100)], there)) == 2
