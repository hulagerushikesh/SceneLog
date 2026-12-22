# Gate alerts: test result (2026-12-22)

Plan, rules and target numbers: [planning/GATE_ALERTS.md](../planning/GATE_ALERTS.md),
written before building. Rules: [selection/gate_alert_rules.json](../selection/gate_alert_rules.json).

## Verdict: every bar met

| Measure | Bar | Result |
|---|---|---|
| Alerts that should fire and are shown (test half-hour) | at least 90% | **19 of 19** |
| Alerts shown that are right | at least 90% | **19 of 19** |
| "Not useful" hides alerts like it and nothing else | yes | **yes**: 3 alerts hidden, the other 21 kept; Undo brings them back |
| Choices kept after closing and reopening the page | yes | **yes** |
| Fewer alerts than crossings | counted | **24 alerts from 49 crossings** over the hour (19 from 27 on the test half-hour) |
| Building the alerts | under 1 minute | **well under 1 second** (once the search page is built) |

By rule, on the test half-hour: after hours **9 of 9**, busy gate **7 of 7**,
red vehicle coming in **3 of 3**.

## What it does

- A separate page next to the search page, with a link between the two.
- Each alert shows the time, which rule fired, In or Out, the colour guess,
  a picture and a Play button for the 10-second clip.
- **Not useful: fewer like this** hides that alert and every alert with the
  same rule, colour and direction. A "Muted" line lists what is hidden, with
  Undo. **Useful** marks an alert. Both choices are kept in the browser.

## Limits

- **The score mostly repeats the gate log's score.** The alerts are simple
  rules on top of the log and the colour guess, and on this half-hour both
  were right for every vehicle. So 19 of 19 shows the rules are applied
  correctly. It does not show anything new about seeing vehicles.
- **Busy-gate alerts are frequent here** (7 in half an hour), because school
  pickup traffic often brings 3 cars within 2 minutes. On a real site, the
  owner would set the number, or mute them with "Not useful".
- **The closing time is pretend** (15:50–16:00), because the test video ends
  at 16:00.
- **Not live.** Alerts are worked out from recorded video when the page is
  built. A live version needs the camera stream and a way to send the alert
  (for example, to a phone). That is not built.
- **"Fewer like this" is a simple mute, not learning.** It does not guess
  what else you would find useless.
- The reference is the builder's own count. One camera, daylight, public test
  video.
