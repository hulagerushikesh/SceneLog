# Live alerts: test result (2026-12-23)

Plan and target numbers: [planning/LIVE_ALERTS.md](../planning/LIVE_ALERTS.md),
written before building. Run once on camera G336, 2018-03-15, 15:30–16:00,
with the video fed in at its own speed, as a camera would send it.

## Verdict: every bar met

| Measure | Bar | Result |
|---|---|---|
| Alerts that should fire and are shown | at least 90% | **19 of 19** |
| Alerts shown that are right (same rule, within 5 s) | at least 90% | **19 of 19** |
| Time from the moment on video to the alert | 10 s or less for at least 90% | **18 of 19** (most about 2 s; one 11 s) |
| Keeps up over the half-hour | delay at the end no bigger than at the start | **yes**: 0.4 s behind at the start, 0.1 s at the end |
| Memory | under 4 GB | **0.56 GB** |
| Page at phone size, new alerts appear without reloading | yes | **yes** (checked in the browser on a trial clip) |

By rule: after hours 9 of 9, busy gate 7 of 7, red vehicle coming in 3 of 3.

## What it does

- SceneLog watches the video frame by frame and never sees a frame before
  its moment. About 2 seconds after a vehicle crosses the gate, the alert is
  on the page: time, rule, In or Out, colour guess, and a picture with heads
  blurred.
- **Why about 2 seconds:** SceneLog waits until the vehicle is clearly past
  the line, then for the 2 seconds of pictures its colour guess uses.
- The page refreshes itself every 2 seconds, puts new alerts on top with a
  highlight, beeps and vibrates on a phone, and says if it loses contact with
  SceneLog. Useful and Not useful work as on the recorded-video alerts page,
  and the choices are kept.
- It can be opened on a phone on the same Wi-Fi.

## Limits

- **One alert took 11 seconds.** For a few seconds at 15:47 SceneLog fell
  up to 8 seconds behind the video, then caught up. The laptop has little
  spare speed: detection only just keeps up with 5 frames a second.
- **Not a real camera.** A recorded file was fed at its own speed. A camera
  stream (RTSP) needs the owner's camera; it is a later step.
- **Alerts show while the page is open.** A notification on a locked phone
  needs an app or a push service, which is not built.
- **The score mostly repeats the gate log's.** The same detector, gate line,
  colour guess and rules as the recorded-video alerts (also 19 of 19). This
  test shows they still work when done live, and how fast. The reference is
  the builder's own count. One camera, daylight, public test video.
