"""Build the small video program that goes inside the Mac app.

The ready-made ffmpeg that Python's ``imageio-ffmpeg`` brings contains some
twenty other projects under the GPL, and whoever passes it on has to pass on the
source of every one of them. This builds ffmpeg by itself, without any of those,
which puts it under the LGPL: one source file, put beside the app wherever the
app is offered, is enough. H.264 clips are then written by the Mac's own encoder.

The version is the one OpenCV has inside, so that one source file serves both.

Usage (the three files come from https://ffmpeg.org/releases/ and
https://ffmpeg.org/ffmpeg-devel.asc; nothing is fetched here)::

    python3 -I scripts/make_video_tool.py ffmpeg-9.0.2.tar.xz ffmpeg-9.0.2.tar.xz.asc ffmpeg-devel.asc
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "9.0.2"
MACOS = "15.0"
SIGNER = "FCF986EA15E6E293A5644F10B4322F04D67658D8"  # FFmpeg's release key, as printed on ffmpeg.org/download.html
OPTIONS = ("--disable-autodetect", "--disable-doc", "--disable-debug", "--disable-ffplay", "--disable-ffprobe", "--disable-indevs",
           "--enable-indev=lavfi", "--disable-outdevs", "--enable-pthreads", "--enable-zlib", "--enable-bzlib",
           "--enable-videotoolbox", "--enable-securetransport", "--cc=/usr/bin/clang",
           f"--extra-cflags=-mmacosx-version-min={MACOS}", f"--extra-ldflags=-mmacosx-version-min={MACOS}")


def signed_by_ffmpeg(source: Path, signature: Path, key: Path, work: Path) -> bool:
    home = work / "keys"
    home.mkdir(mode=0o700)
    gpg = ["gpg", "--homedir", str(home), "--batch", "--no-autostart"]
    subprocess.run([*gpg, "--import", str(key)], check=True, capture_output=True)
    said = subprocess.run([*gpg, "--status-fd", "1", "--verify", str(signature), str(source)], capture_output=True, text=True)
    return said.returncode == 0 and any(line.startswith("[GNUPG:] VALIDSIG") and SIGNER in line for line in said.stdout.splitlines())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("signature", type=Path)
    ap.add_argument("key", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "dist/video-tool")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="scenelog-ffmpeg-") as tmp:
        work = Path(tmp)
        if not signed_by_ffmpeg(args.source, args.signature, args.key, work):
            raise SystemExit("This is not the file the FFmpeg project signed. Nothing was built.")
        with tarfile.open(args.source) as t:
            t.extractall(work, filter="data")
        code = work / f"ffmpeg-{VERSION}"
        log = work / "log.txt"
        with log.open("w") as out:
            for cmd in (["./configure", *OPTIONS], ["make", "-j6", "ffmpeg"]):
                if subprocess.run(cmd, cwd=code, stdout=out, stderr=subprocess.STDOUT).returncode:
                    print("\n".join(log.read_text(errors="replace").splitlines()[-30:]))
                    raise SystemExit("Building stopped here.")
        args.out.mkdir(parents=True, exist_ok=True)
        shutil.copy2(code / "ffmpeg", args.out / "ffmpeg")
        shutil.copy2(code / "COPYING.LGPLv2.1", args.out / "COPYING.LGPLv2.1")
        shutil.copy2(args.source, args.out / args.source.name)
    said = subprocess.run([args.out / "ffmpeg", "-hide_banner", "-L"], capture_output=True, text=True)
    if "Lesser General Public" not in said.stdout + said.stderr:
        raise SystemExit("The program that was built is not under the LGPL.")
    print(f"{args.out / 'ffmpeg'}  {(args.out / 'ffmpeg').stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
