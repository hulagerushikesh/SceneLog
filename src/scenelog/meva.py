"""Read MEVA clip names and KPF label files (activities, types, geometry).

KPF is a YAML flavour: each file is a list of one-key mappings.

* ``.activities.yml``: ``{act: {act2: {<name>: 1.0}, id2: N, timespan:
  [{tsr0: [f0, f1]}], actors: [{id1: K, timespan: [...]}, ...]}}``
* ``.types.yml``: ``{types: {id1: K, cset3: {<object type>: 1.0}}}``
* ``.geom.yml``: ``{geom: {id1: K, ts0: frame, g0: "x1 y1 x2 y2", ...}}``

Frame numbers count from 0 at the start of the clip's video file.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

try:  # the C loader is ~10x faster on the 5 MB geometry files
    from yaml import CSafeLoader as _Loader
except ImportError:  # pragma: no cover
    from yaml import SafeLoader as _Loader

CLIP_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})\.(?P<start>\d{2}-\d{2}-\d{2})\."
    r"(?P<end>\d{2}-\d{2}-\d{2})\.(?P<site>[a-z]+)\.(?P<camera>G\d{3})$"
)
VEHICLE_TYPES = {"vehicle", "car", "truck", "bus", "motorcycle"}


@dataclass(frozen=True)
class Clip:
    name: str
    date: str
    start: str
    end: str
    site: str
    camera: str

    @classmethod
    def parse(cls, name: str) -> Clip:
        name = Path(name).name
        for suffix in (".r13.avi", ".avi", ".activities.yml", ".types.yml", ".geom.yml"):
            if name.endswith(suffix):
                name = name[: -len(suffix)]
                break
        m = CLIP_RE.match(name)
        if not m:
            raise ValueError(f"not a MEVA clip name: {name!r}")
        return cls(name=name, **m.groupdict())

    @property
    def start_time(self) -> dt.datetime:
        """Local wall-clock time of the clip's first frame."""
        return dt.datetime.strptime(f"{self.date} {self.start}", "%Y-%m-%d %H-%M-%S")


@dataclass
class Activity:
    activity_id: int
    name: str
    start_frame: int
    end_frame: int
    actor_ids: list[int] = field(default_factory=list)


def _load(path: str | Path) -> list:
    with open(path, encoding="utf-8") as fh:
        data = yaml.load(fh, Loader=_Loader)
    return data or []


def load_activities(path: str | Path, names: set[str] | None = None) -> list[Activity]:
    """Read activities, optionally keeping only the given activity names."""
    out = []
    for entry in _load(path):
        act = entry.get("act") if isinstance(entry, dict) else None
        if not act:
            continue
        labels = act.get("act2") or {}
        if not labels:
            continue
        name = next(iter(labels))
        if names is not None and name not in names:
            continue
        span = act["timespan"][0]["tsr0"]
        actors = [int(a["id1"]) for a in act.get("actors", [])]
        out.append(Activity(int(act["id2"]), name, int(span[0]), int(span[1]), actors))
    return out


def load_types(path: str | Path) -> dict[int, str]:
    """Map object id to its labelled type (``person``, ``vehicle``, ...)."""
    out = {}
    for entry in _load(path):
        t = entry.get("types") if isinstance(entry, dict) else None
        if not t:
            continue
        cset = t.get("cset3") or {}
        if cset:
            out[int(t["id1"])] = max(cset, key=cset.get)
    return out


def load_geometry(path: str | Path, ids: set[int] | None = None) -> dict[int, dict[int, tuple]]:
    """Map object id -> {frame: (x1, y1, x2, y2)}; optionally only some ids."""
    out: dict[int, dict[int, tuple]] = {}
    for entry in _load(path):
        g = entry.get("geom") if isinstance(entry, dict) else None
        if not g:
            continue
        oid = int(g["id1"])
        if ids is not None and oid not in ids:
            continue
        x1, y1, x2, y2 = (float(v) for v in str(g["g0"]).split())
        out.setdefault(oid, {})[int(g["ts0"])] = (x1, y1, x2, y2)
    return out


def is_vehicle(type_name: str) -> bool:
    return type_name.lower() in VEHICLE_TYPES
