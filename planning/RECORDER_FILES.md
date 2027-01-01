# Reading the files shop and society recorders save

**Built on 1 January 2027, on localhost only** (planned for 18 January). The owner had given the
[team](TEAM.md) three hours to finish whole features without asking in between. The public Mac download
does not have it yet.

**No file from a real recorder has been tried.** The test files were made on this Mac in the layouts that
recorders are known to use. The first real one may still show something new.

## What works now

| | Before | Now |
|---|---|---|
| Files named .dav, .ts, .mpg, .asf | Refused because of the name | Read, H.264 and H.265 |
| Day and time | Only from the file's general tag | From the phone's own tag, then the recorder's clock, then the file's name, then the general tag. The page says which |
| Several files | One at a time, four steps each | Chosen together, drawn on once, read oldest first |
| A vehicle parked over two files | Two lines, and it could alert twice | One line, one stay, one alert |
| A file cut off while copying | The diary said all of it was watched | The diary stops where the video stops, and says so |
| A file with a broken clock | Hours of a frozen picture counted as watched | Refused, in plain words |
| A video whose picture rate changes | Clips could show a moment up to 13 seconds off | Within about 0.1 second |

## The rules

- Files of one camera and one drawing are joined when the gap between them is at most **10 seconds**
  (recorders cut between files within a second or two; in a longer one another vehicle could take the spot).
  After a longer gap the diary has two lines, and nothing claims that it is the same vehicle.
- A day ends at midnight, as for a live camera. A vehicle parked over midnight is two lines.
- One file by itself gives exactly the diary it gave before.
- Corrections, answers and removed lines stay with their vehicle when another file is added.
- Files filmed at the same time are refused as one camera, and so are hours that were already read.
- A copied video that nothing uses can be deleted in the app.
- How vehicles are found was not touched. Before and after, 424 pictures asked for on 4 used
  videos, and the 800 that follow them, were the same byte for byte. The test of 8 January keeps its rules.

## Left out, and known

- Raw .h264 and .h265 streams do not say how long they last, so no time can be put to them. The app says
  so and asks for MP4 or AVI. Locked or encrypted exports cannot be read.
- Recordings made only on movement: a .ts or .mpg with jumps of more than 5 seconds is refused as broken.
- A time in a name that is written day first is not guessed.
- A small picture is accepted with a warning that far vehicles can be missed. How many was not measured.
- Each file brings its own view of the place, so a camera that was turned between two files is not noticed.
- A new drawing takes about 30 seconds for each file. Most of it is loading the detector for nothing.
  To be cured after 8 January, because that code is frozen until then.
- The time promised for several short files is too short: three files of 90 seconds were promised in 1 minute and
  took about two and a half.
- Files read before this was built are joined only when they are read again.
