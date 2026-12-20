# SceneLog: the three-week plan

**Written 2026-12-20. Approved by the owner on 2026-12-20.** SceneLog is a
working name and can change.

## In one sentence

SceneLog turns fixed-camera video into a timeline of events in plain words,
such as "14:02, a white van stopped at the gate". It runs on an ordinary
laptop and is measured honestly against human labels.

## Why this project

- **It broadens the owner's profile.** VisionTrack shows tracking on traffic
  cameras, a narrow niche. SceneLog shows *video understanding*: detection,
  tracking, events and a vision-language model working together. Robotics,
  retail, security and video-analytics companies all hire for this.
- **It reuses what already exists.** VisionTrack (`visiontrack-mot` 0.6.0 on
  PyPI) does the tracking. SceneLog is its first real user.
- **It follows the market.** Video-language models are a small but fast-growing
  category, and analysts are pushing them onto the device. A main buyer
  complaint is false alerts. SceneLog's central question is exactly that:
  can a small model on the laptop cut false alerts without losing real events?
- **It costs ₹0.** Everything runs on the MacBook. No cloud, no paid API.

## How it works

1. **Find and follow.** A small detector finds people and vehicles. VisionTrack
   follows each one over time.
2. **Spot candidate events.** Simple rules on the tracks suggest events, such
   as a vehicle stopping or starting, or a person getting into or out of a
   vehicle.
3. **Look and describe.** For each candidate only, a small vision-language model
   looks at a few frames. It confirms or rejects the event and writes one line
   (vehicle type, colour, what happened). The model sleeps the rest of the
   time, which keeps the laptop cool.
4. **Show the timeline.** A simple local web page lists events with a thumbnail,
   a time and a sentence, and can be searched ("when did a van stop?").

## The research question (frozen before the test)

> Does a small on-device vision-language check cut false event alerts,
> compared with track rules alone, without losing more than a small, fixed
> share of real events?

As with VisionTrack, the rules, the dev/test split and the pass/fail line are
written down **before** the test video is opened. A "no" is a valid result
and is reported the same way.

**Measures:**
- Event precision and recall against human labels, within a time window
  fixed in advance.
- Description accuracy: the owner checks a random sample of 30 descriptions
  against the video, using a fixed checklist.
- Speed: laptop seconds per minute of video, and peak memory.

## Data

**First choice: MEVA** (Kitware and IARPA). Fixed ground cameras, people and
vehicles, 37 labelled activity types, released under **CC BY 4.0**.
- Before any download: confirm the current terms and the download route on
  mevadata.org. Then ask the owner, giving file names, source and size.
- Use a small slice only: a few cameras and about 1–2 hours of video. Dev
  and test are split **by camera**, so the test cameras are never seen
  during development.
- People appear in the video. Blur faces in anything published (demo video,
  screenshots, post).

**Backup: VIRAT**, on the same site. Its terms were not found yet, so it is not
used unless they are confirmed.

## Models (chosen in week 1 on dev clips only)

Candidates, all with 4-bit versions that fit an 8 GB Mac:
- **Moondream 2** (about 1.9B), the lightest.
- **SmolVLM2** (2.2B or smaller), built with video in mind.
- **Qwen3-VL 2B** (Apache-2.0). It replaced Qwen2.5-VL 3B on 2026-12-20,
  with the owner's yes, because Qwen2.5-VL 3B's licence does not allow
  commercial use.

Pick one by rules fixed in advance: peak memory well under 4 GB, a speed
limit, and accuracy on 20 labelled dev events. The detector is a small model
run at about 5 frames per second. The large YOLOX-X detector from VisionTrack
is too slow on this laptop at about 1 second per frame.

## Three weeks

| Week | Dates | Goal | Done when |
|---|---|---|---|
| 1 | 21–27 Dec | Pipeline works on dev clips | Video in, event list out; model chosen; dataset terms recorded |
| 2 | 28 Dec – 3 Jan | Honest measurement | Protocol frozen, test run once, result written up (pass or fail) |
| 3 | 4–10 Jan | Show it | Searchable timeline page, 60-second demo video, public repo (owner's yes), LinkedIn post drafted |

Week 3 also prepares the career side: a resume line, a short project page,
and a list of 10 roles or freelance listings that match. The owner creates any
accounts and sends any applications.

**Kept separate:** VisionTrack's paper work (31 December record, early
January endorsement, follow-ups) continues in its own session and does not
compete for time.

## Laptop rules

- One heavy job at a time: run detection and tracking first, then the model.
- Peak memory well under 4 GB.
- Runs of 40 minutes at most, with 5-minute rests. No job left running at
  the end of a session.
- Downloaded data goes in its own folder, never in git. Only code, counts and
  scores are published.

## What this will and won't give

- **Will:** a working open-source demo, an honest measured result, a public
  post, and a broader portfolio for computer-vision roles.
- **Won't, in three weeks:** income. Money comes later, from a job change or
  freelance work that this project helps you win. A product test (talking to
  3 small businesses about "what happened while I was away") is optional in
  week 3.

## Owner decisions

1. Approve this plan (or change it).
2. Approve the MEVA download once terms, files and size are listed.
3. Approve making the repo public in week 3.
4. Post the LinkedIn update yourself.
