"""Get SceneLog ready on this Mac, the first time only, then open it.

``SceneLog.command`` runs this on every double-click. When everything is in
place it opens the app at once and uses no internet. Otherwise it says what is
missing and how big it is, asks, and fetches it: Python packages into
``.venv`` and the detector file into ``models``, both inside this folder.
Stopping half-way is safe; the next double-click carries on.

Standard library only: it runs before anything is installed.
"""
from __future__ import annotations

import fcntl
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.files import DETECTOR, detector_file, is_detector  # noqa: E402

PACKAGES = ROOT / "requirements.txt"
DETECTOR_URL = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx"
PYTHONS = ((3, 12), (3, 14))  # oldest and newest the packages are made for
MACOS = 15
ROOM_GB = 2
TRY_IMPORTS = "import cv2, imageio_ffmpeg, numpy, onnxruntime, PIL, visiontrack, yaml"
HAVE = """
import sys
from importlib.metadata import PackageNotFoundError, version
for want in sys.argv[1:]:
    name, _, v = want.partition("==")
    try:
        ok = version(name) == v
    except PackageNotFoundError:
        ok = False
    if not ok:
        print(want)
"""


class Stop(Exception):
    """Something the person has to do first; the text is shown as it is."""


def wanted(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


def unfit(system: str, machine: str, macos: str, python: tuple[int, int], free_gb: float) -> str | None:
    """Why this computer cannot run SceneLog, or None."""
    if system != "Darwin" or machine != "arm64":
        return "SceneLog 0.1 needs a Mac with an Apple chip (M1 or newer)."
    if int(macos.split(".")[0] or 0) < MACOS:
        return f"SceneLog needs macOS {MACOS} or newer. This Mac has {macos}. Update it in System Settings, General, Software Update."
    if not PYTHONS[0] <= python <= PYTHONS[1]:
        return (f"SceneLog needs Python {PYTHONS[0][0]}.{PYTHONS[0][1]} to {PYTHONS[1][0]}.{PYTHONS[1][1]}, "
                f"and was opened with {python[0]}.{python[1]}. The guide in docs/START.md says which one to get.")
    if free_gb < ROOM_GB:
        return f"There is only {free_gb:.1f} GB free on this Mac. SceneLog needs {ROOM_GB} GB to set itself up."
    return None


def missing_packages(python: Path, want: list[str]) -> list[str]:
    """What is not there in the exact version, asked of SceneLog's own Python."""
    if not python.exists():
        return want
    r = subprocess.run([str(python), "-I", "-c", HAVE, *want], capture_output=True, text=True)
    return r.stdout.split() if r.returncode == 0 else want


def install(python: Path, want: list[str]) -> None:
    works = python.exists() and subprocess.run([str(python), "-I", "-m", "pip", "--version"], capture_output=True).returncode == 0
    if not works:  # not there, half made, or the Python it was made from is gone
        base = getattr(sys, "_base_executable", None) or sys.executable
        subprocess.run([base, "-I", "-m", "venv", "--clear", str(python.parents[1])], check=True)
    # ready-made packages only: nothing is built, so nothing else has to be on the Mac
    r = subprocess.run([str(python), "-I", "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir", "--only-binary", ":all:",
                        "--progress-bar", "on", *want])
    if r.returncode != 0:
        raise Stop("The packages could not be fetched. Check the internet connection, then double-click SceneLog again.")
    print("Checking that they work (the first time takes up to a minute)...", flush=True)
    if subprocess.run([str(python), "-I", "-c", TRY_IMPORTS]).returncode != 0:
        raise Stop("The packages were fetched but do not work on this Mac. The lines above say why.")


def fetch_detector(to: Path, url: str = DETECTOR_URL) -> None:
    """With the Mac's own downloader: Python from python.org does not know the web's certificates at first."""
    to.parent.mkdir(parents=True, exist_ok=True)
    part = to.with_name(to.name + ".part")
    r = subprocess.run(["/usr/bin/curl", "--fail", "--location", "--proto-redir", "=https", "--progress-bar",
                        "--connect-timeout", "30", "--output", str(part), url])
    if r.returncode != 0:
        part.unlink(missing_ok=True)
        raise Stop("The detector file could not be fetched. Check the internet connection, then double-click SceneLog again.")
    if not is_detector(part):
        part.unlink(missing_ok=True)
        raise Stop("The detector file that arrived is not the one SceneLog was tested with, so it was thrown away. "
                   "Double-click SceneLog to try again.")
    os.replace(part, to)


def agreed(packages: bool, detector: bool) -> bool:
    print("\nWelcome to SceneLog. It needs these once, all free:\n")
    if packages:
        print("  - Python packages, about 85 MB, from pypi.org")
    if detector:
        print("  - the file that finds people and vehicles, 36 MB, from github.com")
    print("\nThey go inside this folder and nowhere else. After that SceneLog works without internet,\n"
          "and your videos never leave this Mac.\n")
    try:
        return input("Fetch them now? Type y and press Return: ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def get_ready(python: Path) -> None:
    with open(PACKAGES) as lock:  # a second double-click waits for the first
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("SceneLog is already being set up in another window. Waiting for it...", flush=True)
            fcntl.flock(lock, fcntl.LOCK_EX)
        want = wanted(lock.read())
        lacking = missing_packages(python, want)
        need_detector = not is_detector(detector_file(ROOT))
        if not lacking and not need_detector:
            return
        why = unfit(platform.system(), platform.machine(), platform.mac_ver()[0], sys.version_info[:2],
                    shutil.disk_usage(ROOT).free / 1e9)
        if why:
            raise Stop(why)
        if not agreed(bool(lacking), need_detector):
            raise Stop("Nothing was fetched. Double-click SceneLog when you are ready.")
        if lacking:
            install(python, want)
        if need_detector:
            fetch_detector(ROOT / DETECTOR)
        print("\nSceneLog is ready.\n", flush=True)


def main() -> int:
    python = ROOT / ".venv/bin/python"
    try:
        get_ready(python)
    except Stop as e:
        print(f"\n{e}")
        return 1
    except KeyboardInterrupt:
        print("\nStopped. Double-click SceneLog to carry on.")
        return 1
    os.execv(python, [str(python), "-I", str(ROOT / "scripts/app.py"), "--open", *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
