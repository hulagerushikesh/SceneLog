# Gate log: tuning result and frozen settings

**2026-12-21, on the tuning cameras only** (G340, G328, G436; 12 clips, 1 hour).
The test cameras (G339, G336) were not used. The settings below are frozen
before the owner's count of the test clips is opened.

## What was found while building

**Passing cars were not being tracked at all.** With VisionTrack's default
settings, a car driving past close to the camera moves more than 100 pixels
between two sampled frames (5 per second). The tracker's motion check
rejected the second sighting of every new track, so these cars never became
tracks, even though the detector found them in every frame (confidence about
0.93). Turning that one check off fixed it. This probably also explains part
of the low vehicle-event recall in the week-2 research test.

To make tracker settings cheap to change, every detection is now saved per
clip, so tracking can be re-run in seconds without detecting again.

## Tuning check (builder's own count)

Counted by the builder from still pictures of the gate area at every moment
with motion near the line (a method that does not use the detector or the
tracker). Times are rough (about ±2 s), so the time check is only indicative.

| | Count |
|---|---|
| Crossings counted by hand | 24 (G340: 7, G436: 10, G328: 7) |
| Gate-log entries | 24 |
| Paired within 5 s | 23 |
| Direction right (of paired) | 23 of 23 |
| Within 3 s (of paired) | 23 of 23 |

The one unpaired case is a bus: the log put the crossing 5.6 s before the
hand mark, which was taken as the middle of a long, slow manoeuvre. Two
clips with no traffic (one at dusk) gave no false entries.

## Frozen settings

- Detector YOLOX-S at 5 frames per second, as before.
- Tracker: VisionTrack 0.6.0 defaults, except `use_mahalanobis_gating=False`.
- Gate logic (`scenelog.gate.GateConfig` defaults): reference point is the
  middle of the box's bottom edge; at least 0.6 s on each side of the line;
  15 px dead zone around the line; the crossing must be within 25% of the
  line's length past its ends; broken tracks joined across the line if the
  gap is at most 3 s and 120 px; duplicates within 2 s and 150 px merged.
- Gate lines: `selection/gates.json`, unchanged since they were drawn.

## Counting instruction (changed before any counting)

The counting page first said to press when a vehicle "fully crosses" the
line. That is vague for long vehicles, so before the owner started it was
changed to: press when **the middle of the vehicle** is on the line.

## Laptop cost on tuning

Detection took 219–313 s per 5-minute clip (most under 300 s). Tracking and
gate logic take seconds. Peak memory 0.32 GB.
