# Does SceneLog start from a clean copy, and how long does an hour take? (2026-12-25)

D10 and done-measure 2 in [the two-week plan](../planning/TWO_WEEK_PLAN.md).
The steps a person follows are in [START.md](START.md).

## Starting from a clean copy

A ZIP of the project was opened in a new folder (with a space in its name),
with none of our own data beside it, an empty home folder, and no Homebrew
tools within reach. **There was no internet in this test:** the same packages
came from this laptop's own copies, and the detector file was put in by hand.

| Tried | Result |
|---|---|
| First double-click | says what it needs and how big it is, then asks |
| Answer "no" | nothing fetched, says so |
| Answer "yes" | set up in about 13 seconds, without the download time |
| No internet for the detector | says so in one sentence; the next start carries on |
| Stopped with Control and C half-way | next start carries on |
| A package missing, the detector cut short, or half the set-up deleted | noticed and put right |
| Two windows at once | the second waits for the first |
| Second start | open in about 1 second, no questions |
| Folder moved after set-up | still works |
| No Python on the Mac | three plain steps, and the page to get it |
| Then, in the browser: login, video, drawing, reading, diary, picture, clip | all worked |

What a clean copy lacked before today, now fixed: the start file simply
failed, the app needed `ffmpeg` from Homebrew, the detector was looked for
outside the folder, some helper packages had no fixed version, and the newest
Python (3.15) would not have worked.

### Then with the real internet

The ZIP was downloaded from the public GitHub page into another new folder,
with an empty home folder and no Homebrew tools.

| Tried | Result |
|---|---|
| First double-click, answer "yes" | downloaded about 120 MB, set up and opened in **42 seconds** |
| Detector file | the exact file expected |
| A 4-minute video through the app | the same 3 diary lines as in the first test, in 52 seconds |
| Second start | open in half a second |
| Room used | 445 MB, with that video |

**Found and fixed: a library that can send usage data.** The library that runs
the detector (ONNX Runtime, made by Microsoft) has usage reporting
[switched on by default](https://github.com/microsoft/onnxruntime/blob/main/docs/Privacy.md).
It left a device number in the home folder. The app says "Everything stays on
this laptop", so SceneLog now switches the reporting off before the library
loads, and a test checks that. In a 15-second look we saw no connection being
made, even before the fix, but that does not show that nothing was ever sent.
Microsoft's page calls the data "trace events" and does not list what is in
them.

## One hour through the app

An iPhone-style file (HEVC, 1080p, 4.5 GB, 60 minutes, start time inside) made
from 12 public clips of camera G424, added to the clean copy and read there.

| | Result | Bar |
|---|---|---|
| From "Save" to the finished diary | **16 minutes** | 25 minutes |
| Memory | 0.38 GB at most | 4 GB |
| Heat warnings | none | |

Another project was using about three of the laptop's eight cores for at least
part of the time, so it may be faster on a quiet laptop. The 11 minutes
estimated on 23 December were not reached.

**Same answers?** The hour's detections were compared with the saved ones from
the original clips, using the same places and the same steps after detection:

| Place | Original clips | The hour | The same in both |
|---|---|---|---|
| Parking bay, visits | 16 | 16 | **16** |
| 3 test lines, vehicles crossing | 66 | 70 | **66** |
| 3 test lines, people crossing | 162 | 163 | **159** |

So nothing was lost for visits and vehicles. The lines had 4 extra vehicle
crossings, 4 extra people and 3 people missing. The file was squeezed again
when it was made, which changes the picture a little; that is the likely
cause, but it was not tested on its own. "The same" means within 1 second at a
line and 3 seconds for a visit. The three test lines were placed only for this
comparison, and both sides are SceneLog's own answers, not a count by a person.

## Limits

- Only this Mac was used, with a fast connection and Python already on it. No
  other Mac and no older macOS was tried.
- Only Python 3.12 was tried. 3.13 and 3.14 are accepted because the packages
  are made for them.
- macOS may ask for "Open Anyway" when a browser downloads the ZIP. This ZIP
  was fetched without a browser, so the question did not come up. The steps are
  in the guide but were not tried here.
- The hour is made of public clips in an iPhone-like file. It is not a real
  phone recording.
