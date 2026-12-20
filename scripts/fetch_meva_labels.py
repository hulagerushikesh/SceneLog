"""Fetch MEVA label text for the outdoor colour-camera clips (download batch 1A).

Downloads, one file at a time, from Kitware's annotation repository
(gitlab.kitware.com/meva/meva-data-repo, branch master, CC BY 4.0):

* the index files used to pick clips (clip list, indoor/outdoor camera list,
  camera-set table, activity names, activity definitions PDF), and
* ``<clip>.activities.yml`` and ``<clip>.types.yml`` for every evaluation-level
  clip from an outdoor, normal-colour camera.

Box files (``.geom.yml``, ~5 MB each) are NOT fetched here; they come with the
chosen clips in batch 2.

Usage (run isolated, it reads downloaded data)::

    $HOME/miniforge3/bin/python3 -I scripts/fetch_meva_labels.py OUT_DIR

OUT_DIR must be new or empty. Writes ``manifest.tsv`` (path, bytes, sha256).
Standard library only.
"""
from __future__ import annotations

import hashlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/files"
REF = "master"
KITWARE = "annotation/DIVA-phase-2/MEVA/kitware"
INDEX_FILES = [
    f"{KITWARE}/list-of-annotated-meva-clips.txt",
    f"{KITWARE}/status.csv",
    "metadata/meva-camera-daily-status.txt",
    "metadata/meva-clip-camera-and-time-table.txt",
    "documents/activity-names.txt",
    "documents/MEVA-Annotation-Definitions.pdf",
]
# The four small infrared cameras; everything else outdoor is normal colour.
IR_CAMERAS = {"G474", "G475", "G476", "G479"}
CLIP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\.\d{2}-\d{2}-\d{2}\.\d{2}-\d{2}-\d{2}\.[a-z]+\.G\d{3}$")
PAUSE_S = 0.15
USER_AGENT = "scenelog-label-fetch/0.1"


def fetch(repo_path: str) -> bytes | None:
    """Return the raw bytes of one repository file, or None if it is absent."""
    url = f"{API}/{urllib.parse.quote(repo_path, safe='')}/raw?ref={REF}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if attempt == 2:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2.0 * (attempt + 1))
    return None


def outdoor_colour_clips(clip_list: str, camera_status: str) -> list[str]:
    outdoor: dict[str, set[str]] = {}
    for line in camera_status.split()[1:]:
        camera, _date, int_ext = line.split("|")
        outdoor.setdefault(camera, set()).add(int_ext)
    keep = {c for c, v in outdoor.items() if v == {"ext"}} - IR_CAMERAS
    clips = []
    for line in clip_list.splitlines():
        name = line.strip()
        if CLIP_RE.match(name) and name.rsplit(".", 1)[1] in keep:
            clips.append(name)
    return sorted(clips)


def hour_folders(clip: str) -> list[str]:
    """Candidate hour folders: the repo files clips by end hour, sometimes start."""
    _date, start, end, _site, _cam = clip.split(".")
    end_h, start_h = int(end[:2]), int(start[:2])
    order = [end_h, start_h, end_h + 1]
    return [f"{h:02d}" for h in dict.fromkeys(order)]


def main(out_dir: str) -> int:
    out = Path(out_dir).expanduser().resolve()
    if out.exists() and any(out.iterdir()):
        print(f"refusing: {out} is not empty", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    manifest: list[tuple[str, int, str]] = []

    def save(rel: str, data: bytes) -> None:
        dest = (out / rel).resolve()
        if out not in dest.parents:
            raise ValueError(f"unsafe path {rel!r}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        manifest.append((rel, len(data), hashlib.sha256(data).hexdigest()))

    index: dict[str, bytes] = {}
    for rel in INDEX_FILES:
        data = fetch(rel)
        if data is None:
            print(f"missing index file {rel}", file=sys.stderr)
            return 1
        index[rel] = data
        save(rel, data)
        time.sleep(PAUSE_S)

    clips = outdoor_colour_clips(
        index[f"{KITWARE}/list-of-annotated-meva-clips.txt"].decode(),
        index["metadata/meva-camera-daily-status.txt"].decode(),
    )
    print(f"{len(clips)} outdoor colour-camera clips")
    missing = []
    for n, clip in enumerate(clips, 1):
        date = clip[:10]
        found = False
        for hour in hour_folders(clip):
            base = f"{KITWARE}/{date}/{hour}/{clip}"
            act = fetch(f"{base}.activities.yml")
            time.sleep(PAUSE_S)
            if act is None:
                continue
            types = fetch(f"{base}.types.yml")
            time.sleep(PAUSE_S)
            if types is None:
                break
            save(f"{base}.activities.yml", act)
            save(f"{base}.types.yml", types)
            found = True
            break
        if not found:
            missing.append(clip)
        if n % 50 == 0:
            print(f"  {n}/{len(clips)} clips")

    with open(out / "manifest.tsv", "w") as fh:
        fh.write("path\tbytes\tsha256\n")
        for rel, size, digest in manifest:
            fh.write(f"{rel}\t{size}\t{digest}\n")
    total = sum(size for _, size, _ in manifest)
    print(f"saved {len(manifest)} files, {total / 1e6:.1f} MB; missing clips: {len(missing)}")
    for clip in missing:
        print(f"  missing {clip}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
