"""On-demand microphone capture, transcription and Windows speech."""

from threading import Lock, Timer

_model = None
_size = "base"
_load = Lock()
_audio = Lock()
_output = Lock()
_idle = None


def release():
    """Release an idle CPU model before allocating a chat context."""
    global _model, _idle
    with _load:
        if _idle is not None:
            _idle.cancel()
        _model = _idle = None


def _expire(timer):
    global _model, _idle
    with _load:
        if timer is _idle:
            _model = _idle = None


def recognize(cancel, emit, offline=True, device=None, language=None, name=None,
              duration=30, sensitivity=50, size="base"):
    import numpy as np
    import sounddevice as sd

    if cancel.is_set():
        return ""
    if device is not None and name and sd.query_devices(device)["name"] != name:
        raise ValueError("Microphone changed. Use Find devices and select it again.")
    samples = []
    quiet = 0
    talking = False
    threshold = .009 * 4 ** ((50 - sensitivity) / 50)
    with _audio, sd.InputStream(samplerate=16000, channels=1, dtype="float32", device=device) as mic:
        for _ in range(duration * 10):
            if cancel.is_set():
                return ""
            data, _overflow = mic.read(1600)
            samples.append(data[:, 0].copy())
            level = float(np.sqrt(np.mean(data ** 2)))
            emit(str(min(1, level * 12)))
            if level > threshold:
                talking = True
                quiet = 0
            else:
                quiet += 1
            if talking and quiet >= 12:
                break
            if not talking and quiet >= 70:
                return ""
    if not talking:
        return ""
    emit("transcribing")
    return transcribe(np.concatenate(samples), cancel, size, language, offline)


def transcribe(audio, cancel, size="base", language="en", offline=True, idle=120):
    import numpy as np
    import re
    global _model, _idle, _size
    if isinstance(audio, bytes):
        audio = np.frombuffer(audio, dtype="<i2").astype(np.float32) / 32768
    peak = float(np.max(np.abs(audio))) if len(audio) else 0
    if peak < .001:
        return ""
    audio = audio * min(4., .92 / peak)
    with _load:
        if cancel.is_set():
            return ""
        if _model is None or size != _size:
            from faster_whisper import WhisperModel

            _model = None
            _model = WhisperModel(size, device="cpu", compute_type="int8",
                                  cpu_threads=2, local_files_only=offline)
            _size = size
        if _idle is not None:
            _idle.cancel()
        try:
            if cancel.is_set():
                return ""
            segments, _ = _model.transcribe(audio, beam_size=1, language=language or None,
                condition_on_previous_text=False, temperature=0, no_speech_threshold=.55,
                hotwords="Jarvis NeuroDesk VisionPath Jees Codex VS Code GitHub FastAPI Flutter Brave Ollama")
            result = []
            for segment in segments:
                if cancel.is_set():
                    return ""
                probability = getattr(segment, "no_speech_prob", 0.)
                confidence = getattr(segment, "avg_logprob", 0.)
                if isinstance(probability, (float, int)) and probability > .65:
                    continue
                if isinstance(confidence, (float, int)) and confidence < -1.15:
                    continue
                result.append(segment.text)
            text = "".join(result).strip()
            if re.fullmatch(r"(?i)(?:thanks? for watching|subscribe|\[.*?\]|[.\s!?,]+)[.!]*", text):
                return ""
            return text
        finally:
            timer = Timer(idle, lambda: _expire(timer))
            timer.daemon = True
            _idle = timer
            timer.start()


def cached(size):
    import os
    from pathlib import Path
    home = Path(os.getenv("HF_HOME", Path(os.getenv("XDG_CACHE_HOME", Path.home()/".cache"))/"huggingface"))
    hub = Path(os.getenv("HF_HUB_CACHE", os.getenv("HUGGINGFACE_HUB_CACHE", home/"hub")))
    repo = hub / ("models--Systran--faster-whisper-" + size)
    try:
        folder = repo / "snapshots" / (repo/"refs/main").read_text().strip()
        return all((folder/file).stat().st_size for file in
                   ("model.bin", "tokenizer.json", "config.json", "vocabulary.txt"))
    except OSError:
        return False


def say(text, cancel, rate=0, volume=100, name="", pause=None, output="", pitch=0):
    with _output:
        if not cancel.is_set():
            try:
                _play(text, cancel, rate, volume, name, pause, output, pitch)
            except Exception as exc:
                raise RuntimeError("Windows speech failed. Check the selected voice and audio output.") from exc


def _play(text, cancel, rate, volume, name, pause=None, output="", pitch=0):
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return _native(text, cancel, rate, volume, name, pause)

    pythoncom.CoInitialize()
    try:
        speaker = win32com.client.Dispatch("SAPI.SpVoice")
        if text is None:
            return [v.GetDescription() for v in speaker.GetVoices()]
        if output:
            device = next((v for v in speaker.GetAudioOutputs() if v.GetDescription() == output), None)
            if device is None:
                raise ValueError("Output device disconnected.")
            speaker.AudioOutput = device
        voices_available = list(speaker.GetVoices())
        if name:
            voice = next((v for v in voices_available if v.GetDescription() == name), None)
            if voice is None:
                raise ValueError("Selected voice unavailable.")
            speaker.Voice = voice
        else:
            def rank(token):
                try:
                    male = token.GetAttribute("Gender").lower() == "male"
                    return int(male) * 2 + int("809" in token.GetAttribute("Language").split(";"))
                except Exception:
                    return 0
            if voices_available:
                speaker.Voice = max(voices_available, key=rank)
        speaker.Rate = rate
        speaker.Volume = volume
        if not cancel.is_set():
            if pitch:
                from xml.sax.saxutils import escape
                speaker.Speak(f'<pitch absmiddle="{int(pitch)}">{escape(text)}</pitch>', 9)
            else:
                speaker.Speak(text, 17)
            paused = False
            while not speaker.WaitUntilDone(50):
                if cancel.is_set():
                    speaker.Speak("", 19)
                    break
                if pause and pause.is_set() != paused:
                    paused = not paused
                    speaker.Pause() if paused else speaker.Resume()
        del speaker
    finally:
        pythoncom.CoUninitialize()


def outputs():
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        return [v.GetDescription() for v in win32com.client.Dispatch("SAPI.SpVoice").GetAudioOutputs()]
    finally:
        pythoncom.CoUninitialize()


def voices():
    return _play(None, None, 0, 100, "")


# Fixed script. Send user data exclusively through a private pipe.
_SAPI = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$v = New-Object -ComObject SAPI.SpVoice
$d = ConvertFrom-Json -InputObject ([Console]::ReadLine())
if ($null -eq $d.text) {
    foreach ($token in $v.GetVoices()) { $token.GetDescription() }
    exit
}
foreach ($token in $v.GetVoices()) {
    if ($token.GetDescription() -eq $d.name) { $v.Voice = $token }
}
$v.Rate = $d.rate
$v.Volume = $d.volume
$paused = $false
[void]$v.Speak($d.text, 17)
while (!$v.WaitUntilDone(1)) {
    $cmd = [Console]::ReadLine()
    if ($null -eq $cmd) { [void]$v.Speak('', 19); break }
    if ($cmd -eq 'p' -and !$paused) { $v.Pause(); $paused = $true }
    if ($cmd -eq 'r' -and $paused) { $v.Resume(); $paused = $false }
}
"""


def _native(text, cancel, rate, volume, name, pause):
    import json
    import os
    import subprocess
    exe = os.path.join(os.environ["SystemRoot"], "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    args = [exe, "-NoProfile", "-NonInteractive", "-Command", _SAPI]
    data = json.dumps(dict(text=text, rate=rate, volume=volume, name=name)).encode() + b"\n"
    if text is None:
        return subprocess.check_output(args, input=data, creationflags=subprocess.CREATE_NO_WINDOW,
                                       timeout=10).decode("utf8").splitlines()
    with subprocess.Popen(args, stdin=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW,
                          stderr=subprocess.DEVNULL, bufsize=0) as proc:
        try:
            proc.stdin.write(data)
            while proc.poll() is None and not cancel.wait(.08):
                proc.stdin.write(b"p\n" if pause and pause.is_set() else b"r\n")
        except BrokenPipeError:
            pass
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if proc.returncode and not cancel.is_set():
            raise RuntimeError("Windows speech failed. Check installed voices and pywin32.")
