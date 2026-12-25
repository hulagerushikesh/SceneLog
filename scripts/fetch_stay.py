"""Fetch the time-stayed clips (batch 5) listed in selection/stay_blocks.json.

Only the clips not already on the laptop (those with a ``video_key``). One
file at a time from the public S3 bucket, each checked against the size the
listing gave, into a new or empty folder, with a checksum manifest. Approved
by the owner on 2026-12-22 (9 clips, 2.14 GB, ₹0).

Usage::

    $HOME/miniforge3/bin/python3 -I scripts/fetch_stay.py VIDEO_DIR [BLOCKS_FILE]

Also fetches the loading-bay clips (selection/bay_blocks.json), approved by the
owner on 2026-12-22 (16 clips, 2.39 GB, ₹0; two more were already local),
and the second loading-bay test (selection/bay_blocks2.json), approved by the
owner on 2026-12-22 (11 clips, 1.24 GB, ₹0).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from fetch_clips import BUCKET, fresh  # noqa: E402


def resume_download(url: str, dest: Path) -> tuple[int, str]:
    """curl with retries that picks up a broken download where it stopped."""
    tmp = dest.with_name(dest.name + ".part")
    if not dest.exists():
        for attempt in range(30):  # a stalled or broken connection resumes from where it stopped
            r = subprocess.run(["curl", "-sS", "--fail", "-L", "--proto-redir", "=https", "-C", "-", "--speed-limit", "20000",
                                "--speed-time", "45", "--connect-timeout", "20", "-o", str(tmp), url])
            if r.returncode == 0:
                break
            time.sleep(10)
        else:
            raise SystemExit(f"could not download {url}")
        tmp.rename(dest)
    h = hashlib.sha256()
    with open(dest, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return dest.stat().st_size, h.hexdigest()


def main(video_dir: str, blocks_file: str = "selection/stay_blocks.json") -> int:
    blocks = json.loads((ROOT / blocks_file).read_text())
    clips = [e for b in ("tune", "test") for e in blocks[b]["clips"] if "video_key" in e]
    names = {Path(e["video_key"]).name for e in clips}
    p = Path(video_dir).expanduser().resolve()
    # a re-run may continue in this batch's own folder, holding only this batch's files
    if p.exists() and all(f.name.removesuffix(".part") in names for f in p.iterdir()):
        out = p
    else:
        out = fresh(video_dir)
    log = []
    for e in clips:
        dest = out / Path(e["video_key"]).name
        n, digest = resume_download(f"{BUCKET}/{e['video_key']}", dest)
        if n != e["video_bytes"]:
            dest.unlink()
            raise SystemExit(f"size mismatch for {e['video_key']}: {n} != {e['video_bytes']}")
        log.append((dest.name, n, digest))
        print(f"ok {dest.name} {n / 1e6:.1f} MB", flush=True)
    with open(out / "manifest.tsv", "w") as fh:
        fh.write("file\tbytes\tsha256\n")
        fh.writelines(f"{p}\t{n}\t{d}\n" for p, n, d in log)
    print(f"done: {len(log)} files, {sum(n for _, n, _ in log) / 1e9:.2f} GB", flush=True)
    return 0


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
