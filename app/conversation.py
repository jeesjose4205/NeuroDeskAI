"""Qt-thread session owner. Audio workers only post data, never perform actions."""
from collections import deque
from enum import StrEnum
import re
import time
from uuid import uuid4

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from . import ai_voice, listener
from .utilities import SENSITIVE


class State(StrEnum):
    DISABLED = "disabled"
    STANDBY = "standby"
    WAKE_DETECTED = "wake detected"
    LISTENING = "listening"
    TRANSCRIBING = "transcribing"
    UNDERSTANDING = "understanding"
    THINKING = "thinking"
    EXECUTING = "executing"
    WAITING_FOR_INPUT = "waiting for input"
    WAITING_FOR_CONFIRMATION = "waiting for confirmation"
    SPEAKING = "speaking"
    FOLLOW_UP_LISTENING = "follow up listening"
    PAUSED = "paused"
    CANCELLED = "cancelled"
    ERROR = "error"
    COMPLETED = "completed"
    MUTED = "muted"


def spoken(text, full=False):
    text = re.sub(r"(?s)\x60\x60\x60.*?(?:\x60\x60\x60|$)", " Code is available on screen. ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+|[*#_~\x60>|]", " ", text)
    for pattern, value in [(r"\bVS Code\b", "Visual Studio Code"), (r"\bGitHub\b", "Git Hub"),
                           (r"\bFastAPI\b", "Fast A P I"), (r"\bRAM\b", "ram")]:
        text = re.sub(pattern, value, text, flags=re.I)
    text = " ".join(text.split())
    if len(text) > 380 and not full:
        head = re.split(r"(?<=[.!?])\s+", text, maxsplit=2)
        brief = " ".join(head[:2])[:330].rsplit(" ", 1)[0].rstrip(".,")
        return brief + ". Say read the full answer for more."
    return text


def strip_wake(text):
    return re.sub(r"^(?:hey[ ,]+)?jarvis\b[\s,.!?:-]*", "", text.strip(), flags=re.I).strip()


class Conversation:
    def __init__(self, w):
        self.w, self.db = w, w.db
        self.listener = None
        self.ready = self.active = self.overlay = self.testing_wake = False
        self.session_id = None
        self.deadline = self.ignore_until = 0
        self.jobs = set()
        self.queue = deque(maxlen=10)
        self.history, self.future = [], []
        self.context = {}
        self.last = 0
        self.processing = self.in_plan = self.background = False
        self.timer = QTimer(w)
        self.timer.timeout.connect(self.tick)
        self.timer.start(150)

    def enabled(self):
        return (self.db.get("wake_enabled", False) and self.db.get("voice", True)
                and not self.db.get("mic_muted", False) and not self.db.get("deep_sleep", False)
                and not self.w.paused and not self.w.exiting and not self.w.testing)

    def start(self):
        if self.listener or not self.enabled():
            return
        ai = self.w.ai
        cfg = dict(mic=self.db.get("mic"), sensitivity=ai.sensitivity.value(),
                   duration=ai.duration.value(), threshold=self.db.get("wake_threshold", 78),
                   silence=self.db.get("silence_ms", 800), cooldown=self.db.get("wake_cooldown", 2),
                   adaptive=self.db.get("adaptive_noise", True))
        def post(kind, value):
            if not self.w.exiting:
                self.w.dispatch.emit(lambda: self.event(kind, value) if self.listener is worker else None)
        self.listener = worker = listener.Listener(cfg, post)
        worker.worker.start()

    def disconnect(self):
        old, self.listener = self.listener, None
        self.ready = False
        if old:
            old.close()
        return old

    def configure(self):
        self.disconnect()
        self.end()
        if self.w.ai.listening in self.w.jobs:
            self.w.ai.listening.set()
        self.start()
        self.w.state("Idle")

    def end(self, *, preserve_context=False):
        self.active = self.processing = self.testing_wake = False
        self.session_id = None
        self.deadline = 0
        if not preserve_context:
            self.context.clear()
        self.jobs.clear()
        if self.overlay:
            self.w.floating.hide()
            self.overlay = False
        self.w.level(0)
        if self.listener:
            self.listener.switch("standby")

    def event(self, kind, value):
        w, ai = self.w, self.w.ai
        if kind == "failed":
            self.disconnect()
            self.end()
            self.db.set("wake_enabled", False)
            w.sync_options()
            w.failure(RuntimeError("Wake disabled. " + value))
            return
        if kind == "retry":
            self.ready = False
            w.state("Error")
            ai.caption.setText(f"Reconnecting microphone ({value}/5)")
            return
        if kind == "ready":
            self.ready = True
            w.state("Idle")
            ai.caption.setText("Say Hey Jarvis" if not self.testing_wake else "Test active. Say Hey Jarvis.")
            return
        if kind == "level":
            if self.listener.mode == "follow":
                w.level(value)
            return
        if kind in ("started", "quiet"):
            if value == self.listener.epoch:
                w.state("Listening" if kind == "started" else "Follow up listening")
            return
        phrase, pcm, epoch = value
        if epoch != self.listener.epoch or not self.enabled() or QApplication.activeModalWidget():
            return
        self.listener.switch("hold")
        if kind == "interrupt":
            if not self.busy():
                return
            if phrase in ("pause", "wait", "resume", "continue"):
                ai.pause(phrase in ("pause", "wait"))
            else:
                w.cancel()
                if phrase == "hey jarvis":
                    self.activate()
            self.ignore_until = time.monotonic() + .4
            return
        if kind == "standby":
            if self.testing_wake:
                self.testing_wake = False
                ai.caption.setText("Wake phrase recognized. No command executed.")
                w.notify(ai.caption.text())
                self.listener.switch("standby")
                return
            self.activate()
        if not self.active:
            return
        self.processing = True
        w.state("Transcribing")
        w.level(0)
        size = ai.whisper.currentData()
        if not ai_voice.cached(size) and ai_voice.cached("tiny"):
            size = "tiny"
        if not ai_voice.cached(size) or not ai.enough_memory(550):
            self.end()
            w.failure(RuntimeError("Check the selected Whisper cache and available memory."))
            return
        language = ai.language.text().strip() or None
        private = self.db.get("private", False)
        sid = self.session_id
        def finish(text):
            if self.session_id != sid:
                return
            self.processing = False
            if private != self.db.get("private", False):
                self.end()
                return
            if kind == "standby" and (not text or not re.match(r"(?i)^(?:hey[ ,]+)?jarvis\b", text)):
                self.end()
                w.state("Idle")
                return
            text = strip_wake(text)
            if text:
                self.heard(text)
            elif kind == "standby":
                self.answer("Yes, " + self.db.get("address", "Sir") + "?")
            else:
                self.end()
                w.state("Idle")
        ai.listening = w.run(lambda c, e: ai_voice.transcribe(pcm, c, size, language, idle=30 if w.low else 120),
                             finish, heavy=True)
        if ai.listening.is_set():
            self.end()

    def activate(self):
        self.active = True
        self.session_id = uuid4().hex
        self.context.clear()
        self.deadline = 0
        self.w.ai.selector.setCurrentIndex(-1)
        self.w.state("Wake detected")
        if self.db.get("wake_chime", False):
            QApplication.beep()
        if self.db.get("auto_overlay", True) and not self.w.floating.isVisible():
            self.overlay = True
            self.w.floating.card.show()
            self.w.floating.show()

    def heard(self, text):
        if SENSITIVE.search(text):
            self.end()
            self.w.ai.caption.setText("Sensitive speech discarded.")
            self.w.state("Idle")
            return
        ai = self.w.ai
        ai.caption.setText(text)
        self.w.transcript.setText(text[:100])
        self.w.floating.heard.setText(text[:80])
        if not self.context.get("dictation") and self.db.get("voice_history", False) and not self.db.get("private", False):
            items = [text] + self.db.get("transcripts", [])[:49]
            self.db.set("transcripts", items)
            ai.history.clear()
            ai.history.addItems(items)
        self.deadline = 0
        self.w.state("Understanding")
        self.background = True
        try:
            self.w.command(text, voice=True)
        finally:
            self.background = False

    def answer(self, text, full=False):
        if not text:
            return
        self.w.reply(text)
        if self.active and self.db.get("voice_replies", True):
            self.w.ai.speak(text, full=full)

    def busy(self):
        ai = self.w.ai
        return ai.speech in self.w.jobs or ai.generation in self.w.jobs

    def tick(self):
        w, ai = self.w, self.w.ai
        if w.exiting or w.testing:
            return
        now = time.monotonic()
        self.jobs.intersection_update(w.jobs)
        if self.processing and ai.listening not in w.jobs:
            self.processing = False
        if ai.speech not in w.jobs and self.queue and not w.paused:
            text, full = self.queue.popleft()
            ai.speak(text, full=full)
        if not self.listener and ai.listening not in w.jobs and self.enabled():
            self.start()
        if not self.listener or not self.ready:
            return
        if self.listener.mode == "pending":
            if QApplication.activeModalWidget():
                self.listener.switch("hold")
            return
        if QApplication.activeModalWidget() or self.processing or self.in_plan or now < self.ignore_until:
            self.listener.switch("hold")
        elif self.busy():
            self.deadline = 0
            self.listener.switch("interrupt" if self.db.get("barge", False) else "hold")
        elif self.jobs:
            self.listener.switch("hold")
        elif self.active:
            if not self.db.get("continuous", True) or (self.deadline and now >= self.deadline and w.mode != "listening"):
                self.end()
                w.state("Idle")
            elif self.listener.mode != "follow":
                self.deadline = now + self.db.get("follow_seconds", 15)
                self.listener.switch("follow")
                w.state("Follow up listening")
        else:
            self.listener.switch("standby")
