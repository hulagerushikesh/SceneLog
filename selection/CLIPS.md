# Clips chosen by the selection rule

Produced on 2026-12-20 by `scripts/select_clips.py`, applying
[the rule](../docs/DATA_SELECTION.md) once to the batch-1 labels. The full
output, with per-clip event counts, is in [clips.json](clips.json).

## What the rule found

- 456 labelled clips from 14 outdoor colour cameras; 12 cameras have at
  least 20 of the four event types (G301 and G509 do not).
- Seven camera groups, dealt test, dev, dev, test, test, dev, dev:

| Group | Events | Side | Cameras |
|---|---|---|---|
| 3-336 | 970 | test | G336, G341, G436 |
| 3-424 | 662 | dev | G340, G424 |
| 3-328 | 316 | dev | G328 |
| 3-505 | 267 | test | G505, G506 |
| G339 alone (no camera set) | 220 | test | G339 |
| 3-638 | 107 | dev | G638 |
| 3-300 | 99 | dev | G300, G639 |

## Dev: 12 clips, 1 hour, 110 labelled events

Cameras G424, G328 and G340, four clips each (one quiet clip per camera).

| Clip | Labelled events | Video | Boxes |
|---|---|---|---|
| 2018-03-07.16-55-06.17-00-06.school.G424 | 16 | 115.1 MB | 8.06 MB |
| 2018-03-11.11-20-01.11-25-01.school.G424 | 0 (quiet) | 100.0 MB | 0.03 MB |
| 2018-03-12.11-00-04.11-05-04.school.G424 | 12 | 104.3 MB | 2.17 MB |
| 2018-03-13.16-00-02.16-05-02.school.G424 | 4 | 174.5 MB | 4.20 MB |
| 2018-03-11.11-20-00.11-25-00.school.G328 | 0 (quiet) | 112.6 MB | 0.08 MB |
| 2018-03-12.10-05-01.10-10-01.school.G328 | 16 | 160.4 MB | 1.18 MB |
| 2018-03-12.10-25-01.10-30-01.school.G328 | 11 | 139.2 MB | 3.88 MB |
| 2018-03-15.15-35-01.15-40-01.school.G328 | 24 | 158.5 MB | 0.42 MB |
| 2018-03-11.16-20-08.16-25-08.bus.G340 | 4 | 140.7 MB | 1.03 MB |
| 2018-03-12.10-00-00.10-05-00.bus.G340 | 0 (quiet) | 127.7 MB | 0.34 MB |
| 2018-03-12.10-50-00.10-55-00.bus.G340 | 9 | 127.8 MB | 0.28 MB |
| 2018-03-15.15-00-04.15-05-04.bus.G340 | 14 | 135.6 MB | 0.54 MB |
| **Total** | **110** | **1.60 GB** | **22.2 MB** |

## Test: 12 clips, 1 hour, 144 labelled events (not downloaded)

Cameras G336, G436 and G339, four clips each. Their video stays unopened until
the week-2 protocol is frozen.

**Known risk, recorded before the test:** G339 has no camera set in MEVA's
table. MEVA says unassigned cameras include pan-tilt cameras in patrol mode.
If G339 turns out to move, SceneLog's fixed-camera rules may do badly on it.
That will be reported, not fixed by changing the test clips.
