"""Local notes and reminders, including the assistant command interface."""

from calendar import monthrange
from datetime import datetime, timedelta
from pathlib import Path
import re
from uuid import uuid4


INTERVALS = {"hourly": 3600, "daily": 86400, "weekly": 604800}
UNITS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}


def duration(amount, unit):
    seconds = int(amount) * UNITS[unit.lower().rstrip("s")]
    if not 1 <= seconds <= 3650 * 86400:
        raise ValueError("Choose an interval between one second and ten years.")
    return seconds


def add_reminder(db, title, due, repeat="once", priority="normal"):
    title = title.strip()
    if not title or len(title) > 300:
        raise ValueError("Enter a reminder between 1 and 300 characters.")
    item = {"id": uuid4().hex[:8], "title": title, "due": due,
            "repeat": repeat, "status": "pending", "priority": priority,
            "calendar_day": datetime.fromtimestamp(due).day}
    db.set("reminders", db.get("reminders", []) + [item])
    return item


def check_note(body):
    body = body.strip()
    if not body or len(body) > 10000:
        raise ValueError("Enter a note between 1 and 10,000 characters.")
    return body


def add_note(db, body):
    body = check_note(body)
    note = {"id": uuid4().hex[:8], "body": body, "created": datetime.now().timestamp()}
    db.set("notes", db.get("notes", []) + [note])
    return note


def edit_note(db, key, body=None, pin=None):
    notes = db.get("notes", [])
    note = next((item for item in notes if item["id"] == key), None)
    if note is None:
        return False
    if body is not None:
        note["body"] = check_note(body)
    if pin is not None:
        note["pinned"] = pin
    db.set("notes", notes)
    return True


def remove_note(db, key):
    notes = db.get("notes", [])
    remaining = [note for note in notes if note["id"] != key]
    if len(remaining) == len(notes):
        return False
    db.set("notes", remaining)
    return True


def update_reminder(db, key, snooze=None, title=None, delete=False, complete=False):
    items = db.get("reminders", [])
    item = next((item for item in items if item["id"] == key.lower()), None)
    if item is None:
        return False
    if delete:
        items.remove(item)
    elif title is not None:
        title = title.strip()
        if not title or len(title) > 300:
            raise ValueError("Enter a reminder between 1 and 300 characters.")
        item["title"] = title
    elif snooze is not None:
        item.update(due=datetime.now().timestamp() + snooze, status="pending")
    else:
        item["status"] = "completed" if complete else "cancelled"
    db.set("reminders", items)
    return True


def format_due(timestamp):
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")


def pending(w):
    upcoming = sorted(
        (item for item in w.db.get("reminders", []) if item["status"] == "pending"),
        key=lambda item: item["due"],
    )
    return "\n".join(
        f"{item['id']}  {format_due(item['due'])}  {item['title']}"
        f"  [{item.get('priority', 'normal')}]"
        for item in upcoming
    ) or "No pending reminders."


def collect_due(db, now):
    items = db.get("reminders", [])
    messages = []
    for item in items:
        if item["status"] != "pending" or item["due"] > now:
            continue
        missed = now - item["due"] >= 60
        messages.append(f"{'Missed reminder' if missed else 'Reminder'}: {item['title']}")
        interval = INTERVALS.get(item["repeat"])
        if item["repeat"] == "monthly":
            due = datetime.fromtimestamp(item["due"])
            target_day = item.get("calendar_day", due.day)
            item["calendar_day"] = target_day
            while due.timestamp() <= now:
                year = due.year + (due.month == 12)
                month = due.month % 12 + 1
                due = due.replace(year=year, month=month,
                                  day=min(target_day, monthrange(year, month)[1]))
            item["due"] = due.timestamp()
        elif item["repeat"] in ("daily","weekly"):
            due=datetime.fromtimestamp(item["due"])
            days=1 if item["repeat"]=="daily" else 7
            count=(datetime.fromtimestamp(now).date()-due.date()).days//days
            due+=timedelta(days=days*max(0,count))
            if due.timestamp()<=now:due+=timedelta(days=days)
            item["due"]=due.timestamp()
        elif interval:
            # Advance from the original schedule without replaying each missed occurrence.
            item["due"] += (int((now - item["due"]) // interval) + 1) * interval
        else:
            item["status"] = "missed" if missed else "completed"
    if messages:
        db.set("reminders", items)
    return messages


def tick(w):
    now = datetime.now().timestamp()
    due = [x for x in w.db.get("reminders", []) if x["status"]=="pending" and x["due"] <= now]
    w.last_reminder = due[0]["id"] if len(due)==1 else None if due else getattr(w,"last_reminder",None)
    messages = collect_due(w.db, now)
    for message in messages:
        w.notify(message)
    if messages and w.db.get("spoken_reminders", False):
        if hasattr(w,"session"):
            w.ai.speak(". ".join(messages), priority=True)
        else:
            w.speak(". ".join(messages))
    if messages:
        refresh = getattr(w, "_refresh_tasks", None)
        if refresh:
            refresh()


def clock_time(now, clock, tomorrow=False):
    cleaned = " ".join(clock.upper().split())
    if cleaned.endswith(("AM", "PM")):
        cleaned = f"{cleaned[:-2].strip()} {cleaned[-2:]}"
        pattern = "%I:%M %p" if ":" in cleaned else "%I %p"
    else:
        pattern = "%H:%M" if ":" in cleaned else "%H"
    parsed = datetime.strptime(cleaned, pattern)
    base = now + timedelta(days=1) if tomorrow else now
    due = base.replace(hour=parsed.hour, minute=parsed.minute, second=0, microsecond=0)
    return due + timedelta(days=1) if not tomorrow and due <= now else due


def handle(w, text):
    text = text.strip()
    db = w.db
    if re.fullmatch(r"delete (?:note|reminder) [a-f0-9]{8}",text,re.I) and hasattr(w,"windowHandle"):
        from .desktop import confirm
        if not confirm(w,text+"? This cannot be undone."):
            return "Deletion cancelled."
    flags = re.IGNORECASE
    priority = re.search(r"\s+(?:with\s+)?(low|normal|high) priority$", text, flags)
    if priority:
        text = text[:priority.start()]
    priority_name = priority[1].lower() if priority else "normal"
    recurrence = r"(hourly|daily|weekly|monthly)"
    time_pattern = r"(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)"
    match = re.fullmatch(
        r"(?:remind me|set (?:a )?reminder)(?: to)? (.+?) in (\d+) "
        rf"(seconds?|minutes?|hours?|days?)(?: {recurrence})?", text, flags)
    absolute = re.fullmatch(
        r"remind me(?: to)? (.+?) (?:at|on) (\d{4}-\d{2}-\d{2} \d{2}:\d{2})"
        rf"(?: {recurrence})?", text, flags)
    scheduled = re.fullmatch(
        rf"(?:remind me(?: to)?|(?:create|set) (?:a )?(?:{recurrence} )?reminder(?: to)?) "
        rf"(.+?)( tomorrow)? at {time_pattern}(?: {recurrence})?", text, flags)
    tomorrow_first = re.fullmatch(
        rf"remind me tomorrow at {time_pattern} to (.+?)(?: {recurrence})?", text, flags)
    action = re.fullmatch(
        r"(cancel|delete|snooze|rename|complete) reminder ([a-f0-9]{8})(?: (.+))?", text, flags)
    note = re.fullmatch(r"(?:take (?:a )?note|add (?:a )?note|note)[: ]+(.+)", text, flags)
    result = None
    try:
        if match or absolute or scheduled or tomorrow_first:
            now = datetime.now()
            if match:
                title, amount, unit, repeat = match.groups()
                due = now + timedelta(seconds=duration(amount, unit))
            elif absolute:
                title, when, repeat = absolute.groups()
                due = datetime.strptime(when, "%Y-%m-%d %H:%M")
            elif scheduled:
                initial, title, tomorrow, when, repeat = scheduled.groups()
                repeat = initial or repeat
                due = clock_time(now, when, bool(tomorrow))
            else:
                when, title, repeat = tomorrow_first.groups()
                due = clock_time(now, when, True)
            if due <= now:
                return "Choose a time in the future."
            item = add_reminder(db, title, due.timestamp(), (repeat or "once").lower(),
                                priority_name)
            result = f"Reminder {item['id']} set for {format_due(item['due'])}."
        elif re.fullmatch(r"(?:list|show|review)(?: my)? (?:pending )?(?:reminders|tasks)", text, flags):
            return pending(w)
        elif action:
            verb, key, value = action.groups()
            verb = verb.lower()
            if verb == "snooze":
                interval = re.fullmatch(
                    r"(?:for )?(\d+) (seconds?|minutes?|hours?|days?)", value or "", flags)
                if not interval:
                    return "Try snooze reminder ID for 10 minutes."
                changed = update_reminder(db, key, snooze=duration(*interval.groups()))
            elif verb == "rename":
                changed = update_reminder(db, key, title=(value or "").removeprefix("to "))
            else:
                changed = update_reminder(db, key, delete=verb == "delete",
                                          complete=verb == "complete")
            result = f"Reminder {key} updated." if changed else "Reminder ID not found."
        elif note:
            item = add_note(db, note[1])
            result = f"Note {item['id']} saved."
        elif re.fullmatch(r"(?:list|show|review)(?: my)? notes", text, flags):
            return "\n".join(
                f"{item['id']}  {item['body']}" for item in db.get("notes", [])
            ) or "No saved notes."
        elif re.fullmatch(r"delete note [a-f0-9]{8}", text, flags):
            key = text.split()[-1].lower()
            result = "Note deleted." if remove_note(db, key) else "Note ID not found."
    except (ValueError, OverflowError) as error:
        return str(error)
    refresh = getattr(w, "_refresh_tasks", None)
    if result is not None and refresh:
        refresh()
    return result


def page(w):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
        QListWidgetItem, QPushButton, QTabWidget, QVBoxLayout, QWidget,
    )

    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.addWidget(QLabel("Tasks and notes  /  Keep the app open or in the tray for reminders."))
    tabs = QTabWidget()
    layout.addWidget(tabs)
    reminders = QListWidget()
    notes = QListWidget()
    reminder_search, note_search = QLineEdit(), QLineEdit()
    reminder_search.setPlaceholderText("Search reminders by name or ID")
    note_search.setPlaceholderText("Search notes by content or ID")
    reminder_filter = QComboBox()
    reminder_filter.addItems(["All statuses", "Pending", "Completed", "Cancelled", "Missed"])
    status = QLabel()
    status.setTextFormat(Qt.PlainText)
    status.setWordWrap(True)
    layout.addWidget(status)

    def refresh():
        for listing, key in ((reminders, "reminders"), (notes, "notes")):
            selected = listing.currentItem()
            previous = selected.data(Qt.ItemDataRole.UserRole) if selected else None
            listing.clear()
            items = w.db.get(key, [])
            if key == "notes":
                query = note_search.text().strip().casefold()
                items = sorted(
                    (item for item in items if query in f"{item['id']} {item['body']}".casefold()),
                    key=lambda item: not item.get("pinned", False))
            else:
                query = reminder_search.text().strip().casefold()
                selector = reminder_filter.currentText().lower()
                items = [
                    item for item in items
                    if query in f"{item['id']} {item['title']}".casefold() and
                    (selector == "all statuses" or item["status"] == selector)
                ]
            for item in items:
                if key == "reminders":
                    value = (f"{item['title']}  ·  {format_due(item['due'])}  ·  "
                             f"{item['repeat']}  ·  {item['status']}  ·  "
                             f"{item.get('priority', 'normal')} priority")
                else:
                    value = ("Pinned  ·  " if item.get("pinned", False) else "") + item["body"]
                row = QListWidgetItem(f"{item['id']}  {value}")
                row.setData(Qt.ItemDataRole.UserRole, item["id"])
                row.setToolTip(item.get("description",""))
                listing.addItem(row)
                if item["id"] == previous:
                    listing.setCurrentItem(row)

    def submit(text):
        status.setText(handle(w, text) or "Enter a reminder or note command.")

    def act(listing, verb, kind, suffix=""):
        item = listing.currentItem()
        if item is None:
            status.setText(f"Select a {kind} first.")
            return
        submit(f"{verb} {kind} {item.data(Qt.ItemDataRole.UserRole)}{suffix}")

    reminder_tab = QWidget()
    reminder_layout = QVBoxLayout(reminder_tab)
    command = QLineEdit()
    command.setPlaceholderText("Remind me to stretch in 30 minutes daily")
    command.returnPressed.connect(lambda: submit(command.text()))
    def editor(existing=False):
        from PySide6.QtCore import QDateTime
        from PySide6.QtWidgets import QDialog,QDialogButtonBox,QDateTimeEdit,QFormLayout,QPlainTextEdit
        items=w.db.get("reminders",[])
        old={}
        if existing:
            selected=reminders.currentItem()
            if selected is None:
                status.setText("Choose a reminder first.")
                return
            old=next(x for x in items if x["id"]==selected.data(Qt.UserRole))
        dialog=QDialog(widget)
        dialog.setWindowTitle("Edit task" if existing else "New task")
        f=QFormLayout(dialog)
        title=QLineEdit(old.get("title",""))
        description=QPlainTextEdit(old.get("description",""))
        when=QDateTimeEdit(QDateTime.fromSecsSinceEpoch(int(old["due"])) if old else QDateTime.currentDateTime().addSecs(3600))
        when.setCalendarPopup(True)
        when.setDisplayFormat("dd MMM yyyy  HH:mm")
        prio,repeat=QComboBox(),QComboBox()
        prio.addItems(["normal","high","low"])
        repeat.addItems(["once","hourly","daily","weekly","monthly"])
        prio.setCurrentText(old.get("priority","normal"))
        repeat.setCurrentText(old.get("repeat","once"))
        for key,control in zip(("Title","Description","Due","Priority","Repeat"),(title,description,when,prio,repeat)):
            f.addRow(key,control)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        f.addRow(buttons)
        if dialog.exec():
            if not title.text().strip():
                status.setText("Task not saved. Enter a title.")
                return
            if not old:
                old={"id":uuid4().hex[:8]}
                items.append(old)
            old.update(title=title.text().strip()[:300],description=description.toPlainText()[:5000],
                       due=when.dateTime().toSecsSinceEpoch(),status="pending",priority=prio.currentText(),
                       repeat=repeat.currentText(),calendar_day=when.date().day())
            w.db.set("reminders",items)
            refresh()
    editbar=QHBoxLayout()
    editbar.addWidget(command)
    for caption,edit in (("New task",False),("Edit",True)):
        b=QPushButton(caption)
        b.clicked.connect(lambda checked=False,edit=edit:editor(edit))
        editbar.addWidget(b)
    reminder_layout.addLayout(editbar)
    spoken = QCheckBox("Speak reminder notifications")
    spoken.setChecked(w.db.get("spoken_reminders", False))
    spoken.toggled.connect(lambda checked: w.db.set("spoken_reminders", checked))
    reminder_layout.addWidget(spoken)
    reminder_layout.addWidget(reminder_search)
    reminder_layout.addWidget(reminder_filter)
    reminder_layout.addWidget(reminders)
    reminder_actions = QHBoxLayout()
    for label, verb, suffix in (("Snooze 10 min", "snooze", " for 10 minutes"),
                                ("Complete", "complete", ""),
                                ("Cancel", "cancel", ""), ("Delete", "delete", "")):
        button = QPushButton(label)
        button.clicked.connect(lambda checked=False, v=verb, s=suffix: act(reminders, v, "reminder", s))
        reminder_actions.addWidget(button)
    reminder_layout.addLayout(reminder_actions)
    tabs.addTab(reminder_tab, "Reminders")

    note_tab = QWidget()
    note_layout = QVBoxLayout(note_tab)
    body = QLineEdit()
    body.setPlaceholderText("Write a note and press Enter")
    body.returnPressed.connect(lambda: submit(f"note {body.text()}"))
    note_layout.addWidget(body)
    note_layout.addWidget(note_search)
    note_layout.addWidget(notes)
    note_actions = QHBoxLayout()

    def selected_note():
        row = notes.currentItem()
        if row is None:
            status.setText("Select a note first.")
            return None
        return next((note for note in w.db.get("notes", [])
                     if note["id"] == row.data(Qt.ItemDataRole.UserRole)), None)

    def load_note():
        note = selected_note()
        if note:
            body.setText(note["body"])
            body.setFocus()

    def update_note(pin=False):
        note = selected_note()
        if not note:
            return
        try:
            if pin:
                edit_note(w.db, note["id"], pin=not note.get("pinned", False))
            else:
                edit_note(w.db, note["id"], body=body.text())
        except ValueError as error:
            status.setText(str(error))
            return
        refresh()
        status.setText("Note updated.")

    def export_notes():
        items = w.db.get("notes", [])
        if not items:
            status.setText("No saved notes to export.")
            return
        path, _ = QFileDialog.getSaveFileName(widget, "Export notes", "notes.txt", "Text (*.txt)")
        if path:
            try:
                Path(path).write_text("\n\n".join(item["body"] for item in items), encoding="utf-8")
                status.setText("Notes exported.")
            except OSError as error:
                status.setText(str(error))

    for label, callback in (("Load selected note", load_note),
                            ("Save changes", update_note),
                            ("Toggle pin", lambda: update_note(True)),
                            ("Export notes", export_notes)):
        button = QPushButton(label)
        button.clicked.connect(lambda checked=False, action=callback: action())
        note_actions.addWidget(button)
    delete_note = QPushButton("Delete selected note")
    delete_note.clicked.connect(lambda: act(notes, "delete", "note"))
    note_actions.addWidget(delete_note)
    note_layout.addLayout(note_actions)
    tabs.addTab(note_tab, "Notes")
    w._refresh_tasks = refresh
    reminder_search.textChanged.connect(refresh)
    note_search.textChanged.connect(refresh)
    reminder_filter.currentTextChanged.connect(refresh)
    refresh()
    return widget
