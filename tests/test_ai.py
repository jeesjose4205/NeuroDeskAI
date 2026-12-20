import unittest
from threading import Event
from unittest.mock import patch, MagicMock
from app import ai_docs, ai_local, ai_voice


class TestAI(unittest.TestCase):
    def test_native_ocr(self):
        from pathlib import Path
        import shutil
        import os
        from PIL import Image, ImageFont, ImageDraw
        font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf"
        if not shutil.which("tesseract") or not font_path.exists():
            self.skipTest("Requires Tesseract on PATH and Arial")
        sample = Image.new("RGB", (820, 165), "white")
        ImageDraw.Draw(sample).text((30, 30), "Local document 123", font=ImageFont.truetype(str(font_path), 66),
                                    fill="black")
        with patch.dict("sys.modules", {"pytesseract": None}):
            self.assertIn("Local document 123", ai_docs.ocr(sample))

    def test_voice_limit_and_expiry(self):
        import numpy as np
        sound, model = MagicMock(), MagicMock()
        mic = sound.InputStream.return_value.__enter__.return_value
        mic.read.return_value = np.ones((1600, 1)) * .005, False
        model.transcribe.return_value = ([MagicMock(text="Hello")], None)
        with (patch.dict("sys.modules", {"sounddevice": sound}),
              patch.object(ai_voice, "_model", model),
              patch.object(ai_voice, "_idle", None)):
            self.assertEqual(ai_voice.recognize(Event(), lambda _: None, duration=5, sensitivity=100), "Hello")
            self.assertEqual(mic.read.call_count, 50)
            ai_voice._idle.cancel()
            ai_voice._expire(ai_voice._idle)
            self.assertIsNone(ai_voice._model)

    def test_silence(self):
        import numpy as np
        sound = MagicMock()
        mic = sound.InputStream.return_value.__enter__.return_value
        mic.read.return_value = np.zeros((1600, 1)), False
        with patch.dict("sys.modules", {"sounddevice": sound}):
            self.assertEqual(ai_voice.recognize(Event(), lambda _: None), "")
        self.assertEqual(mic.read.call_count, 70)

    @patch.object(ai_local, "request", return_value=[
        b'{"status":"downloading","total":20,"completed":5}', b'{"status":"success"}'])
    def test_pull(self, request):
        cancel = Event()
        received = []
        self.assertEqual(ai_local.pull(cancel, received.append), ai_local.DEFAULT_MODEL)
        self.assertEqual(received, ["downloading  25.0%", "success"])
        cancel.set()
        self.assertIsNone(ai_local.pull(cancel, received.append))
        request.assert_called_once()

    def test_context(self):
        msgs = [dict(role="user", content="abcdef"), dict(role="assistant", content="hi")]
        self.assertEqual([x["content"] for x in ai_local.bounded(msgs, 4)], ["ab", "hi"])

    @patch.object(ai_local, "models", return_value=["local"])
    @patch.object(ai_local, "api", return_value={})
    @patch.object(ai_local, "request", return_value=[b'{"message":{"content":"Hi"}}', b'{"done":true}'])
    def test_generate(self, request, api, models):
        received = []
        args = Event(), received.append, ("local", 2048, 512, .5), []
        self.assertEqual(ai_local.generate(*args), "Hi")
        self.assertEqual(received, ["Hi"])
        args[0].set()
        self.assertFalse(ai_local.generate(*args))
        request.assert_called_once()
        api.assert_called_once()
        args[0].clear()
        api.return_value = {"remote_host": "remote"}
        with self.assertRaises(ValueError):
            ai_local.generate(*args)

    def test_empty_generation_is_not_a_completed_reply(self):
        with (patch.object(ai_local, "models", return_value=["local"]),
              patch.object(ai_local, "api", return_value={}),
              patch.object(ai_local, "request", return_value=[b'{"done":true}'])):
            with self.assertRaisesRegex(RuntimeError, "empty reply"):
                ai_local.generate(Event(), str, ("local", 2048, 512, .5), [])

    def test_release_cancels_speech_timer(self):
        timer = MagicMock()
        with (patch.object(ai_voice, "_model", object()), patch.object(ai_voice, "_idle", timer)):
            ai_voice.release()
            timer.cancel.assert_called_once()
            self.assertIsNone(ai_voice._model)
            self.assertIsNone(ai_voice._idle)

    def test_limit(self):
        with patch.object(ai_docs, "sections", return_value=["hello", "world"]):
            text = ai_docs.read("doc.pdf", Event(), print, 4)
            self.assertEqual(text, "hell\n[Preview limit reached]")

    def test_pause_resume_and_stop(self):
        com, win = MagicMock(), MagicMock()
        speaker = win.client.Dispatch.return_value
        cancel, pause = Event(), Event()
        speaker.WaitUntilDone.side_effect = lambda _: next(actions)()
        actions = iter((pause.set, pause.clear, cancel.set))
        with patch.dict("sys.modules", {"pythoncom": com, "win32com": win, "win32com.client": win.client}):
            ai_voice.say("text", cancel, pause=pause)
        speaker.Pause.assert_called_once()
        speaker.Resume.assert_called_once()
        speaker.Speak.assert_called_with("", 19)
        com.CoUninitialize.assert_called_once()

    @patch.object(ai_local, "models", return_value=["local"])
    @patch.object(ai_local, "api", return_value={})
    @patch.object(ai_local, "request")
    def test_cancel_stream(self, request, api, models):
        request.return_value = [b'{"message":{"content":"partial"}}', b'{"done":true}']
        cancel = Event()
        options = ("local", 2048, 512, .6, True, 60)
        self.assertEqual(ai_local.generate(cancel, lambda _: cancel.set(), options, []), "")
        self.assertTrue(request.call_args.args[1]["stream"])
