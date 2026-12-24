"""Pictures from a network camera (RTSP), read by ffmpeg.

One connection gives small pictures five times a second for the detector, and
at the same time puts the camera's own video, unchanged and without sound, in
short files. The laptop's clock says when a picture was taken: a camera's own
clock is often wrong.

The address often holds the camera's name and password, so it is handed to
ffmpeg through a pipe (other programs can read a command line), and ffmpeg's
own messages, which repeat it, are only turned into plain reasons.
"""
from __future__ import annotations

import csv
import re
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import numpy as np

FPS = 5.0
WAIT_S = 10  # a silent camera is given up after this
HOLD_S = 3.0  # the first pictures come in a rush; after this it is known how old they were
DRIFT_S = 3.0  # the camera's clock may run this far from the laptop's before connecting again
QUEUE_S = 6.0  # never more than this waits for the detector; older pictures are dropped
PROTOCOLS = "pipe,fd,rtsp,rtsps,rtp,udp,tcp,tls,crypto"
REASONS = [
    (r"\b401\b|\b403\b|unauthori[sz]ed|authoriz", "The camera refused the name or password"),
    (r"\b404\b|\b454\b|not found", "The camera answers, but has no picture at this address"),
    (r"refused|timed out|no route|unreachable|resolve|nodename|host is down|i/o error|input/output", "The camera does not answer"),
    (r"invalid data|matches no streams|unsupported", "What the camera sends cannot be read as video"),
]


class StreamProblem(ValueError):
    """Something the person can fix; the text never holds the address."""


def address(raw, name="", password="") -> str:
    """The full address, with the camera's name and password in it when it needs them."""
    raw, name = str(raw or "").strip(), str(name or "").strip()
    if not re.fullmatch(r"rtsps?://[!-~]+", raw, re.IGNORECASE):
        raise StreamProblem("A camera address starts with rtsp:// and has no spaces in it")
    u = urlsplit(raw)
    try:
        good = bool(u.hostname) and (u.port is None or u.port > 0)
    except ValueError:  # its text repeats part of the address
        good = False
    if not good:
        raise StreamProblem("That camera address is not complete")
    if name:
        if "@" in u.netloc:
            raise StreamProblem("Type the camera's login either in the address or in its own boxes, not both")
        u = u._replace(netloc=f"{quote(name, safe='')}:{quote(str(password or ''), safe='')}@{u.netloc}")
    return urlunsplit(u).replace("'", "%27")


def _ffmpeg(out: list[str]) -> list[str]:
    import imageio_ffmpeg

    return [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-nostats", "-loglevel", "warning", "-f", "concat", "-safe", "0",
            "-protocol_whitelist", PROTOCOLS, "-i", "pipe:0", "-map", "0:v:0", *out]


def _source(url: str) -> bytes:
    return (f"ffconcat version 1.0\nfile '{url}'\noption rtsp_transport tcp\noption timeout {WAIT_S * 1_000_000}\n").encode()


def reason(text: str) -> str:
    """ffmpeg's messages in plain words, without the address."""
    return next((say for pattern, say in REASONS if re.search(pattern, text, re.IGNORECASE)), "The camera stopped sending pictures")


def one_picture(url: str) -> np.ndarray:
    """One full-size RGB picture, to draw on."""
    import cv2

    try:
        got = subprocess.run(_ffmpeg(["-frames:v", "1", "-c:v", "png", "-f", "image2pipe", "pipe:1"]), input=_source(url),
                             capture_output=True, timeout=2 * WAIT_S + 5)
    except subprocess.TimeoutExpired:
        raise StreamProblem("The camera does not answer") from None
    img = cv2.imdecode(np.frombuffer(got.stdout, np.uint8), cv2.IMREAD_COLOR) if got.stdout else None
    if img is None:
        raise StreamProblem(reason(got.stderr.decode(errors="replace")))
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


class Connection:
    """One unbroken connection. Stream time 0 is the first picture; ``start`` is the laptop's
    time of that moment, known once ``HOLD_S`` have passed."""

    def __init__(self, url: str, small: tuple[int, int], files: Path, part_s: float):
        """``files``: where the video goes, as folder/name; parts become name-0000.mkv and so on."""
        self.small, self._list = small, files.with_name(files.name + ".csv")
        self.folder = files.parent
        self.frames = self.dropped = 0
        self.start: float | None = None
        self.ended = False
        self.newest = time.time()  # when the last picture came in
        self._early = float("inf")
        self._first: float | None = None
        self._queue: deque[tuple[float, np.ndarray]] = deque()
        self._ready = threading.Condition()
        self._told = 0
        self._lags: deque[float] = deque(maxlen=int(60 * FPS))  # how late the pictures of the last minute came
        self._words: deque[str] = deque(maxlen=20)
        w, h = small
        self._proc = subprocess.Popen(
            _ffmpeg(["-vf", f"fps={FPS:g},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
                     "-map", "0:v:0", "-c", "copy", "-f", "segment", "-segment_time", f"{part_s:g}", "-segment_format", "matroska",
                     "-reset_timestamps", "1", "-segment_list", str(self._list), "-segment_list_type", "csv",
                     str(files.with_name(files.name.replace("%", "%%") + "-%04d.mkv"))]),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self._proc.stdin.write(_source(url))
        self._proc.stdin.close()
        self._threads = [threading.Thread(target=f, daemon=True) for f in (self._read, self._listen)]
        for t in self._threads:
            t.start()

    def _read(self) -> None:
        w, h = self.small
        while len(buf := self._proc.stdout.read(w * h * 3)) == w * h * 3:
            now = time.time()
            with self._ready:
                t = self.frames / FPS
                self.frames += 1
                self.newest = now
                self._first = self._first or now
                self._early = min(self._early, now - t)  # the least delayed picture tells the time best
                if self.start is None and now - self._first >= HOLD_S:
                    self.start = self._early
                if self.start is not None:
                    self._lags.append(now - t - self.start)
                self._queue.append((t, np.frombuffer(buf, np.uint8).reshape(h, w, 3)))
                if len(self._queue) > QUEUE_S * FPS:
                    self._queue.popleft()
                    self.dropped += 1
                self._ready.notify()
        with self._ready:
            self.ended = True
            if self.start is None and self.frames:
                self.start = self._early
            self._ready.notify()

    def _listen(self) -> None:
        for line in self._proc.stderr:
            self._words.append(line.decode(errors="replace"))

    def next(self, wait_s: float) -> tuple[float, np.ndarray] | None:
        """The oldest waiting picture as (stream time, RGB), or None when there is none yet."""
        with self._ready:
            self._ready.wait_for(lambda: (self._queue and self.start is not None) or self.ended, wait_s)
            return self._queue.popleft() if self._queue and self.start is not None else None

    def drifted(self) -> bool:
        """Do the camera's clock and the laptop's disagree by now? Even the least delayed picture of
        the last minute came much too late (or too early)."""
        with self._ready:
            return len(self._lags) == self._lags.maxlen and abs(min(self._lags)) > DRIFT_S

    def parts(self) -> list[tuple[Path, float, float]]:
        """Video files finished since the last call: (file, start, end) in stream time."""
        try:
            rows = list(csv.reader(self._list.read_text().splitlines()))
        except FileNotFoundError:
            return []
        new = [r for r in rows if len(r) == 3][self._told:]
        self._told += len(new)
        return [(self.folder / name, float(a), float(b)) for name, a, b in new]

    def why(self) -> str:
        return reason("".join(self._words))

    def close(self) -> None:
        """Stop reading; the last video file is closed properly."""
        if self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self._proc.kill()
                self._proc.wait()
        for t in self._threads:
            t.join(timeout=5)
        self._list_done()

    def _list_done(self) -> None:
        self._last = self.parts()
        self._list.unlink(missing_ok=True)

    def last_parts(self) -> list[tuple[Path, float, float]]:
        """What ``close`` still finished."""
        return self._last
