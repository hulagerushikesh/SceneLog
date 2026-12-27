"""SceneLog: fixed-camera video in, plain-language event timeline out."""
import os
from pathlib import Path

# The library that runs the detector sends usage data to Microsoft unless this
# is set before it loads. SceneLog promises that nothing leaves the laptop.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"

# The Mac app brings its own video program (scripts/make_video_tool.py); from
# the project folder the one that comes with imageio-ffmpeg is used.
_own = Path(__file__).resolve().parents[2] / "bin/ffmpeg"
if _own.exists():
    os.environ["IMAGEIO_FFMPEG_EXE"] = str(_own)

__version__ = "0.0.1"

# The four event types SceneLog reports, keyed by their MEVA activity names.
EVENT_TYPES = (
    "vehicle_stops",
    "vehicle_starts",
    "person_enters_vehicle",
    "person_exits_vehicle",
)

EVENT_WORDS = {
    "vehicle_stops": "a vehicle stopped",
    "vehicle_starts": "a vehicle started moving",
    "person_enters_vehicle": "a person got into a vehicle",
    "person_exits_vehicle": "a person got out of a vehicle",
}
