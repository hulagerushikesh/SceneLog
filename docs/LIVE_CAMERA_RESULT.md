# Live camera: two-hour test result (2026-12-24)

The bar was fixed in [the two-week plan](../planning/TWO_WEEK_PLAN.md) before
the live camera was built: two hours on a pretend camera, with one cut in the
connection, no crash, and never more than 10 seconds behind.

## Verdict: met

| Measure | Bar | Result |
|---|---|---|
| Two hours without a crash | none | **none** (it went on for another hour, also without one) |
| Furthest behind the camera | 10 s | **4.5 s**, just after the cut; at most 3.2 s before it; 0.1 s on average |
| Comes back after a cut | by itself | **yes**: the camera was dead for 50 s, and 67 s of the diary are missing |
| Pictures skipped | no bar | **0** |
| Memory | under 4 GB | **0.34 GB** |

The camera was a program on the same laptop that sends a 45-minute film
(nine public clips of one place, camera G336) again and again, with a made-up
name and password. "Behind" was noted every 5 seconds.

## Is the live diary the same as reading the film the usual way?

The same film was read once as a normal video, and both diaries were compared
for the two hours, leaving out the cut.

| | Usual reading | Live | The same |
|---|---|---|---|
| Vehicles through the main gate (within 3 s) | 104 | 104 | **104** |
| Vehicle stays in the plaza (within 10 s) | 9 | 9 | **9** |
| People over the footpath line (within 3 s) | 140 | 147 | **121** |

**The footpath differs, and not because it is live.** SceneLog looks at five
pictures a second, and which five depends on the moment it starts. The film
was watched four times, and those four times agree with each other no better:
between 39 and 48 of about 52 crossings. The one time that began in step with
the usual reading gave the same 51 of 51. So one footpath crossing in about
seven depends on chance. The people there are small and some linger on the
line. The total is steadier (51 to 53 each time). Use the footpath count as a
rough count, not as proof that one person passed at one moment.

## What went wrong in the extra hour

The test was left running, and the laptop's lid was closed at 17:08 for about
six minutes. **A closed lid stops the watching.** SceneLog went on by itself
when the lid was opened, and the report shows most of that time as not
watched. It also showed three mistakes, now corrected and each covered by a
test:

- one piece of video was listed twice;
- time without pictures, while the connection itself went on, was counted as
  watched. The report now says "pictures missing" for it;
- the people found before such a gap were not kept with the video, so the head
  blurring had to rely on its second search alone.

While correcting these, one more was found: a camera that came back within two
seconds would have stopped the watching with an error.

After the corrections, a short watch that was frozen for 14 seconds listed its
video once and gave the missing time in the diary. **The two hours were not
run again** after them.

## Limits

- **No real camera has been tried.** Real ones differ in how they connect,
  drop and keep time.
- **One camera at a time, one place, daylight.** Two hours is not a night or a
  week.
- **The camera ran on the same laptop,** so Wi-Fi trouble was not tested,
  except as a full cut.
- **The comparison shows that live and usual reading agree,** not that either
  is right. How right they are is in the other test results.
- **Keep the lid open and the charger in.**
