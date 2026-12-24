import pytest

from scenelog import access
from scenelog.access import AccessProblem, Door
from scenelog.store import Store

GOOD, OTHER = "four green mango trees", "seven slow yellow buses"


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "scenelog.db")
    yield s
    s.close()


def test_the_first_person_is_a_manager_and_there_is_only_one_first(store):
    assert not access.anyone(store)
    assert access.add_person(store, "  Asha  Rao ", GOOD, False, first=True) == "Asha Rao"
    assert access.people(store)[0]["manager"] is True
    with pytest.raises(AccessProblem, match="already has a login"):
        access.add_person(store, "Ravi", GOOD, True, first=True)


def test_a_password_is_never_stored_as_typed(store, tmp_path):
    access.add_person(store, "Asha", GOOD, True)
    access.add_person(store, "Ravi", GOOD, False)
    a, b = (access.person(store, n)["password"] for n in ("Asha", "Ravi"))
    assert a != b and GOOD.encode() not in (tmp_path / "scenelog.db").read_bytes()


def test_weak_passwords_and_names_are_refused(store):
    for bad in ("short", "password", "aaaaaaaaaa", None, "x" * 300):
        with pytest.raises(AccessProblem):
            access.add_person(store, "Asha", bad, True)
    for name in ("", "SceneLog", "n" * 41, "a\nb\x00"):
        with pytest.raises(AccessProblem):
            access.add_person(store, name, GOOD, True)
    access.add_person(store, "Asha", GOOD, True)
    with pytest.raises(AccessProblem, match="already someone"):
        access.add_person(store, "ASHA", GOOD, True)


def test_sign_in_runs_out_when_unused_and_after_a_day_of_work(store):
    clock = Clock()
    door = Door(clock)
    access.add_person(store, "Asha", GOOD, True)
    name, token = door.sign_in(store, "asha", GOOD)
    assert name == "Asha" and door.who(store, token)["manager"]
    assert door.who(store, None) is None and door.who(store, "made up") is None
    for _ in range(3):  # what the page asks by itself does not count as use
        clock.now += access.IDLE_S / 2 - 1
        still = door.who(store, token, by_itself=True)
    assert still is None
    _, token = door.sign_in(store, "Asha", GOOD)
    t0 = clock.now
    while door.who(store, token):
        clock.now += 1500
    assert access.LONGEST_S < clock.now - t0 <= access.LONGEST_S + 1500


def test_wrong_tries_make_the_next_one_wait(store):
    clock = Clock()
    door = Door(clock)
    access.add_person(store, "Asha", GOOD, True)
    for _ in range(access.FREE_TRIES):
        with pytest.raises(AccessProblem, match="do not match"):
            door.sign_in(store, "Asha", OTHER)
    with pytest.raises(AccessProblem, match="Too many"):
        door.sign_in(store, "Asha", GOOD)
    clock.now += access.FIRST_WAIT_S + 1
    assert door.sign_in(store, "Asha", GOOD)[0] == "Asha"
    with pytest.raises(AccessProblem, match="do not match"):
        door.sign_in(store, OTHER, "x")  # a password typed in the name field is not written down
    seen = access.opened(store)
    assert seen[0]["who"] == "Someone" and OTHER not in str(seen)


def test_a_new_password_or_removal_ends_every_sign_in(store):
    door = Door(Clock())
    for n in ("Asha", "Ravi"):
        access.add_person(store, n, GOOD, n == "Asha")
    (_, a), (_, r) = door.sign_in(store, "Asha", GOOD), door.sign_in(store, "Ravi", GOOD)
    access.set_password(store, "Asha", OTHER)
    access.remove_person(store, "Ravi")
    assert door.who(store, a) is None and door.who(store, r) is None
    with pytest.raises(AccessProblem, match="at least one manager"):
        access.remove_person(store, "Asha")
    with pytest.raises(AccessProblem, match="no one"):
        access.remove_person(store, "Ravi")


def test_the_list_does_not_repeat_itself_and_can_be_read_in_parts(store):
    for _ in range(3):
        access.note(store, "Asha", "Opened the diary", "Yard, 2026-12-24")
    access.note(store, "Ravi", "Opened the diary", "Yard, 2026-12-24")
    rows = access.opened(store)
    assert [o["who"] for o in rows] == ["Ravi", "Asha"]
    assert [o["who"] for o in access.opened(store, before=rows[0]["id"])] == ["Asha"]
