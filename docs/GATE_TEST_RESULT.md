# Gate log test: first scoring, and why it cannot be trusted yet

**2026-12-21.** The frozen gate log ran once on the 4 test clips (cameras
G339 and G336, 20 minutes). It was scored once against the owner's count with
the pairing rule fixed beforehand.

## The score as frozen

| | Owner's marks | Log entries | Paired |
|---|---|---|---|
| G339, 11-00-07 | 5 | 5 | 0 |
| G339, 16-10-01 | 1 | 2 | 0 |
| G336, 15-05-00 | 0 | 2 | 0 |
| G336, 15-10-00 | 0 | 3 | 0 |
| **Total** | **6** | **12** | **0** |

On paper, every measure is 0%. This number stays in the record.

## Why the count itself looks wrong

The builder then looked at still pictures (2 s before to 2 s after) at every
log entry and every owner mark:

- **At all 10 log entries on G339 (first clip) and G336, a vehicle is
  clearly driving across the red line**, in the direction the log says.
- **At the owner's 5 marks on the first G339 clip, no vehicle is at the line**;
  at two of them only a person is walking nearby.
- **Both G336 clips were marked "watched" with no crossings**, about a minute
  apart, while the stills show 5 cars crossing.
- **Camera G339 moves**: in its second test clip the view pans and zooms
  (the risk recorded in week 1 for this camera), so a fixed gate line does
  not mean the same place for the whole clip. Its 2 log entries and the
  owner's 1 mark there are not reliable either way.

The builder checking its own system is not independent, so this does not
turn the result into a pass. It means the reference count failed, and the
test has no valid answer yet.

## What happens next (owner's decision)

A fair way to settle it: a **blind review**. Every moment that anyone
flagged is shown to the owner in random order, without saying where it came
from: the log's 12 entries, the owner's 6 marks, and every moment with motion
at the gate (to catch crossings both missed). For each one, the owner
answers "vehicle crossed In", "vehicle crossed Out", or "no vehicle crossed".
Those answers become the reference, and the log is scored with the same
frozen pairing rule.
