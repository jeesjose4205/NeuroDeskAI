"""One local mic owner. Only speech segments enter the Windows grammar."""
from collections import deque
from pathlib import Path
from queue import Empty, Full, Queue
import struct
import subprocess
import sys
import threading
import time
from . import ai_voice

ROOT = Path(__file__).resolve().parents[1]


def bridge():
    exe = ROOT / ("native" if getattr(sys, "frozen", False) else "build") / "JarvisBridge.exe"
    if not exe.is_file():
        raise RuntimeError("Windows speech bridge missing. Run the production build or tools.bridge.")
    return str(exe)


class Grammar:
    def __init__(self):
        self.process = subprocess.Popen([bridge()], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.answers = Queue()
        threading.Thread(target=self.read, daemon=True).start()
        try:
            if self.answers.get(timeout=10) != "READY":
                raise RuntimeError("Check the installed English Windows speech recognizer.")
        except Exception:
            self.close()
            raise

    def read(self):
        for line in self.process.stdout:
            self.answers.put(line.decode("utf8", "replace").strip())
        self.answers.put("")

    def match(self, pcm):
        chunk = pcm[:96000]
        self.process.stdin.write(struct.pack("<I", len(chunk)) + chunk)
        self.process.stdin.flush()
        reply = self.answers.get(timeout=6)
        if not reply:
            raise RuntimeError("Windows speech recognizer stopped.")
        score, phrase = reply.split(" ", 1)
        return int(score), phrase

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait(timeout=2)
        self.process.stdin.close()
        self.process.stdout.close()


class Endpoint:
    """50 ms frames with 350 ms pre-roll, adaptive noise floor and bounded capture."""
    def __init__(self, sensitivity=50, silence=800, duration=30, adaptive=True):
        self.minimum = .009 * 4 ** ((50 - sensitivity) / 50)
        self.floor = .002
        self.adaptive = adaptive
        self.end = max(6, silence // 50)
        self.limit = min(120, max(2, duration)) * 20
        self.ring = deque(maxlen=7)
        self.data = []
        self.voiced = self.quiet = 0

    def feed(self, frame, level):
        threshold = max(self.minimum, self.floor * 2.8) if self.adaptive else self.minimum
        loud = level >= threshold
        if not self.data:
            self.ring.append(frame)
            if not loud:
                self.floor = .94 * self.floor + .06 * level
                self.voiced = 0
                return
            self.voiced += 1
            if self.voiced < 2:
                return
            self.data = list(self.ring)
            self.ring.clear()
        else:
            self.data.append(frame)
            self.voiced += int(loud)
        self.quiet = 0 if loud else self.quiet + 1
        if self.quiet >= self.end or len(self.data) >= self.limit:
            result = b"".join(self.data) if self.voiced >= 4 else None
            self.data = []
            self.voiced = self.quiet = 0
            return result


def accept(mode, phrase, score, threshold):
    if mode == "standby":
        return phrase in ("hey jarvis", "combined") and score >= threshold
    return mode == "interrupt" and score >= max(85, threshold) and phrase in {
        "stop", "cancel", "enough", "be quiet", "pause", "stop speaking",
        "jarvis stop", "resume", "continue", "wait", "hey jarvis"}


class Listener:
    def __init__(self, settings, dispatch):
        self.cfg, self.post = settings, dispatch
        self.cancel = threading.Event()
        self.mode = "standby"
        self.epoch = 0
        self.worker = threading.Thread(target=self.run, daemon=True, name="Jarvis microphone")
        self.engine = None

    def switch(self, mode):
        if mode != self.mode:
            self.epoch += 1
            self.mode = mode

    def close(self):
        self.cancel.set()
        self.switch("off")
        if self.engine and self.engine.process.poll() is None:
            self.engine.process.kill()

    def run(self):
        try:
            if self.cancel.is_set():return
            self.engine = Grammar()
            for retry in range(5):
                if self.cancel.is_set():
                    return
                try:
                    self.stream()
                    return
                except (RuntimeError, Empty, BrokenPipeError):
                    raise
                except Exception:
                    self.post("retry", retry + 1)
                    if self.cancel.wait(min(15, 2 ** retry)):
                        return
            raise RuntimeError("Microphone unavailable. Reconnect it and enable wake again.")
        except Exception as error:
            if not self.cancel.is_set():
                self.post("failed", str(error) or "Windows speech engine timed out.")
        finally:
            if self.engine:
                self.engine.close()

    def stream(self):
        import audioop
        import sounddevice as sd
        cfg = self.cfg
        device = cfg.get("mic")
        frames = Queue(maxsize=80)
        def receive(data, count, timing, status):
            if not self.cancel.is_set() and self.mode in ("standby", "follow", "interrupt"):
                try:
                    frames.put_nowait((self.epoch, bytes(data)))
                except Full:
                    pass
        with ai_voice._audio:
            if self.cancel.is_set():
                return
            index = None
            if device:
                index = device[1]
                candidates = [i for i, d in enumerate(sd.query_devices())
                              if d["max_input_channels"] and d["name"] == device[0]]
                if not candidates:
                    raise OSError("Selected microphone disconnected.")
                if index not in candidates:
                    index = candidates[0]
            with sd.RawInputStream(device=index, samplerate=16000, channels=1, dtype="int16",
                                   callback=receive, blocksize=800) as source:
                self.post("ready", None)
                epoch = -1
                cooldown = 0
                while not self.cancel.is_set():
                    if not source.active:
                        raise OSError("Microphone stopped.")
                    try:
                        tag, frame = frames.get(timeout=.15)
                    except Empty:
                        continue
                    if tag != self.epoch:
                        continue
                    mode = self.mode
                    if epoch != tag:
                        epoch = tag
                        endpoint = Endpoint(cfg["sensitivity"], cfg["silence"] if mode != "interrupt" else 350,
                                            cfg["duration"] if mode != "interrupt" else 3, cfg["adaptive"])
                        active = False
                    level = audioop.rms(frame, 2) / 32768
                    if mode == "follow":
                        self.post("level", min(1, level * 12))
                    clip = endpoint.feed(frame, level)
                    if mode == "follow" and endpoint.data and not active:
                        self.post("started", tag)
                        active = True
                    if clip is None:
                        if active and not endpoint.data:
                            self.post("quiet", tag)
                            active = False
                        continue
                    phrase = ""
                    if mode != "follow":
                        if time.monotonic() < cooldown:
                            continue
                        score, phrase = self.engine.match(clip)
                        if not accept(mode, phrase, score, cfg["threshold"]):
                            continue
                        cooldown = time.monotonic() + (cfg["cooldown"] if mode == "standby" else .5)
                    if self.epoch == tag and not self.cancel.is_set():
                        self.switch("pending")
                        self.post(mode, (phrase, clip, self.epoch))
