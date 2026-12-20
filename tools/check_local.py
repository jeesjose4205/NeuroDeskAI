"""Check the production chat and voice paths without pulling model weights."""
import argparse
import os
import tempfile
import time
from threading import Event

from app import ai_local, ai_voice


def chat():
    from app.window import QApplication, Window
    from app.store import Store
    import psutil

    app = QApplication.instance() or QApplication([])
    proc = psutil.Process()
    with tempfile.TemporaryDirectory() as folder:
        db = Store(folder)
        db.set("low", True)
        db.set("temperature", 0)
        db.set("unload_seconds", 5)
        w = Window(db, testing=True)
        try:
            w.show()
            app.processEvents()
            print("Dashboard working set MiB", round(proc.memory_info().rss / 2**20, 1))
            if ai_voice._model is not None:
                raise RuntimeError("Unexpected speech model at startup")
            if ai_local.DEFAULT_MODEL not in (ai_local.models() or []):
                raise RuntimeError("Local Qwen unavailable")
            ai = w.ai
            ai.input.setPlainText("What is 19 + 23? Answer only with the number.")
            ai.submit()
            deadline = time.monotonic() + 130
            while w.jobs and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(.01)
            if w.jobs or w.mode == "error" or not ai.current():
                raise RuntimeError(w.output.text())
            messages = db.get("chats")[0]["messages"]
            if messages[-1]["role"] != "assistant" or "42" not in ai.view.toPlainText():
                raise RuntimeError("Unexpected answer from local Qwen")
            print("Qt chat passed. Working set MiB", round(proc.memory_info().rss / 2**20, 1))
        finally:
            w.quit()
            db.close()


def devices():
    import sounddevice as sd
    print("SAPI voices", len(ai_voice.voices()))
    print("Input endpoints", sum(d["max_input_channels"] > 0 for d in sd.query_devices()))
    sd.check_input_settings(samplerate=16000, channels=1, dtype="float32")


def playback():
    ai_voice.say("NeuroDesk voice test.", Event())
    print("SAPI playback completed")


def speech(microphone):
    if not ai_voice.cached("base"):
        raise RuntimeError("Whisper Base is not cached")
    from unittest.mock import patch
    import numpy as np
    if microphone:
        print("Say 'hello world' into the default microphone now.", flush=True)
        text = ai_voice.recognize(Event(), str, duration=7, language="en")
        if "hello" not in text.casefold():
            raise RuntimeError("Expected microphone phrase was not recognized")
        print("Microphone recognition passed")
    else:
        with patch("sounddevice.InputStream") as stream:
            mic = stream.return_value.__enter__.return_value
            tone = np.random.default_rng(42).normal(0, .02, (1600, 1)).astype("float32")
            mic.read.return_value = tone, False
            ai_voice.recognize(Event(), str, duration=2, language="en")
            if ai_voice._model is None:
                raise RuntimeError("Whisper did not load")
            print("Whisper CPU inference completed on synthetic noise. Accuracy untested.")
    ai_voice.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--microphone", action="store_true", help="Capture up to seven seconds for a phrase test")
    args = parser.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    failed = []
    for check in (chat, devices, playback, lambda: speech(args.microphone)):
        try:
            check()
        except Exception as exc:
            failed.append(f"{check.__name__} - {exc}")
    if failed:
        raise SystemExit("\n".join(failed))
