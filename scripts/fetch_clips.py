"""Fetch the video and box files for one side of the selection (batch 2 or 3).

Reads ``selection/clips.json`` and downloads, one file at a time:

* each clip's ``.r13.avi`` from the public S3 bucket ``mevadata-public-01``,
  checked against the size the bucket listing gave, into VIDEO_DIR;
* each clip's ``.geom.yml`` box file from Kitware's GitLab into GEOM_DIR,
  keeping the repository's folder layout.

Both folders must be new or empty. Only run after the owner approves the batch.

Usage::

    $HOME/miniforge3/bin/python3 -I scripts/fetch_clips.py dev VIDEO_DIR GEOM_DIR
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUCKET = "https://mevadata-public-01.s3.amazonaws.com"
API = "https://gitlab.kitware.com/api/v4/projects/meva%2Fmeva-data-repo/repository/files"
UA = {"User-Agent": "scenelog-clip-fetch/0.1"}


def download(url: str, dest: Path) -> tuple[int, str]:
    tmp = dest.with_name(dest.name + ".part")
    h, n = hashlib.sha256(), 0
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r, \
            open(tmp, "wb") as fh:
        while chunk := r.read(1 << 20):
            fh.write(chunk)
            h.update(chunk)
            n += len(chunk)
    tmp.rename(dest)
    return n, h.hexdigest()


def fresh(path: str) -> Path:
    p = Path(path).expanduser().resolve()
    if p.exists() and any(p.iterdir()):
        raise SystemExit(f"refusing: {p} is not empty")
    p.mkdir(parents=True, exist_ok=True)
    return p


def main(side: str, video_dir: str, geom_dir: str) -> int:
    sel = json.loads((ROOT / "selection/clips.json").read_text())
    entries = sel[side]
    if any(not e.get("video_key") or not e.get("geom_path") for e in entries):
        raise SystemExit("clips.json lacks video_key/geom_path for this side")
    vdir, gdir = fresh(video_dir), fresh(geom_dir)
    log = []
    for e in entries:
        key = e["video_key"]
        if not key.startswith("drops-123-r13/") or ".." in key:
            raise SystemExit(f"unexpected key {key}")
        dest = vdir / Path(key).name
        n, digest = download(f"{BUCKET}/{urllib.parse.quote(key)}", dest)
        if n != e["video_bytes"]:
            dest.unlink()
            raise SystemExit(f"size mismatch for {key}: {n} != {e['video_bytes']}")
        log.append((f"video/{dest.name}", n, digest))
        print(f"ok {dest.name} {n / 1e6:.1f} MB", flush=True)

        rel = e["geom_path"]
        if not rel.startswith("annotation/DIVA-phase-2/MEVA/kitware/") or ".." in rel:
            raise SystemExit(f"unexpected path {rel}")
        gdest = gdir / rel
        gdest.parent.mkdir(parents=True, exist_ok=True)
        n, digest = download(f"{API}/{urllib.parse.quote(rel, safe='')}/raw?ref=master", gdest)
        if n != e["geom_bytes"]:
            gdest.unlink()
            raise SystemExit(f"size mismatch for {rel}: {n} != {e['geom_bytes']}")
        log.append((f"geom/{rel}", n, digest))
        print(f"ok {gdest.name} {n / 1e6:.2f} MB", flush=True)

    with open(vdir / "manifest.tsv", "w") as fh:
        fh.write("path\tbytes\tsha256\n")
        fh.writelines(f"{p}\t{n}\t{d}\n" for p, n, d in log)
    print(f"done: {len(log)} files, {sum(n for _, n, _ in log) / 1e9:.2f} GB", flush=True)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("dev", "test"):
        print(__doc__)
        sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
