"""Fetch the detector and the new labelled clips listed in selection/fresh_clips.json (batch 8 in docs/DOWNLOADS.md).

One file at a time, resuming where a broken connection stopped, each checked
against the listed size (and checksum, for the detector). Only after the
owner's yes.

Usage::

    $HOME/miniforge3/bin/python3 -I scripts/fetch_fresh.py detector DATA_DIR
    $HOME/miniforge3/bin/python3 -I scripts/fetch_fresh.py clips DATA_DIR
"""
from __future__ import annotations

import json
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from fetch_clips import API, BUCKET  # noqa: E402
from fetch_stay import resume_download  # noqa: E402


def wanted(what: str) -> list[tuple[str, str, int, str | None]]:
    """(address, where it goes, size, checksum if known)"""
    d = json.loads((ROOT / "selection/fresh_clips.json").read_text())
    if what == "detector":
        m = d["detector"]
        return [(m["url"], f"models/detector/{m['file']}", m["bytes"], m["sha256"])]
    out = []
    for e in d["test"] + d["closed"]:
        out.append((f"{BUCKET}/{e['video_key']}", f"meva-video-fresh/{Path(e['video_key']).name}", e["video_bytes"], None))
        out.append((f"{API}/{urllib.parse.quote(e['geom_path'], safe='')}/raw?ref=master",
                    f"meva-geom-fresh/{e['geom_path']}", e["geom_bytes"], None))
    return out


def main(what: str, data_dir: str) -> int:
    data, log = Path(data_dir).expanduser().resolve(), []
    for url, where, size, checksum in wanted(what):
        dest = data / where
        dest.parent.mkdir(parents=True, exist_ok=True)
        n, digest = resume_download(url, dest)
        if n != size or (checksum and digest != checksum):
            dest.unlink()
            raise SystemExit(f"not the file expected: {where}")
        log.append(f"{where}\t{n}\t{digest}")
        print(f"ok {dest.name} {n / 1e6:.1f} MB", flush=True)
    if what == "clips":
        (data / "meva-video-fresh/manifest.tsv").write_text("path\tbytes\tsha256\n" + "\n".join(log) + "\n")
    else:
        with open(data / "models/manifest.tsv", "a") as fh:
            fh.write(log[0].removeprefix("models/") + "\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("detector", "clips"):
        print(__doc__)
        sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
