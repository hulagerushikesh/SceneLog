"""SceneLog: fixed-camera video in, plain-language event timeline out."""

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
