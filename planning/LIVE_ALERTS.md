# Fifth step: live alerts

**Started 2026-12-23 at the owner's "yes start live alerts". Status: plan and
target numbers written before building. Tested once on 2026-12-23: every bar
met, 19 of 19 alerts, most about 2 seconds after the moment
([test result](../docs/LIVE_ALERTS_RESULT.md)).** This is the shop or petrol-pump row
of [REAL_WORLD.md](REAL_WORLD.md): the alerts in
[GATE_ALERTS.md](GATE_ALERTS.md) work on recorded video; here they must
arrive while things happen.

## The job, in one line

SceneLog watches the camera as it plays, and within seconds of a vehicle
crossing the gate an alert (time, rule, In or Out, colour, a picture with
faces blurred) appears on a page that can be opened on a phone on the same
Wi-Fi. Useful and Not useful work as on the recorded-video alerts page.

## How it is tested without a camera

The recorded video is fed in **at its own speed**, one frame at a time, as a
camera would send it: SceneLog never sees a frame before its moment comes.
If SceneLog falls behind, it falls behind, as it would live. Nothing is
changed in the gate line, the gate log, the colour guess or the alert rules:
they are the ones already tested.

## Data: nothing new (₹0)

The same camera G336, 2018-03-15. Trial runs while building: 14:50–15:20
only. The test: **15:30–16:00, run once**, scored against the same expected
alerts as before (the alert rules applied to the builder's reference count,
so not independent).

## What "works" means (fixed now)

| Measure | Must reach |
|---|---|
| Alerts that should fire and are shown | at least **90%** |
| Alerts shown that are right (same rule, within 5 s) | at least **90%** |
| Time from the moment on video to the alert on the page | **10 seconds or less** for at least 90% of alerts |
| Keeps up: delay at the end of the half-hour no bigger than at the start (within 10 s) | yes |
| Memory | under 4 GB |
| Page works at phone size, and new alerts appear without reloading | yes, checked in the browser at phone size |

**Limits, known now.** No real camera: a camera stream (RTSP) needs the
owner's camera, later. Alerts show while the page is open; a notification on
a locked phone needs an app or a push service, not built. The page is only
reachable on the home network. The reference is the builder's own count.

## Steps

1. (done) Write this plan and the numbers.
2. (done) Build the live runner (detect, track, gate log, colour and alerts as each
   frame arrives) and the phone page, with tests.
3. (done) Trial on 14:50–15:20 only.
4. (done) Run the test once on 15:30–16:00, score, record.
