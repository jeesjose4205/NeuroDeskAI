"""Offline bridge for a source preview with a separate speech ABI.

The production venv runs the same recognizer directly in its Qt worker.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ROOT / ".preview" / "speech"
BASE = Path(os.environ["ProgramFiles"]) / "MySQL/MySQL Workbench 8.0/swb/shell"
PYTHON = BASE / "lib/Python3.13/python.exe"


def available():
    return (not getattr(sys,"frozen",False) and Path(sys.prefix) == ROOT / ".preview"
            and PYTHON.is_file() and (PACKAGES / "faster_whisper").is_dir())


def request(action, cancel, emit, args=()):
    if action not in ("inputs", "recognize", "check") or not available():
        raise RuntimeError("Speech runtime unavailable. Install the main dependencies.")
    with subprocess.Popen([str(PYTHON), "-s", "-B", "-P", str(Path(__file__).resolve())],
                          env=dict(os.environ, PYTHONPATH="", PYTHONHOME=str(PYTHON.parent),
                                   PATH=os.pathsep.join([str(BASE/"bin"),str(PYTHON.parent),os.environ["PATH"]]),
                                   HF_HUB_OFFLINE="1", OMP_NUM_THREADS="2"),
                          creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        def interrupt():
            while proc.poll() is None:
                if cancel.wait(.1):
                    if proc.poll() is None:
                        proc.terminate()
                    return
        Thread(target=interrupt,daemon=True).start()
        try:
            proc.stdin.write(json.dumps([action,args]).encode()+b"\n")
            proc.stdin.close()
            for line in proc.stdout:
                data=json.loads(line)
                if "progress" in data:
                    emit(data["progress"])
                elif "result" in data:
                    return data["result"]
                elif "error" in data:
                    raise RuntimeError(data["error"])
        finally:
            if proc.poll() is None:
                proc.terminate()
        if not cancel.is_set():
            raise RuntimeError("Speech worker stopped. Check the audio device and local model.")


def main():
    dlls=os.add_dll_directory(str(BASE / "bin"))
    sys.path.extend([str(PACKAGES),str(ROOT)])
    import sounddevice as sd
    from app import ai_voice
    from threading import Event
    action,args=json.loads(sys.stdin.buffer.readline())
    if action=="inputs":
        return [(d["name"],i) for i,d in enumerate(sd.query_devices()) if d["max_input_channels"]]
    if action=="check":
        import numpy as np
        from faster_whisper import WhisperModel
        model=WhisperModel("base",device="cpu",compute_type="int8",cpu_threads=2,local_files_only=True)
        samples=np.zeros(32000,dtype=np.float32)
        segments,_=model.transcribe(samples,language="en",beam_size=1)
        return [s.text for s in segments]
    if action=="recognize":
        def progress(value):
            print(json.dumps(dict(progress=value)),flush=True)
        return ai_voice.recognize(Event(),progress,*args)
    raise ValueError("Unknown speech request")


if __name__=="__main__":
    try:
        print(json.dumps(dict(result=main())),flush=True)
    except Exception as exc:
        print(json.dumps(dict(error=f"{type(exc).__name__}: {str(exc)[:150]}")),flush=True)
