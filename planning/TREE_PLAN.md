# SceneLog: the tree plan (28 December to 6 February)

**Drafted on 2026-12-28 and settled the same day by the owner:** the direction
stays as SceneLog was started. One thing at a time: **vehicles first, then
boxes.** Inventory, warehouses and the rest come later, each only when the base
is strong enough. "If we are not ready for any use case, then we'll just have to
stop." Six weeks, 35 working days of 4 to 5 hours, Sundays and 26 January off,
about 155 hours, ₹0. **The start of the work waits for the owner's yes.** It
replaces the days that were left in [the two-week plan](TWO_WEEK_PLAN.md).

## The aim, unchanged

**Nobody watches 15 hours of video. SceneLog brings the few moments that
matter,** as alerts with a picture and a short clip, and keeps a short diary of
the rest that you can search. On your own computer, for anyone.

## The steps, one at a time

| Step | Focus | Finished only when | If it misses |
|---|---|---|---|
| **1. Vehicles** | What came, what it is, when it stopped and left | 80% found and 90% right on a new test; kind 90%, colour 80% | We stay on vehicles |
| **2. Alerts** | From hours of video to a few moments | A day of video becomes a set of clips of under 3 minutes; at most 3 false alerts a day for each camera; 90% of the real ones kept | We stay on alerts |
| **3. A real place** | The same, on a real camera with vehicles, a whole day and evening | We know what works there; someone opens it a second time | We fix that first |
| **4. Boxes** | Something was left or taken; then, is it a box, and how many | 80% found, 90% right on box-sized things | Marked "early", or left out |
| **5. The next use case** | One from the list of later ones, chosen by the owner | Its own test | It waits |

The next step does not start until the one before it has passed. The dates below
move if a step needs longer.

## What the check found (28 December)

1. **The owner was right.** Ten of the seventeen branches in the last draft were
   about vehicles.
2. **Why it happened.** The detector knows 80 everyday things. People, cars,
   bags and bottles are among them. Boxes, pallets, forklifts, shelves, doors
   and fire are not. So the plan followed what it could already name.
3. **There is a way round it.** A camera that stays still can notice that
   something **was left** or **was taken away** without knowing what it is. A
   first trial was made today on a car park, without telling it what a car is:

   | | Practice day (13 March 2018) | Second day (11 March), settings unchanged |
   |---|---|---|
   | Minutes watched | 40 | 40 |
   | Known arrivals and departures found | not counted | **9 of 9**, each within 30 seconds |
   | Alerts that were a real thing left or taken | 6 of 12 (5 were people standing still) | **11 of 11** |

   This is a first look, not a test: one camera, daylight, things as big as
   cars, and Claude did the counting. A small box on a shelf is harder.
4. **Free practice video of warehouses exists:** NVIDIA's
   [Physical AI Smart Spaces](https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces),
   free to use with credit (CC BY 4.0), with people, forklifts and pallet trucks
   already marked. It is made by computer, so it can teach and check, but it
   cannot prove that SceneLog works in a real warehouse.
5. **No free, ready-made box counter was found.** Companies sell this, and none
   of the pages read gave an independent accuracy figure.

## The base (the trunk): what everything stands on

| Part of the trunk | What it does | Today | Needed |
|---|---|---|---|
| **1. See people and vehicles** | Finds and follows them | Vehicles of a fair size: 96% found. People: 82% up close, 1 in 7 far away | People 80%, camera close enough |
| **2. Notice change** *(new)* | Something was left here, or taken away. Any object | Trial today: 9 of 9 | 80% found, 90% right, indoors, box-sized |
| **3. Know the place** | You draw a line or an area: who crosses, stops, stays | Gate 13 of 13. Stops and departures 57% found, 66% right | 80% found, 90% right |
| **4. Say what it is** | "White van", "person", later "box", "forklift" | Only "vehicle" or "person" | Kind 90%, colour 80% |
| **5. Warn rarely** | One alert for one thing, few false ones | 53% of false alerts hidden, 94% of real ones kept | At most 3 false alerts a day for each camera |
| **6. Tell the story** | Diary, search, end-of-day summary | New screens on localhost | The answer in ten seconds |
| **7. Keep it private** | Stays on the computer, heads blurred, old video deleted | Built | Login again near the end |

"The best" has to be measured, not promised. Two or three free detectors are run
on the same video, and the best one that still runs on a small laptop is kept.

## Later: other alerts, kept for when the base is ready

Not worked on now. Kept so that nothing is lost.

| Alert | Where it helps | What it needs |
|---|---|---|
| Exit, gate or aisle blocked | Society, warehouse | Vehicles, or boxes, plus time |
| Something was taken, something was left | Stock room, shelf, parcel | Step 4 |
| Someone here after hours, or in a closed area | Shop, godown, office | A test on people |
| Shutter or gate left open | Shop, godown | Step 4 |
| Nobody at the counter; too many waiting | Shop, clinic | People, counted: weak today |
| Person close to a forklift | Warehouse | Forklifts must be learned |
| It did not come | Tanker, milk van, bus | Vehicles plus an expected time |
| Smoke, fire, an accident | Everywhere | Must be learned; only beside a real alarm |

## Later: the branches

A branch is a ready-made set-up on the same trunk: its own words, place to draw,
alerts and end-of-day summary.

| Branch | What the owner of the place gets | End of the day it says |
|---|---|---|
| **A. Stock room and inventory** | Who went in, what was left, what was taken, with pictures | "Door used 34 times. 12 things came in, 9 went out." |
| **B. Warehouse** | Loading bay times, clear aisles, safe floor | "6 trucks, longest 1 h 20 min. Aisle blocked 18 min." |
| **C. Shop** | Quiet nights, an attended counter, shelves that are not empty | "Counter empty twice. Busiest at 6 pm." |
| **D. Society, office, home** | Gate log, parcels, stairs kept clear | "42 vehicles in, 40 out. 1 parcel waiting." |
| **E. Did it happen?** | A clip and a time that settle an argument | the proof itself |
| **F. Vehicles** | Parking, fuel pump queue, building site trips, bus times | "17 truck trips. Longest wait 12 min." |
| **G. School pickup, farm** | Later: the school test missed twice, the farm is untried | |

**About inventory, honestly.** It grows in three steps:

1. **Something came in or went out,** with time and picture. Step 4.
2. **How many boxes.** Needs a detector taught to see boxes. Step 4.
3. **Which product, what sold most.** A camera cannot see a sale. This needs the
   billing or stock list too. After these six weeks.

Never on the tree: recognising faces, and following a person from camera to
camera. Alerts are about places and things, not about watching staff.

## One app or many?

**One app.** When you add a camera it asks "What does this camera watch?" and
you pick a branch. A branch gets **its own app** only when it passed its test, at
least three places use it every week, and it needs screens that would confuse
everyone else. The stock room is the most likely one. The trunk stays the same
underneath, so one improvement helps all.

## How a branch or alert is allowed in

1. One real person says they need it.
2. It is tested once on video not used to build it: **80% found, 90% right**, at
   least 10 real events.
3. Passed: it goes in the app. Missed: it is marked "early", or stays out.
4. If the trunk was changed for it, all earlier tests are run again.

## Week by week

| Week | Step | You can see |
|---|---|---|
| **1. 28 Dec to 2 Jan** | Vehicles: say what it is | "White van went in at 3:12", and a search for it |
| **2. 4 to 9 Jan** | Vehicles: miss less | The new test. **SceneLog 0.1** |
| **3. 11 to 16 Jan** | Alerts: only the moments that matter | "Today in 2 minutes". The LinkedIn post |
| **4. 18 to 23 Jan** | A real place | One real camera, a whole day and an evening |
| **5. 25 to 30 Jan** | Boxes: left or taken | Before and after pictures of anything put down or removed |
| **6. 1 to 6 Feb** | Boxes: is it a box, how many | A yes or no on counting. **SceneLog 0.2** |

## Day by day

Each day is about 2 hours of building, 2 of testing, and half an hour to write
down and show. Everything is tried on localhost first. A new Mac download is
built only after the owner's yes.

*Changed on 29 December 2026, with the owner's yes.* The work first planned for 29 December
to 6 January was done by 29 December: kind (92%) and colour (88%) passed their test, every
miss was [sorted by cause](../docs/STOPS_MISSES.md) and the biggest one fixed, and the
[detectors were compared](../docs/DETECTOR_FOR_STOPS.md). So the building of the alerts moves
up into the free days. The test of 8 January keeps its date and its rules, and stops and
departures are not tuned any more on the same used videos. If that test misses, they are
fixed before the alerts are trusted.

| Day | Claude | Owner |
|---|---|---|
| **Mon 28 Dec** | New screens (done, on localhost). This plan | Say yes to start |
| **Tue 29** | Search: "white van after 3" ([built](SEARCH.md)), then "longest", "last", "longer than 10 minutes" | Try it on localhost, 20 minutes |
| **Wed 30** | Fix what confused the owner. Prepare a new Mac download | Check it on localhost, then yes or no to publishing |
| **Thu 31** | "Today in 2 minutes": [built as "Watch the day"](WATCH_DAY.md), with [a team of five](TEAM.md). Results [camera by camera](../docs/BY_CAMERA.md) | Watch one day on localhost |
| **Fri 1 Jan** | Show which vehicle a clip is about; fewer repeated alerts; plainer words (all done 31 December) | |
| **Sat 2** | Prepare the new Mac download, tried on localhost (done and public 31 December) | Yes or no to publishing, then share it with 2 or 3 friends |
| **Mon 4** | A notice on the Mac when an alert comes from a live camera (built 31 December, tried on the owner's Mac with a pretend camera: shown, pressed, the clip opened) | Three 15-minute talks, if possible: society, shop, warehouse |
| **Tue 5** | A button that saves an alert's clip, to send to somebody (built 31 December, on localhost only; tried on a practice diary in a browser and in the Mac window's own code: saved, cancelled, broken off, video gone. Not yet tried: a person choosing the folder, a real live camera, sending the file) | |
| **Wed 6** | Fix what the owner and friends found. Done early, 1 January: [correcting a time by pointing at it, and when an alert went off](WATCH_DAY.md) | Second try, 20 minutes |
| **Thu 7** | Final checks; nothing about finding vehicles changes after this. The owner's own car video, if there is one: count by hand, then run once | The video, only if easy |
| **Fri 8** | The vehicle test, once, with everything frozen ([rules fixed 29 December](VEHICLE_TEST.md)) | |
| **Sat 9** | **SceneLog 0.1** | Yes to publishing |
| **Mon 11** | Check the alerts: are they right, and few enough? | |
| **Tue 12** | Demo, heads blurred. Draft the post | Change the words |
| **Wed 13** | Fix the worst of what Monday showed | **Post on LinkedIn** (any day this week) |
| **Thu 14** | The same | |
| **Fri 15** | Test the alerts once | Try it, 20 minutes |
| **Sat 16** | Sort what people wrote, fix the most common | Ask one place to lend a camera for a day |
| **Mon 18** | Read files the way shop and society recorders save them ([built 1 January](RECORDER_FILES.md), no real recorder file tried yet) | A file from a real recorder, if somebody gives one |
| **Tue 19** | Real camera: connect, a night without crashing | |
| **Wed 20** | Evening, rain and headlights: measure | |
| **Thu 21** | Fix the worst of it | |
| **Fri 22** | One whole real day, read and checked | See the diary of that day |
| **Sat 23** | What works there and what does not | Yes or no: is the base strong enough for boxes? |
| **Mon 25** | Left or taken, built properly: any object, people ignored | If easy: 15 minutes of your own room, putting boxes down and taking them away |
| **Tue 26** | Republic Day, off | |
| **Wed 27** | It joins the diary, with before and after pictures | |
| **Thu 28** | Small things, indoor light, things half hidden | |
| **Fri 29** | Test it once | |
| **Sat 30** | Write down what works and what does not | Try it, 20 minutes |
| **Mon 1 Feb** | Teach SceneLog what a box looks like | Yes or no to practice pictures |
| **Tue 2** | The same | |
| **Wed 3** | Count boxes through a door | |
| **Thu 4** | Test it once | |
| **Fri 5** | Bring the login back, simpler | Try it, 20 minutes |
| **Sat 6** | **SceneLog 0.2** | Yes to publishing; choose the next use case |

### How the alerts test is counted

For the week of 11 January. Fixed on 31 December 2026, before any test video is opened. The bars do not change: at
most 3 false alerts a day for each camera, 90% of the real ones kept, clips under 3 minutes.

> Alerts are judged one vehicle line at a time, before joining or hiding. Each one whose
> statement is untrue in the video is one false alert, even inside a joined alert. A real alert
> counts as kept only if its own picture and time show on the alert without pressing; one press
> away is reported separately and is not kept; only in the diary is lost. The number of joined
> alerts, the hours of video, and real events that raised no alert are reported beside it.

- **Made clear on 1 January 2027, before any test video is opened; the bars stay.** "Its own picture and
  time" means, without pressing: a picture of the vehicle the alert is about, and the time the
  alert went off, named as such. The time it was first seen does not count instead. Stays are
  measured from entering to leaving the area; one within 30 seconds of the limit is also listed
  as borderline. Kept out of all real events is always printed beside it. A
  [practice count](../docs/ALERTS_PRACTICE.md) the same day gave 21 of 33, a miss by this reading.
- Recordings of 30 to 70 minutes cannot support a claim about a whole day.
- **An open question for a person who works at a bay:** is "parked over 30 minutes" worth an
  alert for a vehicle that was already there?

**Sending alerts to somebody else.** First a notice on your own Mac and a clip
you can send yourself. Sending on its own, by message or email, means a picture
leaves the computer through another company, so that is a separate decision for
the owner.

**The notice on the Mac, built 31 December 2026.** The rules: one notice for each
alert as the Alerts page shows it (the same alert again within 5 minutes is not
a new one); nothing for hidden kinds, removed lines, or what went off more than
10 minutes ago; vehicles that were already there give one notice together, and
none after midnight when each had its notice the evening before. It comes when
the diary is next written, so up to about 20 seconds late, and only while
SceneLog is open and the Mac is awake. Pressing it opens the clip, or says that
the clip is ready in about a minute. Tried the same day with a pretend camera: the
owner allowed notices, the first real one shown came 22 seconds after its alert
(five others were ready after 1 to 13), and pressing it opened its clip about 10
seconds later. An alert that goes off before notices are allowed is only in
SceneLog. No real camera has been tried.

## Not in these six weeks

Every alert and branch marked "later", product names, billing, number plates,
phone app, Windows, internet accounts.

## Risks

- **Box-sized things may be too small or too hidden.** People stand in front of
  shelves, and boxes look alike. Today's trial used cars.
- **Indoor test video is rare.** The warehouse video is made by computer. Real
  proof needs a real place. Every download is asked for first.
- **From 57% to 80% is a big step** for stops and departures, and may miss. Then
  0.1 goes out as an early version, as today.
- **The dates may slip.** A step that misses its bar holds up the next one. That is
  the owner's rule, and the right one.
- **Claude does the counting for many tests,** so those are not independent.
- **The first opening on a new Mac is still hard.** Apple's paid programme
  (about 99 US dollars a year) is the only real cure. To be decided after
  friends have tried.

## What the diary looked like, and why it changed (28 December)

The owner said: "it's like a lot of frames... I'm not sure how that is
meaningful". It was not. On the main gate, 49 pictures of the same road all said
"Vehicle went in" or "Vehicle went out", on a page almost eleven screens long.

| Before | Now, on localhost |
|---|---|
| "49 events" | "23 vehicles went in and 26 went out." |
| 49 large pictures of the road | A close-up of each vehicle, in on the left and out on the right, by ten minutes |
| Everything equally important | "Worth a look" first: each kind of alert and the longest stay |
| Every passing stop listed | Stops under 30 seconds are counted, and shown with one press |
| 18 alerts to answer one by one | Two kinds of alert, one answer each |
| Almost eleven screens of scrolling | Under three |
