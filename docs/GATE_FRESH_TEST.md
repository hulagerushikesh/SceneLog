# Gate log, fresh test after the camera-moved fix: all bars met

**2026-12-22.** Six clips never used before (batch 4), chosen by the rule
in `planning/GATE_LOG.md`:
- G339 on a day it stayed still (2 clips);
- G339 on a day it patrolled (2 clips);
- G336 (2 clips).

The builder counted crossings and marked when each camera was off its home
view, and committed that count **before** the gate log was run on these
clips. The frozen gate log, including the new pause-when-moved check, then
ran once.

## Result

| Measure | Bar | Result |
|---|---|---|
| Crossings found | 90% | **13 of 13 (100%)** ✓ |
| Log entries that are real | 90% | **13 of 13 (100%)** ✓ |
| Direction right | 95% | **13 of 13 (100%)** ✓ |
| Within 3 s | 90% | **13 of 13 (100%)** ✓ |
| No entry while the camera is off its home view | 0 | **0** ✓ |
| "Not watched" time agrees with the builder's marks | 90% | **100%** ✓ |
| Laptop speed | real time | **26 min for 30 min of video** ✓ |

Peak memory stayed about 0.3 GB.

## What the clips contained

- **G336, both clips, and G339 on the still day (one clip):** the camera was
  on its home view for the whole clip. That is 15 minutes of watched video
  with 13 crossings: 6 in, 7 out.
- **G339, the other "still day" clip:** the camera sat the whole time on a
  *different* fixed view (a bus and traffic cones). The log called the whole
  clip "not watched", which is correct.
- **G339, both patrol-day clips:** the camera cycled through other views and
  never showed the home view. The log called both clips "not watched" and
  logged nothing.

## Limits

- **The reference is the builder's count.** It was made before the log was
  run, so the log's answers could not steer it. But the same person built
  the system, and an independent count is still the stronger check.
- **Small sample:** 13 crossings in 15 watched minutes, on 2 cameras, in
  daylight.
- **No clip switched between the home view and another view partway
  through**, so a mid-clip return to the home view was not tested on fresh
  video.
- **Nothing was tested in rain, at night, or in heavy traffic** with
  vehicles queuing on the line.
