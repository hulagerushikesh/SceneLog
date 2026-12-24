"""A pretend network camera on this laptop, to test the live camera without a real one.

It answers like a camera does (RTSP, H.264 over the same connection) and plays
a video file at its own speed, over and over. It can ask for a name and
password, and it can go dead for a while, as when a cable is pulled.

The video must be plain H.264 without B-pictures, as cameras send it::

    ffmpeg -i in.avi -an -c:v h264_videotoolbox -b:v 4M -bf 0 -g 60 -f h264 cam.h264
    .venv/bin/python -I scripts/pretend_camera.py --video cam.h264 --cut-at 600 --cut-for 45
"""
from __future__ import annotations

import argparse
import base64
import json
import mmap
import re
import socketserver
import struct
import threading
import time
from pathlib import Path

PACKET = 1400


def pictures(path: Path) -> list[tuple[int, int, bool]]:
    """(start, end, can be started from) of every picture in an H.264 file."""
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        marks = [(m.start(), m.end(), data[m.end()] & 31, data[m.end() + 1] & 0x80)
                 for m in re.finditer(rb"\x00\x00\x01", data) if m.end() + 1 < len(data)]
        out, start, key, drawn = [], marks[0][0], False, False
        for at, _, kind, first in marks:
            if drawn and (kind in (6, 7, 8, 9) or (kind in (1, 5) and first)):  # a new picture begins here
                out.append((start, at, key))
                start, key, drawn = at, False, False
            if kind in (1, 5):
                drawn, key = True, key or kind == 5
        out.append((start, len(data), key))
    return out


def nals(chunk: bytes) -> list[bytes]:
    return [x.rstrip(b"\x00") for x in re.split(rb"\x00\x00\x01", chunk) if x.strip(b"\x00")]


class Camera(socketserver.ThreadingTCPServer):
    allow_reuse_address = daemon_threads = True

    def __init__(self, port: int, video: Path, fps: float = 30.0, login: str | None = None, start_at: float = 0.0):
        super().__init__(("127.0.0.1", port), Talk)
        self.video, self.fps, self.login = Path(video), fps, login
        self.pictures = pictures(self.video)
        self.began = time.time() - start_at  # the picture the camera "sees" now follows from the clock
        self.dead = threading.Event()
        with open(self.video, "rb") as f:
            head = nals(f.read(200_000))
        self.sps = next(n for n in head if n[0] & 31 == 7)
        self.pps = next(n for n in head if n[0] & 31 == 8)

    @property
    def port(self) -> int:
        return self.server_address[1]

    def handle_error(self, request, client_address):
        pass  # the other side hanging up is normal


class Talk(socketserver.StreamRequestHandler):
    def handle(self):
        cam: Camera = self.server
        while not cam.dead.is_set():
            asked = []
            while (text := self.rfile.readline().decode("latin1").strip()):
                asked.append(text)
            if not asked:
                return
            word, url = asked[0].split()[:2]
            heads = {k.lower(): v.strip() for k, _, v in (x.partition(":") for x in asked[1:])}
            say = [f"CSeq: {heads.get('cseq', '0')}"]
            body = b""
            if cam.login and word not in ("OPTIONS",):
                want = "Basic " + base64.b64encode(cam.login.encode()).decode()
                if heads.get("authorization") != want:
                    self.reply("401 Unauthorized", [*say, 'WWW-Authenticate: Basic realm="camera"'])
                    continue
            if word == "OPTIONS":
                say.append("Public: OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN")
            elif word == "DESCRIBE":
                sets = ",".join(base64.b64encode(x).decode() for x in (cam.sps, cam.pps))
                body = ("v=0\r\no=- 0 0 IN IP4 127.0.0.1\r\ns=pretend\r\nt=0 0\r\nm=video 0 RTP/AVP 96\r\n"
                        "a=rtpmap:96 H264/90000\r\n"
                        f"a=fmtp:96 packetization-mode=1;sprop-parameter-sets={sets}\r\na=control:one\r\n").encode()
                say += [f"Content-Base: {url}/", "Content-Type: application/sdp", f"Content-Length: {len(body)}"]
            elif word == "SETUP":
                if "TCP" not in heads.get("transport", ""):
                    self.reply("461 Unsupported Transport", say)
                    continue
                say += ["Transport: RTP/AVP/TCP;unicast;interleaved=0-1", "Session: 1"]
            elif word in ("PLAY", "TEARDOWN"):
                say.append("Session: 1")
            self.reply("200 OK", say, body)
            if word == "PLAY":
                return self.play()

    def reply(self, status: str, say: list[str], body: bytes = b""):
        self.wfile.write(("\r\n".join([f"RTSP/1.0 {status}", *say]) + "\r\n\r\n").encode() + body)

    def play(self):
        """Send pictures as the clock reaches them, starting from the last one a viewer can start from."""
        cam: Camera = self.server
        total, seq = len(cam.pictures), 0
        n = int((time.time() - cam.began) * cam.fps)
        while not cam.pictures[n % total][2]:
            n -= 1
        with open(cam.video, "rb") as f:
            while not cam.dead.is_set():
                wait = cam.began + n / cam.fps - time.time()
                if wait > 0:
                    time.sleep(wait)
                a, b, _ = cam.pictures[n % total]
                f.seek(a)
                stamp, out = int(n * 90000 / cam.fps) & 0xFFFFFFFF, []
                parts = [p for x in nals(f.read(b - a)) for p in self.split(x)]
                for i, p in enumerate(parts):
                    rtp = struct.pack(">BBHII", 0x80, 96 | (0x80 if i == len(parts) - 1 else 0), seq & 0xFFFF, stamp, 7) + p
                    out.append(struct.pack(">cBH", b"$", 0, len(rtp)) + rtp)
                    seq += 1
                self.wfile.write(b"".join(out))
                n += 1

    @staticmethod
    def split(nal: bytes) -> list[bytes]:
        if len(nal) <= PACKET:
            return [nal]
        first, body = nal[0], nal[1:]
        cuts = range(0, len(body), PACKET - 2)
        return [bytes([(first & 0xE0) | 28, (first & 31) | (0x80 if c == 0 else 0) | (0x40 if c == cuts[-1] else 0)])
                + body[c:c + PACKET - 2] for c in cuts]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--port", type=int, default=8554)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--login", help="name:password the camera asks for (made up, only for tests)")
    ap.add_argument("--start-at", type=float, default=0.0, help="seconds into the video at the start")
    ap.add_argument("--cut-at", type=float, nargs="*", default=[], help="seconds after the start when it goes dead")
    ap.add_argument("--cut-for", type=float, default=45.0)
    args = ap.parse_args()
    cam = Camera(args.port, Path(args.video), args.fps, args.login, args.start_at)
    t0, began = time.time(), cam.began
    threading.Thread(target=cam.serve_forever, daemon=True).start()
    print(json.dumps({"camera": f"rtsp://127.0.0.1:{cam.port}/one", "began": began,
                      "video_s": round(len(cam.pictures) / args.fps, 1)}), flush=True)
    for cut in sorted(args.cut_at):
        time.sleep(max(0.0, t0 + cut - time.time()))
        print(json.dumps({"cut": time.time()}), flush=True)
        cam.dead.set()
        cam.shutdown()
        cam.server_close()
        time.sleep(args.cut_for)
        cam = Camera(args.port, Path(args.video), args.fps, args.login)
        cam.began = began  # time went on while it was dead
        threading.Thread(target=cam.serve_forever, daemon=True).start()
        print(json.dumps({"back": time.time()}), flush=True)
    threading.Event().wait()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
