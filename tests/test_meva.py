import datetime as dt

import pytest

from scenelog.meva import Clip, load_activities, load_geometry, load_types

ACTS = """\
- { meta: "example" }
- { act: { act2: { vehicle_stops: 1.0 }, id2: 7, timespan: [{ tsr0: [300, 420] }], src: truth,
    actors: [{ id1: 3, timespan: [{ tsr0: [300, 420] }] }] } }
- { act: { act2: { person_talks_to_person: 1.0 }, id2: 8, timespan: [{ tsr0: [10, 90] }],
    actors: [{ id1: 1, timespan: [{ tsr0: [10, 90] }] }, { id1: 2, timespan: [{ tsr0: [10, 90] }] }] } }
- { act: { act2: { person_exits_vehicle: 1.0 }, id2: 9, timespan: [{ tsr0: [500, 560] }],
    actors: [{ id1: 4, timespan: [{ tsr0: [500, 560] }] }, { id1: 3, timespan: [{ tsr0: [500, 560] }] }] } }
"""
TYPES = """\
- { meta: "example" }
- { types: { id1: 3, cset3: { vehicle: 1.0 } } }
- { types: { id1: 4, cset3: { person: 1.0 } } }
"""
GEOM = """\
- { meta: "example" }
- { geom: { id1: 3, id0: 1, ts0: 300, g0: 100 200 300 260, src: truth } }
- { geom: { id1: 3, id0: 2, ts0: 301, g0: 101 200 301 260, src: truth } }
- { geom: { id1: 4, id0: 3, ts0: 500, g0: 310 180 340 260, src: truth } }
"""


def test_clip_name_parsing_and_start_time():
    c = Clip.parse("drops/2018-03-07.17-20-06.17-25-06.school.G339.r13.avi")
    assert (c.date, c.site, c.camera) == ("2018-03-07", "school", "G339")
    assert c.name == "2018-03-07.17-20-06.17-25-06.school.G339"
    assert c.start_time == dt.datetime(2018, 3, 7, 17, 20, 6)
    assert Clip.parse(c.name + ".activities.yml") == c


def test_bad_clip_name_is_refused():
    with pytest.raises(ValueError):
        Clip.parse("../../etc/passwd")


def test_activities_filtered_by_name(tmp_path):
    p = tmp_path / "x.activities.yml"
    p.write_text(ACTS)
    acts = load_activities(p, {"vehicle_stops", "person_exits_vehicle"})
    assert [(a.name, a.start_frame, a.end_frame, a.actor_ids) for a in acts] == [
        ("vehicle_stops", 300, 420, [3]),
        ("person_exits_vehicle", 500, 560, [4, 3]),
    ]
    assert len(load_activities(p)) == 3


def test_types_and_geometry(tmp_path):
    (tmp_path / "t.yml").write_text(TYPES)
    (tmp_path / "g.yml").write_text(GEOM)
    assert load_types(tmp_path / "t.yml") == {3: "vehicle", 4: "person"}
    geom = load_geometry(tmp_path / "g.yml", ids={3})
    assert list(geom) == [3]
    assert geom[3][301] == (101.0, 200.0, 301.0, 260.0)
