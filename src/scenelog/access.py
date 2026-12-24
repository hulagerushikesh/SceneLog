"""Who may open the app, and the list of who opened what (planning/TWO_WEEK_PLAN.md, D8).

Each person has their own name and password, so a correction or a played clip
can be traced to one person. There are two kinds of people: a manager, who
also adds videos and people and decides how long things are kept, and everyone
else, who reads the diary, marks alerts and fixes lines.

Only a slow, salted fingerprint (scrypt) of a password is stored. Sign-ins
live in the app's own memory, so closing the app signs everyone out. This
keeps people out of the app, not out of the laptop: whoever can use this
computer account can also reach the files.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import secrets
import sqlite3
import threading
import time

from .store import Store

MIN_PASSWORD, MAX_PASSWORD, MAX_NAME = 8, 200, 40
IDLE_S, LONGEST_S = 30 * 60, 12 * 3600  # signed out after half an hour unused, and after 12 hours at most
FREE_TRIES, FIRST_WAIT_S, MAX_WAIT_S = 5, 30, 15 * 60
SAME_AGAIN_S = 10 * 60  # opening the same thing again within this time is not a new line in the list
LIST_DAYS = 365  # how long the list itself is kept
APP = "SceneLog"  # the name used for what the app does by itself
_N, _R, _P = 2 ** 15, 8, 1
TOO_EASY = {"password", "passw0rd", "12345678", "123456789", "1234567890", "qwertyui", "scenelog"}


class AccessProblem(ValueError):
    """Something the person can fix; the text is shown as it is."""


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _fingerprint(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=128 * _N * _R * 2, dklen=32)


def _stored(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_fingerprint(password, salt).hex()}"


_NOBODY = f"{'00' * 16}${'00' * 32}"  # checked for unknown names, so they take as long as known ones


def _same(password: str, stored: str) -> bool:
    salt, want = stored.split("$")
    return hmac.compare_digest(_fingerprint(password, bytes.fromhex(salt)).hex(), want)


def _good_name(name) -> str:
    name = " ".join(str(name or "").split())
    if not name or len(name) > MAX_NAME or not name.isprintable():
        raise AccessProblem("Type a name of up to 40 letters")
    if name.lower() == APP.lower():
        raise AccessProblem("That name is used by the app itself. Choose another")
    return name


def _good_password(password, name: str) -> str:
    if not isinstance(password, str) or not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        raise AccessProblem(f"The password needs at least {MIN_PASSWORD} characters")
    if password.lower() in TOO_EASY or password.lower() == name.lower() or len(set(password)) < 4:
        raise AccessProblem("That password is too easy to guess. Try three or four unrelated words")
    return password


# -- people ----------------------------------------------------------------------
def people(store: Store) -> list[dict]:
    rows = store.db.execute("SELECT name, manager, added_at FROM people ORDER BY manager DESC, name").fetchall()
    return [dict(r) | {"manager": bool(r["manager"])} for r in rows]


def anyone(store: Store) -> bool:
    return store.db.execute("SELECT EXISTS (SELECT 1 FROM people)").fetchone()[0] == 1


def person(store: Store, name: str) -> dict | None:
    r = store.db.execute("SELECT * FROM people WHERE name = ?", (name,)).fetchone()
    return dict(r) | {"manager": bool(r["manager"])} if r else None


def add_person(store: Store, name, password, manager: bool, first: bool = False) -> str:
    """``first``: the very first person, always a manager; refused once there is anyone."""
    name = _good_name(name)
    stored = _stored(_good_password(password, name))
    try:
        with store.db:
            n = store.db.execute(
                "INSERT INTO people (name, manager, password, added_at) SELECT ?, ?, ?, ? "
                "WHERE ? = 0 OR NOT EXISTS (SELECT 1 FROM people)",
                (name, int(first or manager), stored, _now(), int(first))).rowcount
    except sqlite3.IntegrityError:
        raise AccessProblem("There is already someone with this name") from None
    if not n:
        raise AccessProblem("SceneLog already has a login. Sign in instead")
    return name


def set_password(store: Store, name: str, password) -> None:
    if person(store, name) is None:
        raise AccessProblem("There is no one with this name")
    stored = _stored(_good_password(password, name))
    with store.db:
        store.db.execute("UPDATE people SET password = ? WHERE name = ?", (stored, name))


def remove_person(store: Store, name: str) -> None:
    """What they did stays in the diary and in the list; only their login goes."""
    with store.db:
        n = store.db.execute("DELETE FROM people WHERE name = ?1 AND (manager = 0 OR "
                             "(SELECT count(*) FROM people WHERE manager = 1) > 1)", (name,)).rowcount
    if not n:
        raise AccessProblem("SceneLog needs at least one manager" if person(store, name) else "There is no one with this name")


def matches(p: dict, password) -> bool:
    return _same(str(password or "")[:MAX_PASSWORD + 1], p["password"])


# -- signing in --------------------------------------------------------------------
class Door:
    """Sign-ins and wrong tries, kept in memory only."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._in: dict[str, dict] = {}  # fingerprint of the cookie -> {name, password, since, used}
        self._wrong: dict[str, tuple[int, float]] = {}  # name -> (wrong tries in a row, closed until)

    @staticmethod
    def _key(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def sign_in(self, store: Store, name, password) -> tuple[str, str]:
        """(name, cookie). Known and unknown names get the same answer in the same time."""
        name, password = " ".join(str(name or "").split()), str(password or "")[:MAX_PASSWORD + 1]
        p = person(store, name)
        slot = p["name"].lower() if p else ""  # all unknown names share one count
        with self._lock:
            wait = self._wrong.get(slot, (0, 0.0))[1] - self._clock()
        if wait > 0:
            raise AccessProblem(f"Too many wrong tries. Wait {max(1, round(wait))} seconds, then try again")
        good = _same(password, p["password"] if p else _NOBODY) and p is not None
        with self._lock:
            if not good:
                n = self._wrong.get(slot, (0, 0.0))[0] + 1
                shut = min(MAX_WAIT_S, FIRST_WAIT_S * 2 ** (n - FREE_TRIES)) if n >= FREE_TRIES else 0
                self._wrong[slot] = (n, self._clock() + shut)
            else:
                self._wrong.pop(slot, None)
        if not good:
            # an unknown name is not written down: people type a password there by mistake
            note(store, p["name"] if p else "Someone", "Wrong password" if p else "Tried a name that does not exist", again=True)
            raise AccessProblem("That name and password do not match")
        return p["name"], self.let_in(p)

    def let_in(self, p: dict) -> str:
        token, now = secrets.token_urlsafe(32), self._clock()
        with self._lock:
            self._in = {k: v for k, v in self._in.items() if self._open(v, now)}
            self._in[self._key(token)] = {"name": p["name"], "password": p["password"], "since": now, "used": now}
        return token

    @staticmethod
    def _open(s: dict, now: float) -> bool:
        return now - s["used"] <= IDLE_S and now - s["since"] <= LONGEST_S

    def who(self, store: Store, token: str | None, by_itself: bool = False) -> dict | None:
        """The signed-in person; ``by_itself`` marks requests the page makes without anyone
        touching it, which must not keep an unattended screen open."""
        if not token:
            return None
        with self._lock:
            s, now = self._in.get(self._key(token)), self._clock()
            if s is None or not self._open(s, now):
                self._in.pop(self._key(token), None)
                return None
            if not by_itself:
                s["used"] = now
            name, password = s["name"], s["password"]
        p = person(store, name)  # asked every time: a removed person or a changed password is out at once
        return p if p and p["password"] == password else None

    def sign_out(self, token: str) -> None:
        with self._lock:
            self._in.pop(self._key(token), None)


# -- who opened what -----------------------------------------------------------------
def note(store: Store, who: str, what: str, about: str = "", again: bool = False) -> None:
    """Add a line to the list. The same line within 10 minutes is not repeated, unless ``again``."""
    now = dt.datetime.now()
    with store.db:
        if not again:
            since = (now - dt.timedelta(seconds=SAME_AGAIN_S)).isoformat(timespec="seconds")
            if store.db.execute("SELECT 1 FROM opened WHERE who = ? AND what = ? AND about = ? AND at >= ?",
                                (who, what, about, since)).fetchone():
                return
        store.db.execute("INSERT INTO opened (at, who, what, about) VALUES (?, ?, ?, ?)",
                         (now.isoformat(timespec="seconds"), who, what, about))


def opened(store: Store, before: int | None = None, count: int = 100) -> list[dict]:
    """The list, newest first; ``before`` continues from the last line shown."""
    rows = store.db.execute("SELECT * FROM opened WHERE ?1 IS NULL OR id < ?1 ORDER BY id DESC LIMIT ?2",
                            (before, count)).fetchall()
    return [dict(r) for r in rows]


def forget_old(store: Store, now: dt.datetime | None = None) -> None:
    limit = ((now or dt.datetime.now()) - dt.timedelta(days=LIST_DAYS)).isoformat(timespec="seconds")
    with store.db:
        store.db.execute("DELETE FROM opened WHERE at < ?", (limit,))
