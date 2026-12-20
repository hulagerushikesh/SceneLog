# How cameras and clips are chosen

**Written 2026-12-20, before any label file or video is downloaded.** This
rule decides which video SceneLog uses. It is applied once, mechanically, and
its output (the clip list) is committed. It is not changed after the labels
are read.

## The four event types

| SceneLog event | MEVA activity name |
|---|---|
| A vehicle stops | `vehicle_stops` |
| A vehicle starts moving | `vehicle_starts` |
| A person gets into a vehicle | `person_enters_vehicle` |
| A person gets out of a vehicle | `person_exits_vehicle` |

Across all 769 evaluation clips MEVA lists 905, 904, 416 and 438 of these.
Other activity types are ignored.

## Step 1: which cameras can be used

- Video from `drops-123-r13` only, with evaluation-level labels (the `kitware`
  label folder).
- Outdoor cameras only, as marked in `meva-camera-daily-status.txt`, and
  normal-colour cameras only (the four small infrared cameras G474, G475, G476
  and G479 are left out).
- That leaves 14 cameras with 456 labelled clips: G300, G301, G328, G336,
  G339, G340, G341, G424, G436, G505, G506, G509, G638, G639.
- A camera is **eligible** if its labelled clips hold at least **20** of the
  four event types in total.

## Step 2: split dev and test by viewpoint, not by clip

Cameras that look at the same place are grouped in a "camera set" in
`meva-clip-camera-and-time-table.txt`. Dev and test **never share a camera
set**, so the test never shows a place already seen during development.

- Sort the camera sets that contain an eligible camera by their total count of
  the four event types, highest first.
- Deal them out in the order **test, dev, dev, test, test, dev, …**, so both
  sides get a similar share of events.
- Cameras with no camera set ("skip" or no camera model) form their own
  one-camera group.
- If fewer than two groups are eligible, stop and ask the owner.

## Step 3: which clips

- On each side, use up to **3 cameras**: the eligible ones with the most of the
  four event types.
- From each camera take **4 clips**, drawn at random with the fixed seed
  `20261220`: **3 clips with at least one of the four events and 1 clip with
  none** (a quiet clip, to see false alerts). If a camera has no quiet clip,
  take a fourth busy one.
- That gives about **1 hour of dev video and 1 hour of test video** (12 clips
  each, about 1.7 GB each side).

## What is opened when

- **Week 1:** the label text for all 456 outdoor clips is read only to count
  events for steps 1–3. Dev video and its labels are then used freely.
- **Week 2:** test video is downloaded and opened **only after** the
  measurement protocol is frozen and committed. The test is run once.
- Reading event counts from test labels to choose cameras is the one look at
  the test side before the test, and it is recorded here.
