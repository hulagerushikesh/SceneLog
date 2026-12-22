from scenelog.alerts import alerts, clock_s, like_key

RULES = [
    {"id": "after_hours", "name": "After hours", "type": "closed", "from": "15:50", "to": "16:00"},
    {"id": "busy", "name": "Busy gate", "type": "busy", "count": 3, "minutes": 2},
    {"id": "watch", "name": "Red in", "type": "watch", "colour": "red", "dir": "in"},
]


def x(clock, d="in", colour="black"):
    return {"s": clock_s(clock), "dir": d, "colour": colour}


def test_closed_and_watch():
    cs = [x("15:49:59"), x("15:50:00", "out"), x("15:10:00", "in", "red"), x("15:11:00", "out", "red")]
    got = [(a["rule"], a["index"]) for a in alerts(cs, RULES)]
    assert ("after_hours", 1) in got and ("after_hours", 0) not in got
    assert ("watch", 2) in got and ("watch", 3) not in got


def test_busy_fires_once_per_busy_spell_and_rearms():
    cs = [x("15:00:00"), x("15:00:30"), x("15:01:00"), x("15:01:30"),  # one spell: alert at the 3rd
          x("15:10:00"), x("15:10:20"), x("15:10:40")]  # quiet in between, a new spell
    busy = [a["index"] for a in alerts(cs, RULES) if a["rule"] == "busy"]
    assert busy == [2, 6]


def test_busy_rearms_when_count_dropped_between_crossings():
    # 3 within 2 min -> alert; at 15:03:10 only one is left in the window, then
    # 15:03:15 makes 2 and 15:03:20 makes 3 again -> a second alert
    cs = [x("15:00:00"), x("15:00:10"), x("15:01:00"), x("15:03:10"), x("15:03:15"), x("15:03:20")]
    busy = [a["index"] for a in alerts(cs, RULES) if a["rule"] == "busy"]
    assert busy == [2, 5]


def test_stay_longer_and_place_filter():
    rules = [{"id": "long", "name": "Long stop", "type": "stay_longer", "minutes": 1, "place": "bay"},
             {"id": "late", "name": "Late", "type": "closed", "from": "15:00", "to": "16:00", "place": "gate"}]
    ev = [{"s": 100, "event": "stay", "place": "bay", "start_s": 100, "duration": 75, "dir": "", "colour": ""},
          {"s": 200, "event": "stay", "place": "bay", "start_s": 200, "duration": 59, "dir": "", "colour": ""},
          {"s": clock_s("15:30"), "event": "cross", "place": "gate", "dir": "in", "colour": "red"},
          {"s": clock_s("15:31"), "event": "cross", "place": "other", "dir": "in", "colour": "red"}]
    got = [(a["rule"], a["index"], a["s"]) for a in alerts(ev, rules)]
    assert got == [("long", 0, 160), ("late", 2, clock_s("15:30"))]


def test_not_useful_mutes_only_alerts_like_it():
    cs = [x("15:51:00", "in", "red"), x("15:52:00", "in", "red"), x("15:53:00", "out", "red")]
    muted = {like_key("after_hours", cs[0])}
    got = [(a["rule"], a["index"]) for a in alerts(cs, RULES, muted)]
    assert ("after_hours", 0) not in got and ("after_hours", 1) not in got
    assert ("after_hours", 2) in got  # going out is not "like" it
    assert ("watch", 0) in got and ("watch", 1) in got  # another rule is untouched
