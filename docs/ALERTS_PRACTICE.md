# Alerts, a practice count (1 January 2027)

**33 of the 34 alerts were true, 1 was false, and 8 real events raised no right alert: 33 of 41
(80%), on video used for building.** By the counting rule as it was made clear the same day (below), only
**21 of the 33 true ones are kept (64%)**, because 12 do not say when they went off. One rule never goes off at all.

It prepares the alerts test of the week of 11 January and is **not** that test: the recordings were used for
building. Nothing about finding vehicles, stops or departures was changed or may be tuned from it.

## How it was counted

- A copy of a practice diary made by today's app: 3 cameras, 4 camera-days, **3.0 hours** of public test
  video from 2018 (2.5 different hours: gate and plaza share 30 minutes). "Yard" was expected, but is not in it.
- The rule is the one in [the plan](../planning/TREE_PLAN.md): one vehicle line at a time, before
  joining or hiding. An alert whose statement is untrue in the video is false.
- **Claude did the judging**, from pictures cut out of the video for every one of the 34 alerts. The
  dataset's own labels, made by people, cannot settle them: 10 of the 30 video files have none, and
  they say "a vehicle stops" but not who crossed our line or how long it stayed. They agree with two bay
  times (a stop at 11:27, a start at 16:23).
- Missed events: Claude's own December counts for 40 minutes of the gate and for the plaza; the other 20 gate
  minutes were searched now, wherever something moved at the line; the bay from pictures of the whole lot.
- The Alerts page was opened in a browser on the copy, to see what shows without pressing.

## The numbers

| | Main gate, 15 Mar | Drop-off plaza, 15 Mar | Loading bay, 13 Mar | Loading bay, 11 Mar | All |
|---|---|---|---|---|---|
| Video | 60 min | 30 min | 45 min | 45 min | 3.0 h |
| Alerts, one line at a time | 18 | 1 | 8 | 7 | **34** |
| True | 18 | 1 | 8 | 6 | **33** |
| False | 0 | 0 | 0 | 1 | **1** |
| Alerts per hour of video | 18 | 2 | 10.7 | 9.3 | 11.3 |
| Joined alerts on the page | 7 | 1 | 2 | 2 | **12** |
| Picture and a time without pressing | 18 | 1 | 8 | 7 | **34** |
| The time it went off, without pressing | 18 | 1 | 1 | 1 | **21** |
| Real events with no right alert | 7 | 0 | 0 | 1 | **8** |
| "Watch the day" film | 49 s | 56 s | 39 s | 46 s | each under 1 min |

By kind: after hours 9 of 9 true, busy gate 9 of 9, over 1 minute 1 of 1, over 30 minutes 14 of 15.

**Why not per day.** Alerts do not come evenly. 13 of the 15 bay alerts are vehicles standing there
when the video began, which happens once, not every hour. The gate was filmed at school pickup, and its
"closed" time is a pretend ten minutes. Three hours also cannot show whether false alerts stay under 3 a day.

## The false alert, and its cause

- **Two vehicles in one line (1 of 1).** Loading bay, 11 March: the alert shows a dark red car at the
  left edge "over 30 minutes". That car left after 3 minutes. A black car behind it, seen only by its
  nose, stood there, and SceneLog went on with the same line. A milder judge would call it true.
- **One true alert is at the limit.** The van of 13 March was in the bay for 30 minutes 17 seconds, which is what
  the rule measures, but stood still for 30 minutes, give or take a few seconds.

## Real events that raised no right alert: 8

- **Red vehicle coming in: 6 of 6 missed.** The gate has this rule, and the diary names all six as red. But
  the app works the alerts out before it knows the colour, so the rule can never go off. Earlier results
  (3 of 3) came from the older pages.
- **Busy gate: 1 of 10 missed** (15:03). A dark car came in hidden behind a coach and was not counted. A
  white pickup going in at 15:00 is also missing from the diary; it changes no alert.
- **Over 30 minutes: 1**, the black car above: its alert shows another car.

33 of 41 real events had a right alert (80%). The red rule was set for this gate, so it counts. The other
rules alone: 33 of 35. Neither is a result against the 90% bar. The app's screens offer neither the red rule nor
Busy gate, so 9 of the 34 alerts come from a rule nobody can switch on.

## Of little use

- **13 of 34 alerts** (12 true, 1 false) are vehicles already there when the video began, for nobody knows how long.
- **Busy gate** makes 6 of the 12 alerts on the page. It shows only the third vehicle and never says "3 vehicles
  in 2 minutes". In none of the 9 does the 10-second clip hold all three.
- **Bay and plaza pictures carry the time the vehicle was first seen**, not when the alert went off.
  For the 13 above the page never says when that was. The bay films show 1 of the 4 joined alerts.

## Three changes to try, in the alerts only

1. **Vehicles already there: one quiet diary line, not an alert.** Takes away 13 of 34, with the only false
   one, but only 2 of the 12 a person sees, because the page already joins them.
   *How it could fool us:* 12 of the 13 are true. By the test's rule they would count as lost, and only 21
   of 33 (64%) would be kept. An overstaying truck could be exactly what a bay wants to know. So ask
   the person at a bay first, and write the answer into the rule before the test.
2. **Busy gate: one alert for one busy spell, and say "3 vehicles in 2 minutes".** If a spell ends after
   5 quiet minutes (the time the page already uses for joining), 9 alerts become 5. *How it could fool
   us:* this is one gate and one hour, and a long rush would be told only once.
3. **Write on the picture when the alert went off and how long the vehicle had stayed.** 16 of 34 show
   another time now. It removes no alert. But if "its own time" in the rule means the time it went off,
   only 21 of the 33 true ones are kept today. *How it could fool us:* better words make no alert truer.

## What this does not show

- It does not show that the bars will be met: the videos are known to us, in daylight, in two places, and
  15 of the 34 alerts come from one car park and 9 from ten minutes at one gate.
- Claude judged its own work; no person checked it or was asked whether an alert *helps*. Live notices were not tried.
- An old note is wrong: the [bay result](BAY_TEST_RESULT.md) says the car at the right edge stood there the
  whole time on 11 March. The video shows it arriving at 11:27. SceneLog first wrote that; today's
  diary says "not seen arriving", which is wrong. Corrected there on 1 January.

## What was decided (1 January)

The professor (also Claude) looked at 8 of the alerts and 45 of the 49 gate crossings again and agreed with the
count. Change 1 waits for a person who works at a bay. Change 2 is dropped: what "quiet" means
alone moves the number between 2 and 5, and the missed one would vanish into another. Change 3 was built the same
day. It lifts the "kept" number without finding anything better, so it is a change of the screen, and the numbers
above are those from before it. The red rule is not cured: nobody can switch it on in the app, and red itself was not measured.
