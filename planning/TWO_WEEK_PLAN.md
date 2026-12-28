# SceneLog: the two-week product plan (24 December to 6 January)

**Drafted and approved by the owner on 2026-12-23 ("Approve the plan"), with
small warehouses as the first customer.** 12 working days
of about 5 hours, Sundays off, 7–10 January spare, LinkedIn in the week of
11–15 January. Cost: ₹0.

## Where we are (updated 2026-12-28)

- **First words from the owner on the app (27 December):** hard to use, did not
  feel like an application, and hard to install. All three were rebuilt the same
  day: a real Mac window, one question at a time when adding a video, and one
  file to download with everything inside ([how to start](../docs/START.md)).
  The owner downloaded it, tried it on their Mac the same day and did not get
  stuck. **Two wishes before friends get it, both built the same evening:** no
  login for now (it comes back near the end), and better screens: light and
  dark, a strip that shows the whole day, pictures first, and an example video
  to try. Nobody new has used them yet. Their own test video will show
  their own car coming and going, so that no strangers are filmed.
- **Gate 1: yes.** The faster chip gives the same answers with no heat warning
  ([result](../docs/FAST_CHIP_RESULT.md)).
- **Built early:** D1 to D7, so the app already goes from video to diary,
  alerts and daily report.
- **D8 built (the login is switched off for now):** logins, a list of who opened what, auto-delete, blurred heads
  and a wall notice ([what it does and where it stops](../docs/PRIVACY.md)).
- **R2, first answer:** an enlarged look follows far more small people (49%
  against 1%), but no way passed the rule fixed beforehand, so today's way
  stays ([result](../docs/EXTRA_SPEED_RESULT.md)).
- **R2, second and last zoom check:** "not enough evidence" by its rule (15
  small people, 20 needed), and each was followed in 2.3 pieces where 1.6 is
  allowed. The enlarged look stays off
  ([result](../docs/SECOND_ZOOM_RESULT.md)).
- **D9 built and tested:** two hours on a pretend live camera with one cut, no
  crash, at most 4.5 seconds behind (10 allowed), same vehicles as the usual
  reading. No real camera has been tried
  ([result](../docs/LIVE_CAMERA_RESULT.md)).
- **D10 done:** a clean copy from GitHub set itself up over the internet in 42
  seconds, and one hour of video took 16 minutes (25 allowed). Usage reporting
  in the detector's library was found and switched off
  ([result](../docs/CLEAN_START_RESULT.md), [guide](../docs/START.md)).
- **Downloaded on 25 December:** the newer detector and the 11 new test clips,
  1.91 GB ([the list](../docs/DOWNLOADS.md)). Three clips stay
  unopened for the alerts work (R4).
- **R2 finished, Gate 2 closed early:** the newer detector follows far more
  small people (17% against 1%) but missed one of its six conditions by a
  single track, so today's detector stays and is frozen
  ([result](../docs/NEW_DETECTOR_RESULT.md)). It is the first thing to try
  after 0.1.
- **R3, arrival and leaving: a miss.** On 8 new clips 57% of the labelled
  stops and departures were found (80% needed) and 66% of the logged ones were
  real (90% needed). The app's way until then found 12% on the same clips
  ([result](../docs/ARRIVAL_TEST_RESULT.md)).
- **After the test:** the most common mistake, a parked car "moving" when
  another passes in front, is fixed, and the app now logs arrivals and
  departures the new way. On the same clips, now used, 76% of the logged ones
  are real. That is not a test; the owner's video is
  ([details](../docs/ARRIVAL_TEST_RESULT.md#after-the-test-the-fix-and-the-app)).
- **R3, school pickup retest: a miss.** 20% of the labelled moments were found
  and 47% of the logged ones were real (70% needed for both). It stays out of
  version 0.1 and is parked until a camera looks at the side where the car
  doors open ([result](../docs/PICKUP_TEST_RESULT.md)). R3 is finished.
- **R4, alerts that learn from clicks: both bars met, but not by the clicks.**
  On the 3 closed clips 53% of the false alerts were hidden (50% needed) and
  94% of the real ones kept (90% needed). Without any click it was 61% and 94%.
  What it learned is about people at cars, which the app does not alert on, so
  the app gets a hide button for a manager instead, and the learning waits for
  real clicks ([result](../docs/ALERT_LEARNING_RESULT.md)).
- **Practice run of the owner's try done:** the app works from an empty copy to
  a finished diary, and 11 confusing or broken things were fixed. A wrongly
  drawn area is now put right in seconds
  ([what was found, and the owner's 20 minutes](../docs/PRACTICE_RUN.md)).
- **Left:** R5 and R6, both waiting for the owner's own video. The freed days go to testing, not to more features.
- **The new version is public and opens on the owner's Mac (28 December).** The
  first try only bounced: macOS's security check for unknown apps had got stuck
  before SceneLog started. A restart cleared it.
- **From now on, localhost first** (the owner's wish, 28 December). Every change
  is tried in the browser on this Mac, with a diary of its own, before a new
  Mac download is built.

### The days that are left

Proposed on 28 December; the owner has not said yes yet.

| When | Claude | Owner |
|---|---|---|
| Mon 28 to Wed 30 Dec | Go through every screen on localhost as a new person would, mistakes included, and fix what trips them | Share the download with two or three friends, and note where they stop |
| Thu 31 Dec | Have the fixes ready on localhost | Try it there alone, 20 minutes |
| Fri 1 Jan | Gate 3: write down who the first customer is | Three 15-minute talks done: warehouse, society, shop |
| Sat 2 to Tue 5 Jan | Fix what friends and the owner found. R5 and R6, if the video has come | An hour of video of their own car coming and going, when it suits them |
| Wed 6 Jan | Build the new Mac download, only after the owner's yes: SceneLog 0.1, or a list of what is missing | Second try, 20 minutes |
| 7 to 10 Jan | Spare days, then the demo and a draft post | |
| 11 to 15 Jan | | LinkedIn |

## 1. The plan in one minute

- **Today SceneLog is a set of tested parts that only run from typed
  commands.** Nobody but us can use it. That is the biggest gap.
- **In two weeks it becomes one small app, SceneLog 0.1:** add a video or
  camera, draw your bay or gate on a picture, and get a diary, alerts and a
  daily report. No commands.
- **First customer: a small warehouse or transport yard** that writes truck
  times in a register by hand. The other four jobs stay, on the same app.
- **Two tracks run side by side every day.** The researcher makes the answers
  more right. The developer makes them usable.
- **Three things only the owner can do:** the car-park video, three short
  conversations with real people, and two 20-minute tries of the app.

## 2. What the research found (2026-12-23)

| Finding | How sure | What it changes |
|---|---|---|
| **This laptop's graphics chip runs our detector about 6 times faster** than the way we use now (18 against 103 thousandths of a second per picture), with the same answers | Measured here today, but on 40 pictures only. Not checked for heat or over an hour | Speed was the reason school pickup was parked and live alerts had no room to spare. This is day 1 |
| **Indian rivals charge about ₹2,000–8,000 per camera per month** (Staqu); a loading-bay box is listed at ₹2.75 lakh | One rival's founder in an interview [1]; one shop listing, seen in search only [2] | There is a paid market. A laptop tool with no monthly fee is a real difference |
| **No dock rival we read publishes how accurate its arrival times are** | Three vendor pages and one interview read [1][3][4][5] | Our published tests, including the failures, are something they do not show |
| **Waiting trucks cost money:** 6–10 hours waiting per trip, ₹500–1,000 an hour | A vendor's claim with no source named [4]. Treat as a hint | Ask real people before using these numbers anywhere |
| **The free rival, Frigate,** runs locally and is strong. The pages we read describe no log of visits (arrived, left, stayed), and no learning from "not useful" | Four of its help pages read, not all [6] | Do not build a camera recorder. Build the diary it lacks |
| **Society gates are already well served:** MyGate and NoBrokerHood read number plates | Search summaries only [7][8] | Keep the gate log as a feature, not as the first customer |
| **Too many false alerts is a real complaint:** 93% of 152 medium and large firms in England that use video analytics | A survey by a security company, search summary only [9] | Backs the aim. It says nothing about small Indian shops |
| **India's privacy law:** the main duties start on **13 May 2027** | A law firm's summary [10], not the law itself | Privacy tools (who looked, auto-delete, blurring) are a selling point, and the owner's identity background fits |
| **Children's data needs a parent's checked consent** | Same summary [10] | School pickup stays research only. No product promise |
| **Ready-made number-plate readers do not list Indian plates**; a research model got 75.6% of characters right | Tool pages [11][12] and one paper [13] | A one-day check, not a promise |
| **More labelled video exists that we have never opened:** 11 clips with 86 vehicle stops, 84 starts and 105 get-ins and get-outs | Counted today from labels already on the laptop | An independent test that does not wait for the owner's video |

**What desk research cannot tell us:** whether a real small warehouse wants
this. Nobody has been asked yet. That is why the conversations matter most.

## 3. The product decision

**The promise:** *"The vehicle register that writes itself, from the camera
you already have. The video never leaves your building."*

**Why a warehouse first.** The need is a plain question with money on it
("when did the truck come and go?"). Rivals sell this per camera per month.
Societies already have MyGate. Shops have cheap camera apps. This choice is
**a judgement, not proven**, and gate 3 below can change it.

**How the owner's five jobs fit. None is dropped:**

| Job | Role in 0.1 | Today |
|---|---|---|
| Warehouse: truck arrived and left | **Lead job** | 2 of 2 visits right, too few to prove it |
| Apartment or society gate log | Included, same app | 13 of 13 on a fresh test |
| Shop or petrol pump: fewer, real alerts | Included, and the main research bet | 19 of 19, but "Not useful" only hides exact look-alikes |
| Insurance or dispute: search | Built into every diary | 10 of 10 |
| School pickup | **Research only**, one retest | 3 of 14 |

**In 0.1:** cameras, drawing a place, diary, search with video clip, alerts,
daily report, fixing a wrong entry, privacy controls, one-click start.

**Not in 0.1:** faces, telling who a person is, inventory, a cloud service, a
phone app, alerts on a locked phone, night video, many cameras at once.

## 4. What "done" means on 6 January

Fixed now, before any work starts.

| # | Measure | Must reach |
|---|---|---|
| 1 | The owner goes from a video file to a correct diary, with no commands and no help | 10 minutes of the owner's time or less |
| 2 | One hour of video is processed, with the same answers as before | 25 minutes or less (about 45 today) |
| 3 | Vehicles stopping and leaving in a drawn area, against **independent labels** | 80% found, 90% of entries real |
| 4 | Owner's car-park video | 80% of visits found, 90% real, with at least 6 complete visits |
| 5 | Alerts learn from 20 "useful / not useful" clicks | hide 50% of false ones, keep 90% of real ones |
| 6 | School pickup retest | 70% found, 70% real, or it stays out |
| 7 | Two hours on a pretend live camera, with one cut in the connection | no crash, never more than 10 seconds behind |
| 8 | Memory | under 4 GB |

A miss is written down as a miss. No bar moves after a test is opened.

## 5. Researcher's track (about 24 hours)

| Question | How it is answered | Stop rule |
|---|---|---|
| **R1. Is the faster chip safe to use?** | 40 minutes non-stop, watching heat, memory and speed; every old test run again. VisionTrack is fixed to the slower way, so SceneLog calls the detector itself; VisionTrack is not touched | Any answer changes and cannot be explained: stay with today's way |
| **R2. What should the extra speed buy?** | On old tuning video only: enlarged sections, more pictures per second, or a newer free detector (RF-DETR small, Apache-2.0 [14]). Scored by how big people are in the picture | Pick one. If none is clearly better, keep today's detector and use the speed for shorter waits |
| **R3. Are arrival and leaving times right on video we have never seen?** | 8 of the 11 new labelled clips, area drawn first, run once. School pickup is retested on the same clips | Pickup misses its bar: parked until there is a closer camera |
| **R4. Can SceneLog learn which alerts to hide?** | Replay old alerts, where labels say real or false, as if a person clicked. Simple methods first: place, time, size, length of stay. Tested once on the 3 clips kept unopened | Loses more than 10% of real alerts: ship today's simple mute instead |
| **R5. Can plates tie a truck's In to its Out?** | One day only: how big must a plate be to read, on the owner's own video | Not readable at normal bay distance: written down, dropped from the plan |
| **R6. Does it work on a real phone video?** | The car-park hour: count first, run once | Fewer than 6 complete visits: "not enough evidence", whatever the score |

**Honest limits set in advance.** One of the two cameras in R3 (G436) was
used in earlier tests, so the clips are new but the view is not. Video for R2
has been used before, so R2 proves nothing by itself; it only picks.

## 6. Developer's track (about 30 hours)

| Piece | Done means |
|---|---|
| **D1. Safety net** | One command replays every past test and stops if any answer changes. Built before anything else is touched |
| **D2. One memory for everything** | All events, corrections and clicks kept in one file on the laptop. Today clicks live only in one browser |
| **D3. The app** | One address on the laptop with Cameras, Diary, Alerts and Report. It replaces today's separate pages |
| **D4. Set-up by drawing** | Add a video, see a still, draw a bay or gate with the mouse, name it, press Start |
| **D5. Running** | Progress, pause, carry on after a stop, automatic rests |
| **D6. Diary you can trust** | Every line opens its clip. "Fix this" corrects a time and marks it as corrected by a person. "Not seen" stays visible |
| **D7. Daily report** | One page and one spreadsheet: vehicles, arrived, left, stayed, longest waits |
| **D8. Privacy and access** | A login, a list of who opened what, auto-delete after a chosen number of days, heads blurred by default, a ready notice for the wall |
| **D9. Live camera** | Reads a network camera stream, reconnects after a cut. Tested on a pretend camera on the laptop |
| **D10. One-click start** | Works from a clean copy, following only the written steps |

## 7. Day by day

About 2 hours of research, 2½ of building, and ½ hour to record and show.
Only one heavy job runs at a time, with rests.

| Day | Researcher | Developer | End of day |
|---|---|---|---|
| **1. Thu 24 Dec** | R1: speed, heat, same answers | D1: safety net | **Gate 1:** use the faster chip, yes or no |
| **2. Fri 25** | R2: how much is missed, by size | D2: one memory | Past logs are in it |
| **3. Sat 26** | R2: enlarged sections, more pictures | D3: app with Diary and search | First screen to look at |
| **4. Mon 28** | R2: newer detector | D4: set-up by drawing | **Gate 2:** detector chosen and frozen |
| **5. Tue 29** | R3: rules and areas fixed, clips fetched | D5: running from the app | A video goes in with no commands |
| **6. Wed 30** | R3: arrival and leaving test, once | D6: open clip, fix an entry | Independent score for the lead job |
| **7. Thu 31** | R3: school pickup retest, once | D7: daily report | **Owner tries the app, 20 minutes** |
| **8. Fri 1 Jan** | R4: learning from clicks, old video | Fix what the owner stumbled on | **Gate 3:** first customer confirmed or changed |
| **9. Sat 2** | R4: test, once | Alerts use it; D8 begins | Fewer false alerts, or an honest no |
| **10. Mon 4** | R5: plates, one day only | D8: privacy; D9 begins | Latest day for the car-park video |
| **11. Tue 5** | R6: car-park video, once | D9: live camera, two hours | Real phone result |
| **12. Wed 6** | Scorecard for all five jobs | D10: clean start; **owner's second try** | **SceneLog 0.1**, or a list of what is missing |
| **7–10 Jan** | Spare: late video, failed bars | Spare: fixes, then demo and post draft | Nothing new starts here |
| **11–15 Jan** | | | Owner posts on LinkedIn |

**Why these hours are believable.** So far a whole job, from plan to recorded
result, has taken from about 10 minutes to 3½ hours, and the long ones were
mostly the laptop working through video. So the hours above are set by test
runs, checking and the owner's tries. If building goes faster, the time goes
to deeper testing, not to more features.

**If we fall behind,** cut in this order: R5 plates, D9 live camera, school
pickup retest. Never cut the safety net, the drawing screen or the owner's
tries.

## 8. What the owner needs to do

| When | What | Time |
|---|---|---|
| Now | Say yes to this plan and to warehouses first | 5 min |
| Mon 28 Dec | Say yes or no to one download: 11 clips from the same free source, about 1.75 GB, plus their label boxes and one detector file. Exact names and sizes come with the request | 2 min |
| By Fri 1 Jan | Three 15-minute conversations: someone at a warehouse or transport office, a society guard or manager, a shop or pump owner | 45 min |
| Thu 31 Dec, Wed 6 Jan | Try the app alone and say where you got stuck | 20 min each |
| By Mon 4 Jan | About an hour of car-park video with cars coming and going | 1 hour |

**Questions for the conversations.** Ask about what they did, not whether they
like the idea:

1. How do you note when a vehicle comes and goes today? Can I see it?
2. When did you last argue with someone about a time? What happened?
3. When did you last search old camera video? How long did it take?
4. Does your camera app send alerts? Are they still switched on?
5. What do you pay now for cameras, guards or an app?
6. Who else would have to say yes before you used something new?

Do not record names or numbers. Notes are kept out of the public repository.

## 9. The three decision points

1. **24 Dec, faster chip.** Same answers and no overheating: use it. If not,
   R2 shrinks and school pickup is not retested.
2. **28 Dec, detector.** Frozen after this day. No swaps before the tests.
3. **1 Jan, first customer.** If the warehouse person has no trouble with
   truck times and the shop owner has switched off alerts, **shop alerts
   become the lead**. The app is the same; only the first screen and the demo
   change. If no conversations happen, warehouse stays, and we say plainly it
   is a guess.

## 10. Risks

- **The car-park video does not come.** The independent clips still test
  stopping and leaving, but not whole visits, and not a phone.
- **Good on public video, poor on a real yard.** All video so far is daylight,
  from one American site. Night, rain and trucks parked close together are
  untested, and this plan does not fix that.
- **Privacy rules.** This is a reading of summaries, not legal advice. The
  rules also ask for some records to be kept for a year, which may not sit
  well with deleting early. A lawyer must check before any business uses it.
- **Too much for two weeks.** The cutting order above is agreed in advance.

## 11. Sources

Read on 2026-12-23 unless marked "search summary only".

1. [Staqu interview, Electronics For You](https://www.electronicsforu.com/electronics-startups/traditional-cctv-cameras-turning-into-intelligent-eyes)
2. [Loading-bay monitor listing, IndiaMART](https://m.indiamart.com/proddetail/trakr-loading-bay-monitoring-system-2854403123630.html?pos=3) (search summary only)
3. [Agrex warehouse guide](https://www.agrexai.com/warehouse-video-analytics-guide-india-2026/) (vendor)
4. [Intugine on truck waiting](https://library.intugine.com/detention-demurrage-logistics-india) (vendor)
5. [FreightFox on gate records](https://www.freightfox.ai/blog/digital-gate-management-truck-waiting-time) (vendor)
6. Frigate help pages: [hardware](https://docs.frigate.video/frigate/hardware/), [zones](https://docs.frigate.video/configuration/zones/), [review](https://docs.frigate.video/configuration/review/), [plates](https://docs.frigate.video/configuration/license_plate_recognition/)
7. [MyGate number-plate feature](https://mygate.com/blog/feature-in-focus/automatic-number-plate-recognition/) (search summary only)
8. [NoBrokerHood number-plate cameras](https://www.nobrokerhood.com/blog/anpr-camera-for-gated-community/) (search summary only)
9. [False-alert survey, Security Matters](https://securitymattersmagazine.com/majority-of-firms-running-cctv-systems-report-excess-false-alarms) (search summary only)
10. [AZB & Partners on the data-protection rules](https://www.azbpartners.com/bank/update-indias-digital-personal-data-protection-framework-comes-into-effect/) (law firm)
11. [fast-alpr](https://github.com/ankandrew/fast-alpr) (MIT)
12. [fast-plate-ocr](https://github.com/ankandrew/fast-plate-ocr) (MIT)
13. [Indian Licence Plate Dataset in the wild](https://arxiv.org/abs/2111.06054)
14. [RF-DETR](https://github.com/roboflow/rf-detr) (small model: Apache-2.0)
