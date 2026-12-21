"""Video in, event list out: the three stages joined together.

1. ``tracking.track_clip``: detect and follow people and vehicles.
2. ``events.propose``: track rules suggest candidate events.
3. ``vlm.Server.ask`` (optional): the vision-language model confirms or
   rejects each candidate and writes one line.

Stages 1 and 3 never run at the same time (one heavy job at a time).
"""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from . import EVENT_WORDS
from .events import Candidate, RuleConfig, propose
from .tracking import TrackingResult, track_clip


@dataclass
class Event:
    clip: str
    kind: str
    time_s: float
    clock: str  # wall-clock time, HH:MM:SS, when the clip name gives it
    vehicle_track_id: int
    person_track_id: int | None
    vehicle_box: tuple
    person_box: tuple | None
    vlm_verdict: bool | None = None
    vlm_description: str = ""
    vlm_seconds: float | None = None
    vlm_raw: str = ""

    @property
    def sentence(self) -> str:
        text = f"{self.clock}, {EVENT_WORDS[self.kind]}"
        if self.vlm_description:
            text += f": {self.vlm_description.rstrip('.')}"
        return text + "."


def clip_start(video: str) -> dt.datetime | None:
    from .meva import Clip

    try:
        return Clip.parse(video).start_time
    except ValueError:
        return None


def to_events(video: str, cands: list[Candidate]) -> list[Event]:
    start = clip_start(video)
    out = []
    for c in cands:
        if start is not None:
            clock = (start + dt.timedelta(seconds=c.time_s)).strftime("%H:%M:%S")
        else:
            m, s = divmod(int(c.time_s), 60)
            clock = f"+{m:02d}:{s:02d}"
        out.append(Event(Path(video).name, c.kind, round(c.time_s, 2), clock,
                         c.vehicle_track_id, c.person_track_id,
                         c.vehicle_box, c.person_box))
    return out


def run_rules(
    video: str, detector: str, sample_fps: float = 5.0, cfg: RuleConfig | None = None,
    max_seconds: float | None = None,
) -> tuple[TrackingResult, list[Candidate]]:
    result = track_clip(video, detector, sample_fps=sample_fps, max_seconds=max_seconds)
    length = result.frames / sample_fps
    cands = propose(result.tracks, (result.info.width, result.info.height), length, cfg)
    return result, cands


def check_with_vlm(video: str, events: list[Event], server, frame_wh: tuple[int, int],
                   variant=None) -> None:
    """Fill in each event's verdict and description; ``server`` is a running vlm.Server."""
    from .crops import event_stills
    from .vlm import VARIANTS

    v = variant or VARIANTS["A"]
    for e in events:
        stills = event_stills(video, e.time_s, frame_wh, e.vehicle_box, e.person_box, v.offsets_s)
        ans = server.ask(stills, e.kind, v)
        e.vlm_verdict, e.vlm_description, e.vlm_seconds = ans.verdict, ans.description, round(ans.seconds, 2)
        e.vlm_raw = ans.raw


def write_outputs(out_dir: Path, events: list[Event], summary: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "events.json").write_text(json.dumps(
        {"summary": summary, "events": [asdict(e) | {"sentence": e.sentence} for e in events]},
        indent=2,
    ))
    lines = [f"# Events in {summary.get('clip', '')}", ""]
    for e in events:
        mark = "" if e.vlm_verdict is None else (" (confirmed)" if e.vlm_verdict else " (rejected)")
        lines.append(f"- {e.sentence}{mark}")
    if not events:
        lines.append("- No events found.")
    (out_dir / "events.md").write_text("\n".join(lines) + "\n")
