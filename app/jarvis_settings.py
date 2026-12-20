"""JARVIS controls reuse the application profile and Qt option bindings."""
from PySide6.QtWidgets import (QWidget, QFormLayout, QTabWidget, QLineEdit, QComboBox,
    QSpinBox, QCheckBox, QLabel, QToolButton, QMessageBox, QDialog, QDialogButtonBox)
from .design import scroll
from . import desk_dev, desktop


def add_settings(w, tabs):
    db = w.db
    groups = QTabWidget()
    tabs.addTab(groups, "JARVIS")
    w.options["mute"] = w.ai.mute_box
    def page(title):
        widget = QWidget()
        layout = QFormLayout(widget)
        layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        groups.addTab(scroll(widget), title)
        return layout
    def store(key, value):
        if key == "wake_enabled" and value:
            if QMessageBox.question(w, "Background microphone",
                    "Allow local microphone monitoring while NeuroDesk AI is running, even in the tray? "
                    "Wake detection uses short in-memory clips. No recordings are saved. "
                    "Other people or media could trigger commands. Disable here or mute from the tray.",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                w.sync_options()
                return
        db.set(key, value)
        if key in {"wake_enabled", "mic_muted", "deep_sleep", "wake_threshold",
                   "wake_cooldown", "silence_ms", "adaptive_noise"}:
            w.session.configure()
        if key == "focus": w.refresh()
    def flag(form, key, title, default=False):
        check = QCheckBox(title)
        check.setChecked(db.get(key, default))
        check.toggled.connect(lambda checked: store(key, checked))
        form.addRow(check)
        w.options[key] = check
    def number(form, key, title, default, lo, hi):
        spin = QSpinBox()
        spin.setObjectName(key)
        spin.setRange(lo, hi)
        spin.setValue(db.get(key, default))
        spin.valueChanged.connect(lambda value: store(key, value))
        form.addRow(title, spin)
        w.options[key] = spin
    def field(form, key, title, default, length=40):
        edit = QLineEdit(db.get(key, default))
        edit.setMaxLength(length)
        edit.editingFinished.connect(lambda: store(key, edit.text().strip() or default))
        form.addRow(title, edit)
        w.options[key] = edit
    def button(form, text, fn):
        control = QToolButton()
        control.setText(text)
        control.clicked.connect(lambda: fn())
        form.addRow(control)
    voice = page("Hands-free")
    notice = QLabel("Hey Jarvis  ·  Windows English offline grammar\n"
                    "Deep sleep disables voice activation. Resume from the tray or listen shortcut.")
    notice.setWordWrap(True)
    voice.addRow(notice)
    flag(voice, "wake_enabled", "Allow background wake detection")
    flag(voice, "mic_muted", "Mute microphone")
    flag(voice, "deep_sleep", "Deep sleep")
    flag(voice, "wake_chime", "Play activation sound")
    flag(voice, "auto_overlay", "Show overlay on wake", True)
    flag(voice, "continuous", "Listen for follow-ups", True)
    flag(voice, "barge", "Experimental spoken interruptions (use headphones)")
    flag(voice, "adaptive_noise", "Adaptive noise threshold", True)
    number(voice, "wake_threshold", "Minimum wake score (%)", 78, 50, 99)
    number(voice, "wake_cooldown", "Cooldown (s)", 2, 1, 30)
    number(voice, "silence_ms", "End silence (ms)", 800, 300, 2000)
    number(voice, "follow_seconds", "Follow-up window (s)", 15, 3, 120)
    def test():
        if not w.session.ready:
            return w.notify("Enable wake detection and wait for microphone readiness.")
        w.session.end()
        w.session.testing_wake = True
        w.notify("Say Hey Jarvis. The next activation will not run a command.")
    button(voice, "Test Hey Jarvis", test)
    button(voice, "Microphone, language, Whisper and voice", lambda: w.go(2))
    personal = page("Conversation")
    personal.addRow("Assistant", QLabel("JARVIS  /  NeuroDesk AI"))
    field(personal, "address", "Form of address", "Sir")
    style = QComboBox()
    style.addItems(["Concise", "Conversational", "Detailed"])
    style.setCurrentText(db.get("response_style", "Concise"))
    style.currentTextChanged.connect(lambda text: store("response_style", text))
    personal.addRow("Reply style", style)
    flag(personal, "voice_replies", "Speak hands-free replies", True)
    flag(personal, "voice_history", "Keep recent hands-free transcripts")
    flag(personal, "video_extension", "Use installed YouTube result extension")
    flag(personal, "screen_access", "Allow on-request screen text extraction")
    number(personal, "context_seconds", "Manual context retention (s)", 120, 10, 900)
    number(personal, "voice_pitch", "SAPI pitch adjustment", 0, -10, 10)
    w.output_devices = QComboBox()
    w.output_devices.addItem("Windows default")
    saved = db.get("audio_output", "Windows default")
    if saved != "Windows default":
        w.output_devices.addItem(saved)
        w.output_devices.setCurrentText(saved)
    w.output_devices.activated.connect(lambda _: store("audio_output", w.output_devices.currentText()))
    personal.addRow("Output (use Find devices)", w.output_devices)
    field(personal, "aliases", "App aliases (heard=registered, …)", "visual studio code=vs code,v s code=vs code", 500)
    field(personal, "vocabulary", "Speech corrections (heard=term)", "git hub=GitHub,fast api=FastAPI,vision path=VisionPath,neuro desk=NeuroDesk,vs cold=VS Code", 500)
    button(personal, "Refresh application index", lambda: w.command("refresh application index"))
    def add_directory():
        from PySide6.QtWidgets import QFileDialog
        folder = QFileDialog.getExistingDirectory(w, "Choose a trusted application directory")
        if folder and desktop.confirm(w,"Index EXE files directly in this folder?\n"+folder):
            db.set("app_folders",sorted(set(db.get("app_folders",[])+[folder])))
            w.command("refresh application index")
    button(personal, "Add trusted app directory", add_directory)
    button(personal, "Clear conversation context", w.clear_context)
    button(personal, "Configure a registered project", lambda: project_dialog(w))
    alerts = page("Alerts")
    flag(alerts, "proactive", "Proactive resource and task alerts", True)
    flag(alerts, "spoken_alerts", "Speak optional notifications")
    flag(alerts, "greet", "Startup greeting")
    flag(alerts, "focus", "Focus mode")
    number(alerts, "alert_cooldown", "Repeat cooldown (minutes)", 30, 1, 1440)
    number(alerts, "quiet_start", "Quiet hours start (0–23)", 22, 0, 23)
    number(alerts, "quiet_end", "Quiet hours end (equal disables)", 7, 0, 23)
    alerts.addRow(QLabel("Set resource thresholds in Performance."))


def project_dialog(w):
    folders = w.db.get("projects", [])
    if not folders:
        return w.notify("Register a folder in Developer Tools first.")
    folder, ok = desktop.QInputDialog.getItem(w, "Project profile", "Folder", folders, editable=False)
    if not ok:
        return
    profiles = w.db.get("jarvis_projects", {})
    profile = profiles.get(folder, {})
    dialog = QDialog(w)
    dialog.setWindowTitle("Approve project recipes")
    layout = QFormLayout(dialog)
    fields = {}
    for key in ("name", "aliases", "stack", "url"):
        edit = QLineEdit(profile.get(key, ""))
        layout.addRow(key.title(), edit)
        fields[key] = edit.text
    for key in ("editor", "startup", "backend", "frontend"):
        control = QComboBox()
        control.addItems(["vs code", *w.db.get("registered_apps", {})] if key == "editor"
                         else ["", *desk_dev.RECIPES])
        control.setCurrentText(profile.get(key, ""))
        layout.addRow(key.title(), control)
        fields[key] = control.currentText
    buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addRow(buttons)
    if dialog.exec():
        profiles[folder] = {key: get().strip() for key, get in fields.items()}
        w.db.set("jarvis_projects", profiles)
