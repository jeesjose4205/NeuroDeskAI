"""Exercise each default page button in an isolated Qt profile."""
import os
import tempfile
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QInputDialog, QLabel, QLineEdit, QListWidget,
    QMessageBox, QPushButton, QTableWidget,
)
from app import ai_docs, ai_local, ai_voice, desktop, tasks
from app.design import ACTIONS
from app.store import Store
from app.window import Window


@pytest.fixture
def ui(qtbot, monkeypatch):
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
        root = Path(folder)
        db = Store(root / "profile")
        db.set("low", True)
        db.set("routines", {"Example": ["notify Hello"]})
        db.set("registered_apps", {"example": "test.exe"})
        db.set("favorites", {"Example": "https://example.org"})
        db.set("approved_scripts", {"example.py": {}})
        with patch("app.desk_dev.tool_executable", return_value="codex.cmd"):
            w = Window(db, testing=True)
        w.show()
        w.pulse.stop()
        w.dialogs = {}
        for owner, name, value in (
            (desktop, "confirm", False), (QMessageBox, "question", QMessageBox.No),
            (QDialog, "exec", 0), (QInputDialog, "getText", ("", False)),
            (QInputDialog, "getItem", ("", False)), (QFileDialog, "getExistingDirectory", ""),
            (QFileDialog, "getOpenFileName", ("", "")), (QFileDialog, "getSaveFileName", ("", "")),
            (QFileDialog, "getOpenFileNames", ([], "")), (QDesktopServices, "openUrl", True),
        ):
            mock = Mock(return_value=value)
            monkeypatch.setattr(owner, name, mock)
            w.dialogs[name] = mock
        w.wait_jobs = lambda: qtbot.waitUntil(lambda: not w.jobs, timeout=30000)
        w.folder = root
        try:
            yield w
        finally:
            w.quit()
            w.deleteLater()
            w.floating.deleteLater()
            db.close()


def controls(w, index, count):
    w.go(index)
    page = w.stack.widget(index)
    buttons = [b for b in page.findChildren(QPushButton) if b.isEnabled()]
    lookup = {b.text().strip(): b for b in buttons}
    assert len(lookup) == len(buttons) == count, list(lookup)

    def click(name, expected=None):
        button = lookup.pop(name)
        assert button.isEnabled()
        if expected:
            mock = w.dialogs[expected]
            mock.reset_mock()
        button.click()
        if expected:
            mock.assert_called_once()
    return page, click, lookup


def test_dashboard(ui):
    w = ui
    page, click, left = controls(w, 0, 14)
    w.db.set("voice", False)
    click("Activate Jarvis")
    assert "Enable voice" in w.output.text()
    w.input.setText("calculate 21 + 21")
    click("Send")
    assert w.output.text() == "42"
    click("Stop")
    assert w.mode == "cancelled"
    click("Customize", "exec")
    # test_integration.test_actions also exercises the command handlers.
    with patch.object(w, "quick") as dispatch:
        for action in ACTIONS:
            click(action)
            dispatch.assert_called_once_with(action)
            dispatch.reset_mock()
    assert not left


def test_chat(ui):
    w, ai = ui, ui.ai
    page, click, left = controls(w, 1, 16)
    with patch.object(ai_local, "models", return_value=[ai_local.DEFAULT_MODEL, "local"]):
        click("Refresh")
        w.wait_jobs()
        assert ai.model.count() == 2
        ai.model.setCurrentText("local")
        with patch.object(ai_local, "pull") as pull:
            click("Get Qwen")
            w.wait_jobs()
            assert ai.model.currentText() == ai_local.DEFAULT_MODEL
            pull.assert_not_called()
    with patch.object(ai_local, "api", return_value={}) as api:
        click("Unload")
        w.wait_jobs()
        assert api.call_args.args[1]["keep_alive"] == 0
    w.dialogs["getOpenFileNames"].return_value = (["example.txt"], "")
    click("Attach", "getOpenFileNames")
    assert ai.paths == ["example.txt"]
    click("Remove attachment")
    assert not ai.paths
    ai.ctx.setValue(8192)
    ai.output.setValue(2048)
    assert ai.options()[1:3] == (2048, 512)
    ai.input.setPlainText("Question")
    with patch.object(ai, "enough_memory", return_value=True), patch.object(
        ai_local, "generate", side_effect=["First", "Second"]
    ), patch.object(ai_voice, "release") as release:
        click("Send")
        w.wait_jobs()
        assert ai.last() == "First" and release.called
        click("Regenerate")
        w.wait_jobs()
        assert ai.last() == "Second" and len(ai.current()["messages"]) == 2
    ai.query.setText("Question")
    click("Find")
    assert ai.view.textCursor().selectedText() == "Question"
    with patch.object(QApplication, "clipboard") as clipboard, patch.object(ai, "speak") as speak:
        click("Copy last")
        clipboard().setText.assert_called_once_with("Second")
        click("Copy")
        assert "Question" in clipboard().setText.call_args.args[0]
        click("Read last")
        speak.assert_called_once_with("Second")
    w.dialogs["getText"].return_value = ("Saved", True)
    click("Rename")
    assert ai.current()["name"] == "Saved"
    path = w.folder / "chat.md"
    w.dialogs["getSaveFileName"].return_value = (str(path), "")
    click("Export")
    assert "Second" in path.read_text(encoding="utf8")
    click("New")
    assert ai.current() is None
    ai.selector.setCurrentIndex(0)
    w.dialogs["question"].return_value = QMessageBox.Yes
    click("Delete")
    assert w.db.get("chats") == []
    click("Stop")
    assert w.mode == "cancelled"
    assert not left


def test_voice(ui):
    w, ai = ui, ui.ai
    page, click, left = controls(w, 2, 8)
    with patch.object(ai_voice, "cached", return_value=True), patch.object(
        ai_voice, "recognize", return_value="calculate 3 + 4"
    ), patch.object(ai, "enough_memory", return_value=True):
        click("Download")
        assert "already cached" in w.output.text()
        click("Activate Jarvis")
        w.wait_jobs()
        assert w.output.text() == "7" and ai.history.count() == 1
    click("Clear")
    assert not ai.history.count() and not w.db.get("transcripts")
    with patch.object(ai_voice, "voices", return_value=["Example"]), patch(
        "sounddevice.query_devices", return_value=[{"name": "Mic", "max_input_channels": 1}]
    ):
        click("Find devices")
        w.wait_jobs()
        assert ai.speaker.itemText(1) == "Example" and ai.mic.itemText(1) == "Mic"
    with patch.object(ai_voice, "say", side_effect=lambda text, cancel, *args: cancel.wait(5)) as say:
        click("Test voice")
        click("Pause speech")
        assert ai.paused.is_set()
        click("Resume")
        assert not ai.paused.is_set()
        click("Stop")
        w.wait_jobs()
        assert ai.speech.is_set() and say.called
    assert not left


def test_files(ui):
    w = ui
    page, click, left = controls(w, 3, 22)
    folder = w.folder / "files"
    folder.mkdir()
    source = folder / "note.txt"
    source.write_text("example")
    items = page.findChild(QListWidget)
    def select(name):
        items.setCurrentItem(items.findItems(name, Qt.MatchFlag.MatchExactly)[0])
    d = w.dialogs
    d["getExistingDirectory"].return_value = str(folder)
    d["confirm"].return_value = True
    click("Approve folder")
    assert str(folder) in desktop.roots(w)
    d["getItem"].return_value = (str(folder), True)
    click("Approved folders", "getItem")
    assert w.current_folder() == str(folder)
    d["getText"].return_value = ("folder", True)
    click("New folder")
    select("folder")
    click("Open")
    assert Path(w.current_folder()) == folder / "folder"
    click("Up")
    assert Path(w.current_folder()) == folder
    (folder / "other.txt").write_text("example")
    click("Refresh")
    assert items.count() == 3
    click("Find duplicates")
    assert w.jobs
    click("Stop duplicate scan")
    assert any(event.is_set() for event in w.jobs)
    w.wait_jobs()
    click("Screenshot folder")
    assert w.db.get("screenshot_folder") == str(folder)
    click("Preview organization")
    assert (folder / "Documents/note.txt").exists()
    click("Undo")
    assert source.exists()
    w.db.set("recent_files", [str(source)])
    d["getItem"].return_value = (str(source), True)
    with patch.object(desktop, "open_file") as opened:
        click("Recent files")
        opened.assert_called_once_with(w, str(source))
    select("note.txt")
    d["confirm"].return_value = False
    click("Recycle", "confirm")
    assert source.exists()
    d["confirm"].return_value = True
    d["getText"].return_value = ("next.txt", True)
    click("Rename")
    assert (folder / "next.txt").exists()
    select("next.txt")
    d["getText"].return_value = ("Item", True)
    click("Bulk rename")
    assert (folder / "Item 01.txt").exists()
    select("Item 01.txt")
    d["getText"].return_value = ("notes.zip", True)
    click("Create ZIP")
    w.wait_jobs()
    select("notes.zip")
    click("Extract ZIP")
    w.wait_jobs()
    assert (folder / "notes extracted/Item 01.txt").read_text() == "example"
    d["getExistingDirectory"].return_value = str(folder / "folder")
    for action, name in [("Copy files", "Item 01.txt"), ("Move files", "other.txt")]:
        select(name)
        click(action)
        w.wait_jobs()
        assert (folder / "folder" / name).exists()
        assert (folder / name).exists() == (action == "Copy files")
    d["getItem"].return_value = (str(folder), True)
    w.query.setText(".zip")
    click("Search")
    w.wait_jobs()
    table = page.findChild(QTableWidget)
    assert table.rowCount() == 1
    table.setCurrentCell(0, 0)
    with patch.object(desktop, "open_path") as opened:
        click("Open containing folder")
        opened.assert_called_once_with(folder)
    click("Stop")
    assert w.mode == "cancelled"
    assert not left


def test_documents(ui):
    w, ai = ui, ui.ai
    page, click, left = controls(w, 4, 11)
    with patch.object(w, "command") as command:
        for name, text in [("Read screen region", "read screen region"), ("Save screen region", "capture region")]:
            click(name)
            command.assert_called_once_with(text)
            command.reset_mock()
    path = w.folder / "doc.txt"
    path.write_text("Silver moon")
    d = w.dialogs
    d["getOpenFileNames"].return_value = ([str(path)], "")
    click("Open")
    w.wait_jobs()
    assert ai.doc.toPlainText() == "Silver moon"
    ai.search.setText("moon")
    click("Next")
    assert ai.doc.textCursor().selectedText() == "moon"
    with patch.object(ai, "speak") as speak:
        click("Read aloud")
        speak.assert_called_once_with("moon")
    with patch.object(ai, "enough_memory", return_value=True), patch.object(ai_local, "generate", return_value="Brief"):
        click("Summarize")
        w.wait_jobs()
        assert "Brief" in ai.doc.toPlainText()
    d["getOpenFileNames"].return_value = ([str(path)] * 2, "")
    click("Compare files")
    w.wait_jobs()
    assert "100.0%" in ai.doc.toPlainText()
    out = w.folder / "comparison.txt"
    d["getSaveFileName"].return_value = (str(out), "")
    click("Export")
    w.wait_jobs()
    assert "100.0%" in out.read_text(encoding="utf8")
    pdf = w.folder / "sample.pdf"
    ai_docs.export(pdf, "Sample")
    merged, split = w.folder / "merged.pdf", w.folder / "split.pdf"
    d["getOpenFileNames"].return_value = ([str(pdf)] * 2, "")
    d["getSaveFileName"].return_value = (str(merged), "")
    click("Merge PDFs")
    w.wait_jobs()
    assert ai_docs.read(merged, Event(), str).count("Sample") == 2
    d["getOpenFileName"].return_value = (str(merged), "")
    d["getSaveFileName"].return_value = (str(split), "")
    with patch.object(QInputDialog, "getInt", return_value=(1, True)):
        click("Split PDF")
        w.wait_jobs()
    assert ai_docs.read(split, Event(), str).count("Sample") == 1
    click("Stop")
    assert w.mode == "cancelled"
    assert not left


def test_tasks(ui):
    w = ui
    tasks.add_reminder(w.db, "Exercise", 1900000000)
    tasks.add_note(w.db, "Draft")
    page, click, left = controls(w, 6, 11)
    for listing in page.findChildren(QListWidget):
        listing.setCurrentRow(0)
    click("New task", "exec")
    click("Edit", "exec")
    click("Snooze 10 min")
    assert w.db.get("reminders")[0]["due"] != 1900000000
    for name, status in [("Complete", "completed"), ("Cancel", "cancelled")]:
        click(name)
        assert w.db.get("reminders")[0]["status"] == status
    w.dialogs["confirm"].return_value = True
    click("Delete")
    assert w.db.get("reminders") == []
    click("Load selected note")
    body = next(x for x in page.findChildren(QLineEdit) if x.text() == "Draft")
    body.setText("Revised")
    click("Save changes")
    assert w.db.get("notes")[0]["body"] == "Revised"
    click("Toggle pin")
    assert w.db.get("notes")[0]["pinned"]
    path = w.folder / "notes.txt"
    w.dialogs["getSaveFileName"].return_value = (str(path), "")
    click("Export notes")
    assert path.read_text() == "Revised"
    click("Delete selected note")
    assert not w.db.get("notes")
    assert not left


def test_workflows(ui):
    w = ui
    page, click, left = controls(w, 7, 16)
    def select_all():
        for listing in page.findChildren(QListWidget):
            listing.setCurrentRow(0)
    select_all()
    click("New routine", "getText")
    click("Edit", "exec")
    click("Run", "confirm")
    assert "Run Example" in w.dialogs["confirm"].call_args.args[1]
    w.workflow_job = Event()
    w.jobs[w.workflow_job] = Mock()
    click("Cancel routine")
    assert w.workflow_job.is_set()
    w.jobs.pop(w.workflow_job)
    click("Routine preferences", "getItem")
    click("Add or edit favorite", "getText")
    with patch.object(desktop, "open_website") as open_site, patch.object(desktop.QGuiApplication, "clipboard") as clipboard:
        click("Open favorite")
        open_site.assert_called_once_with("https://example.org")
        click("Copy link")
        clipboard().setText.assert_called_once_with("https://example.org")
    click("Search browser", "getItem")
    click("Register app", "getOpenFileName")
    with patch.object(desktop, "launch") as launch:
        click("Launch app")
        launch.assert_called_once_with(w, "example")
    click("Approve script", "getOpenFileName")
    w.dialogs["confirm"].return_value = True
    for name, key in [("Remove favorite", "favorites"), ("Remove app", "registered_apps"),
                      ("Remove script approval", "approved_scripts"), ("Remove routine", "routines")]:
        select_all()
        click(name)
        assert w.db.get(key) == {}
    assert not left


def test_developer_and_dashboard_hint(ui):
    w = ui
    page, click, left = controls(w, 8, 11)
    w.reply("Keep this answer")
    click("Remove project")
    assert "Select" in w.statusBar().currentMessage()
    w.go(0)
    w.refresh()
    assert not w.statusBar().currentMessage() and w.output.text() == "Keep this answer"
    w.go(8)
    w.dialogs["getExistingDirectory"].return_value = str(w.folder)
    w.dialogs["confirm"].return_value = True
    click("Add project")
    assert w.db.get("projects") == [str(w.folder)]
    page.findChild(QListWidget).setCurrentRow(0)
    click("Open folder", "openUrl")
    click("Git", "getItem")
    with patch.object(desktop, "app_executable", return_value="editor.exe"), patch.object(
        desktop.subprocess, "Popen"
    ) as launch:
        click("Open in VS Code")
        assert launch.call_args.args[0][0] == "editor.exe"
        click("Open PowerShell")
        assert launch.call_args.kwargs["cwd"] == w.folder
        w.dialogs["confirm"].return_value = False
        click("Open Codex CLI", "confirm")
        assert launch.call_count == 2
    w.dialogs["confirm"].return_value = True
    w.dialogs["getItem"].return_value = ("python main.py", True)
    with patch.object(w, "run", return_value=Event()) as run:
        click("Run command")
        run.assert_called_once()
        event = run.return_value
        w.jobs[event] = Mock()
        click("Stop command")
        assert event.is_set()
        w.jobs.pop(event)
    with patch.object(desktop.QGuiApplication, "clipboard") as clipboard, patch.object(w, "ask_ai") as ask:
        click("Copy output")
        assert "Stop requested" in clipboard().setText.call_args.args[0]
        click("Explain output")
        assert "Stop requested" in ask.call_args.args[0]
    # The first click exercised the missing selection case. Also verify removal.
    next(b for b in page.findChildren(QPushButton) if b.text() == "Remove project").click()
    assert w.db.get("projects") == []
    assert not left


def test_memory(ui):
    w = ui
    page, click, left = controls(w, 9, 4)
    listing = page.findChild(QListWidget)
    w.dialogs["getText"].return_value = ("Color", True)
    with patch.object(QInputDialog, "getMultiLineText", side_effect=[("red", True), ("blue", True)]):
        click("Add memory")
        assert w.db.get("explicit_memories") == {"Color": "red"}
        listing.setCurrentRow(0)
        click("Edit")
        assert w.db.get("explicit_memories") == {"Color": "blue"}
    listing.clear()
    click("Refresh")
    assert listing.count() == 1
    listing.setCurrentRow(0)
    w.dialogs["confirm"].return_value = True
    click("Forget")
    assert not w.db.get("explicit_memories")
    assert not left


def test_utilities(ui):
    w = ui
    page, click, left = controls(w, 10, 14)
    edits = page.findChildren(QLineEdit)
    next(x for x in edits if x.placeholderText().startswith("(12")).setText("17+2")
    click("Calculate")
    assert "19" in w.db.get("calculator_history")[0]
    click("Clear calculation history")
    assert not w.db.get("calculator_history")
    for edit in edits:
        if not edit.isReadOnly() and not edit.placeholderText() and not edit.objectName():
            edit.setText("123")
    click("Convert")
    assert any(label.text().startswith("123 ") for label in page.findChildren(QLabel))
    click("Start timer")
    assert w._utility_timer_due
    click("Pause or resume timer")
    assert w._utility_timer_pause
    click("Reset timer")
    assert w._utility_timer_pause is w._utility_timer_due is None
    click("Start or pause stopwatch")
    click("Record lap")
    laps = next(x for x in page.findChildren(QListWidget) if x.count() and "Lap 1" in x.item(0).text())
    click("Reset stopwatch")
    assert laps.count() == 0
    click("Preview QR")
    assert any(label.pixmap() and not label.pixmap().isNull() for label in page.findChildren(QLabel))
    path = w.folder / "qr.png"
    w.dialogs["getSaveFileName"].return_value = (str(path), "")
    click("Save QR code")
    assert path.read_bytes().startswith(b"\x89PNG")
    click("Generate password")
    assert any(x.isReadOnly() and len(x.text()) == 24 for x in edits)
    w.db.set("clipboard_history", [{"text": "sample"}])
    click("Clear clipboard history")
    assert not w.db.get("clipboard_history")
    click("Get current conditions")
    assert any("Enter a city" in x.text() for x in page.findChildren(QLabel))
    assert not left


def test_activity(ui):
    ui.log("Example")
    page, click, left = controls(ui, 11, 1)
    ui.dialogs["confirm"].return_value = True
    click("Clear")
    assert ui.history.count() == 0 and ui.db.get("activity") == []
    assert not left


def test_settings(ui):
    w = ui
    page, click, left = controls(w, 12, 17)
    click("Show / hide floating assistant")
    assert w.floating.isVisible()
    for name, i in [("Voice settings", 2), ("Local AI settings", 1)]:
        click(name)
        assert w.stack.currentIndex() == i
        w.go(12)
    click("Reset preferences and exit", "question")
    assert not w.exiting
    w.dialogs["confirm"].return_value = True
    for key, default in [("chats", []), ("approved_roots", []), ("explicit_memories", {})]:
        click("Clear " + key.replace("_", " "), "confirm")
        assert w.db.get(key) == default
    path = w.folder / "backup.sqlite"
    w.dialogs["getSaveFileName"].return_value = (str(path), "")
    click("Back up database (unencrypted)")
    assert path.read_bytes().startswith(b"SQLite")
    for name in ["Windows microphone permissions", "Help", "Troubleshooting", "Licenses", "Open data and logs"]:
        click(name, "openUrl")
    for name, prompt in [("Train or retrain models", "Enable local learning outside"),
                         ("Analyze latest resource sample", "Enable local learning and anomaly")]:
        click(name)
        assert any(x.text().startswith(prompt) for x in page.findChildren(QLabel))
    click("View intent confusion matrix", "exec")
    click("Clear learning data")
    assert w.db.get("intent_model") == {}
    assert not left
