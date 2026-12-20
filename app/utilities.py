"""Desktop utilities with bounded input and local clipboard history."""

import ast
from datetime import datetime
import json
import math
import operator
import re
import secrets
import string
import time
from urllib.parse import urlencode
from urllib.request import urlopen

from . import tasks


OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
UNIT_GROUPS = (
    {"mm": .001, "cm": .01, "m": 1, "km": 1000, "in": .0254,
     "ft": .3048, "yd": .9144, "mi": 1609.344},
    {"mg": .000001, "g": .001, "kg": 1, "oz": .028349523125, "lb": .45359237},
    {"ml": .001, "l": 1, "gal": 3.785411784},
    {"s": 1, "min": 60, "h": 3600, "day": 86400},
    {"mm²": .000001, "cm²": .0001, "m²": 1, "km²": 1e6,
     "ft²": .09290304, "yd²": .83612736, "acre": 4046.8564224, "ha": 10000},
    {"b": 1, "kb": 1000, "mb": 1000 ** 2, "gb": 1000 ** 3, "tb": 1000 ** 4,
     "kib": 1024, "mib": 1024 ** 2, "gib": 1024 ** 3, "tib": 1024 ** 4},
)
PERCENTAGE = re.compile(r"([+-]?\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+([+-]?\d+(?:\.\d+)?)", re.I)
PASSWORD_GROUPS = {
    "Lowercase": string.ascii_lowercase, "Uppercase": string.ascii_uppercase,
    "Digits": string.digits, "Symbols": "!%&*+-=?@_",
}
TEMPERATURES = {"c", "f", "k"}
SENSITIVE = re.compile(
    r"password|passphrase|api[ _-]?key|(?:access|refresh|auth)[ _-]?token|"
    r"secret|private key|bearer\s|otp|pin\s*[:=]|\b(?:\d[ -]?){13,19}\b|"
    r"\b\d{4,8}\b|\beyJ[A-Za-z0-9_-]+\.|\b[A-Za-z0-9_+/-]{24,}={0,2}\b",
    re.IGNORECASE,
)


def calculate(expression):
    if len(expression) > 200:
        raise ValueError("Enter a shorter expression.")
    percentage = PERCENTAGE.fullmatch(expression.strip())
    if percentage:
        expression = f"({percentage[1]}/100)*({percentage[2]})"
    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError as error:
        raise ValueError("Enter a numeric expression.") from error
    if sum(1 for _ in ast.walk(tree)) > 50:
        raise ValueError("Enter a simpler expression.")

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            result = node.value
        elif isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            value = evaluate(node.operand)
            result = -value if isinstance(node.op, ast.USub) else value
        elif isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("Use an exponent between −10 and 10.")
            result = OPERATORS[type(node.op)](left, right)
        else:
            raise ValueError("Use numbers and arithmetic operators only.")
        if type(result) not in (int, float) or abs(result) > 1e100 or not math.isfinite(result):
            raise ValueError("Result is outside the supported numeric range.")
        return result

    return evaluate(tree.body)


def convert(value, source, target):
    source, target = source.strip().lower(), target.strip().lower()
    source = re.sub(r"(mm|cm|km|ft|yd|m)\^?2$", r"\1²", source)
    target = re.sub(r"(mm|cm|km|ft|yd|m)\^?2$", r"\1²", target)
    if not math.isfinite(value):
        raise ValueError("Enter a finite quantity.")
    if source in TEMPERATURES and target in TEMPERATURES:
        celsius = {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}[source]
        return {"c": celsius, "f": celsius * 9 / 5 + 32, "k": celsius + 273.15}[target]
    for group in UNIT_GROUPS:
        if source in group and target in group:
            return value * (group[source] / group[target])
    raise ValueError("Choose compatible units.")


def password(length, options=None):
    if not 12 <= length <= 128:
        raise ValueError("Choose a password length between 12 and 128.")
    groups = list(PASSWORD_GROUPS.values()) if options is None else [
        group for label, group in PASSWORD_GROUPS.items() if label in options
    ]
    if not groups:
        raise ValueError("Select at least one character group.")
    chars = [secrets.choice(group) for group in groups]
    chars.extend(secrets.choice("".join(groups)) for _ in range(length - len(groups)))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def clipboard_history(db, now=None):
    now = time.time() if now is None else now
    history = db.get("clipboard_history", [])
    hours = db.get("clipboard_retention_hours", 24)
    retained = [item for item in history if now - item["time"] < hours * 3600][:20]
    if retained != history:
        db.set("clipboard_history", retained)
    return retained


def record_clipboard(db, value):
    if not db.get("clipboard_enabled", False) or db.get("private", False):
        return
    if not value.strip() or len(value) > 500 or SENSITIVE.search(value):
        return
    now = time.time()
    history = clipboard_history(db, now)
    updated = [{"text": value, "time": now}] + [item for item in history if item["text"] != value]
    db.set("clipboard_history", updated[:20])


def calculate_for(w, expression):
    answer = calculate(expression)
    if not w.db.get("private", False):
        history = w.db.get("calculator_history", [])
        w.db.set("calculator_history", ([f"{expression.strip()} = {answer}"] + history)[:30])
        refresh = getattr(w, "_refresh_calculations", None)
        if refresh:
            refresh()
    return answer


def handle(w, text):
    text = text.strip()
    match = re.fullmatch(r"(?:calculate|what is)\s+(.+?)\??", text, re.I)
    unit = re.fullmatch(r"convert\s+([+-]?\d+(?:\.\d+)?)\s*([\w^]+)\s+(?:to|in)\s+([\w^]+)", text, re.I)
    timer = re.fullmatch(r"(?:set (?:a )?)?timer (?:for )?(\d+) (seconds?|minutes?|hours?|days?)", text, re.I)
    try:
        if match and (re.fullmatch(r"[\d\s.+*/%()eE-]+", match[1]) or
                      PERCENTAGE.fullmatch(match[1]) or text.lower().startswith("calculate ")):
            return str(calculate_for(w, match[1]))
        if unit:
            return f"{convert(float(unit[1]), unit[2], unit[3]):.8g} {unit[3]}"
        if timer:
            return start_timer(w, tasks.duration(*timer.groups()))
        if re.fullmatch(r"(?:what(?: is|'s) (?:the )?)?(?:date|time|date and time)\??", text, re.I):
            return datetime.now().astimezone().strftime("%A, %B %d, %Y at %H:%M:%S %Z")
    except (ValueError, ArithmeticError) as error:
        return str(error)
    return None


def start_timer(w, seconds):
    w._utility_timer_pause = None
    w._utility_timer_due = time.monotonic() + seconds
    return f"Timer set for {seconds} seconds."


def pause_timer(w):
    due = getattr(w, "_utility_timer_due", None)
    paused = getattr(w, "_utility_timer_pause", None)
    if due is not None:
        w._utility_timer_pause = max(0, due - time.monotonic())
        w._utility_timer_due = None
    elif paused is not None:
        w._utility_timer_due = time.monotonic() + paused
        w._utility_timer_pause = None


def weather_allowed(db):
    return db.get("weather_enabled", False) and not db.get("offline", False) and not db.get("private", False)


def request_weather(city, cancel, fetch=None):
    def get(endpoint, parameters):
        with urlopen(endpoint + "?" + urlencode(parameters), timeout=8) as response:
            return json.loads(response.read(100000))

    fetch = fetch or get
    if cancel.is_set():
        return None
    locations = fetch("https://geocoding-api.open-meteo.com/v1/search",
                      {"name": city, "count": 1, "language": "en"}).get("results", [])
    if not locations:
        raise ValueError("No location matched. Try a city and country.")
    if cancel.is_set():
        return None
    location = locations[0]
    forecast = fetch("https://api.open-meteo.com/v1/forecast",
                     {"latitude": location["latitude"], "longitude": location["longitude"],
                      "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
                      "timezone": "auto"})
    attribution_location = ", ".join(part for part in (location.get("name"), location.get("country")) if part)
    return {"location": attribution_location, "current": forecast["current"],
            "units": forecast["current_units"], "saved": time.time()}


def weather_text(report, cached=False):
    current, units = report["current"], report["units"]
    temperature = f"{current['temperature_2m']} {units['temperature_2m']}"
    humidity = f"{current['relative_humidity_2m']}{units['relative_humidity_2m']}"
    wind = f"{current['wind_speed_10m']} {units['wind_speed_10m']}"
    stamp = current["time"].replace("T", " ")
    return f"{report['location']} · {stamp}{' (cached)' if cached else ''}\n{temperature} · Humidity {humidity} · Wind {wind}"


def qr_png(content):
    """Encode text as a PNG. Use the installed npm encoder in offline previews."""
    import io
    if not content.strip() or len(content.encode()) > 1000:
        raise ValueError("Enter QR content between 1 and 1,000 UTF-8 bytes.")
    output=io.BytesIO()
    try:
        import qrcode
    except ImportError:
        import json,os,subprocess
        from pathlib import Path
        from PIL import Image
        node=Path(os.environ["ProgramFiles"])/"nodejs"
        module=node/"node_modules/npm/node_modules/qrcode-terminal/vendor/QRCode"
        if not (module/"index.js").is_file():
            raise ValueError("Install qrcode in the project environment.")
        script="""const QR=require(process.argv[1]);
const code=new QR(-1,1);
code.addData(require('fs').readFileSync(0).toString('latin1'));
code.make();
process.stdout.write(JSON.stringify(code.modules));"""
        proc=subprocess.run([str(node/"node.exe"),"-e",script,str(module)],
                            input=content.encode(),capture_output=True,timeout=8,
                            creationflags=subprocess.CREATE_NO_WINDOW)
        if proc.returncode:raise ValueError("QR encoding failed. Try shorter text.")
        rows=json.loads(proc.stdout)
        size=len(rows)+8
        img=Image.new("1",(size,size),1)
        for y,row in enumerate(rows,4):
            for x,black in enumerate(row,4):
                if black:img.putpixel((x,y),0)
        img.resize((size*8,size*8),Image.Resampling.NEAREST).save(output,format="PNG")
    else:
        qrcode.make(content).save(output,format="PNG")
    return output.getvalue()


def page(w):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import (
        QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
        QLabel, QLineEdit, QListWidget, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
    )

    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.addWidget(QLabel("Utilities"))
    tabs = QTabWidget()
    layout.addWidget(tabs)

    def tab(title):
        child = QWidget()
        form = QFormLayout(child)
        tabs.addTab(child, title)
        return form

    def action(form, label, callback):
        button = QPushButton(label)
        button.clicked.connect(callback)
        form.addRow(button)

    def display(label, callback):
        try:
            label.setText(str(callback()))
        except (ValueError, ArithmeticError, OSError, ImportError) as error:
            label.setText(str(error))

    maths = tab("Calculator and units")
    expression = QLineEdit()
    expression.setPlaceholderText("(12 + 8) / 4")
    answer = QLabel()
    maths.addRow("Expression", expression)
    expression.returnPressed.connect(lambda: display(answer, lambda: calculate_for(w, expression.text())))
    action(maths, "Calculate", lambda: display(answer, lambda: calculate_for(w, expression.text())))
    maths.addRow(answer)
    history = QListWidget()
    history.setMaximumHeight(120)
    maths.addRow("Recent calculations", history)

    def refresh_calculations():
        history.clear()
        if not w.db.get("private", False):
            history.addItems(w.db.get("calculator_history", []))

    def clear_calculations():
        w.db.set("calculator_history", [])
        refresh_calculations()

    w._refresh_calculations = refresh_calculations
    tabs.currentChanged.connect(refresh_calculations)
    refresh_calculations()
    action(maths, "Clear calculation history", clear_calculations)
    value, source, target = QLineEdit(), QComboBox(), QComboBox()
    units = [unit for group in UNIT_GROUPS for unit in group] + ["C", "F", "K"]
    source.addItems(units)
    target.addItems(units)
    converted = QLabel()
    maths.addRow("Quantity", value)
    maths.addRow("From", source)
    maths.addRow("To", target)
    action(maths, "Convert", lambda: display(converted, lambda: (
        f"{convert(float(value.text()), source.currentText(), target.currentText()):.8g} "
        f"{target.currentText()}")))
    maths.addRow(converted)

    clocks = tab("Clock and timers")
    now, remaining, stopwatch = QLabel(), QLabel(), QLabel()
    minutes = QSpinBox()
    minutes.setRange(1, 1440)
    clocks.addRow("Local time", now)
    clocks.addRow("Timer minutes", minutes)
    action(clocks, "Start timer", lambda: start_timer(w, minutes.value() * 60))
    action(clocks, "Pause or resume timer", lambda: pause_timer(w))

    def reset_timer():
        w._utility_timer_due = None
        w._utility_timer_pause = None

    action(clocks, "Reset timer", reset_timer)
    clocks.addRow("Timer", remaining)
    running_since = None
    elapsed = 0.0
    laps = QListWidget()
    laps.setMaximumHeight(140)

    def toggle_stopwatch():
        nonlocal running_since, elapsed
        if running_since is None:
            running_since = time.monotonic()
        else:
            elapsed += time.monotonic() - running_since
            running_since = None

    def reset_stopwatch():
        nonlocal running_since, elapsed
        running_since = None
        elapsed = 0.0
        laps.clear()

    def record_lap():
        if running_since is not None and laps.count() < 100:
            total = elapsed + time.monotonic() - running_since
            laps.addItem(f"Lap {laps.count() + 1} · {total:.2f} seconds")

    def stopwatch_command(verb):
        if verb == "reset":
            reset_stopwatch()
            return "Stopwatch reset."
        if (verb in ("start", "resume")) != (running_since is not None):
            toggle_stopwatch()
        return "Stopwatch running." if running_since is not None else f"Stopped at {elapsed:.1f} seconds."
    w.stopwatch = stopwatch_command
    action(clocks, "Start or pause stopwatch", toggle_stopwatch)
    action(clocks, "Reset stopwatch", reset_stopwatch)
    action(clocks, "Record lap", record_lap)
    clocks.addRow("Stopwatch", stopwatch)
    clocks.addRow("Laps", laps)

    def refresh_clocks():
        interval=100 if running_since is not None and widget.isVisible() else 1000
        if clock.interval()!=interval:clock.setInterval(interval)
        now.setText(datetime.now().astimezone().strftime("%A, %B %d, %Y %H:%M:%S %Z"))
        stamp = time.monotonic()
        due = getattr(w, "_utility_timer_due", None)
        if due is not None and due <= stamp:
            w._utility_timer_due = None
            due = None
            w.notify("Timer finished.")
            w.speak("Timer finished.")
        paused = getattr(w, "_utility_timer_pause", None)
        if due is not None:
            remaining.setText(f"{math.ceil(due - stamp)} seconds remaining")
        elif paused is not None:
            remaining.setText(f"Paused · {math.ceil(paused)} seconds remaining")
        else:
            remaining.setText("Inactive")
        stopwatch.setText(f"{elapsed + (stamp - running_since if running_since is not None else 0):.1f} seconds")

    clock = QTimer(widget)
    clock.timeout.connect(refresh_clocks)
    clock.start(100)
    refresh_clocks()

    generators = tab("QR and passwords")
    qr_input, generated = QLineEdit(), QLineEdit()
    generated.setReadOnly(True)
    generated.setEchoMode(QLineEdit.EchoMode.Password)
    show = QCheckBox("Show password")
    show.toggled.connect(lambda checked: generated.setEchoMode(
        QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password))
    length, qr_status = QSpinBox(), QLabel()
    length.setRange(12, 128)
    length.setValue(24)
    generators.addRow("QR text", qr_input)

    from PySide6.QtGui import QPixmap
    preview=QLabel()
    generators.addRow(preview)
    def save_qr(save=True):
        content = qr_input.text().strip()
        from PySide6.QtCore import Qt
        data=qr_png(content)
        image=QPixmap()
        image.loadFromData(data)
        preview.setPixmap(image.scaled(210,210,Qt.KeepAspectRatio))
        if not save:return ""
        filename, _ = QFileDialog.getSaveFileName(widget, "Save QR code", "qr-code.png", "PNG image (*.png)")
        if not filename:
            return ""
        if not filename.lower().endswith(".png"):
            filename += ".png"
        from pathlib import Path
        Path(filename).write_bytes(data)
        return "QR code saved."

    action(generators, 'Preview QR', lambda: display(qr_status, lambda: save_qr(False)))
    action(generators, "Save QR code", lambda: display(qr_status, save_qr))
    generators.addRow(qr_status)
    generators.addRow("Password length", length)
    choices = QHBoxLayout()
    password_options = {}
    for label in PASSWORD_GROUPS:
        check = QCheckBox(label)
        check.setChecked(True)
        password_options[label] = check
        choices.addWidget(check)
    generators.addRow(choices)
    password_status = QLabel()

    def generate():
        try:
            selected = [label for label, check in password_options.items() if check.isChecked()]
            generated.setText(password(length.value(), selected))
            password_status.clear()
        except ValueError as error:
            password_status.setText(str(error))

    action(generators, "Generate password", generate)
    generators.addRow(password_status)
    generators.addRow(generated)
    generators.addRow(show)

    clipboard = QApplication.clipboard()
    clip = tab("Clipboard")
    capture = QCheckBox("Keep up to 20 recent text items")
    capture.setChecked(w.db.get("clipboard_enabled", False))
    clip.addRow(capture)
    retention_hours = QSpinBox()
    retention_hours.setRange(1, 168)
    retention_hours.setValue(w.db.get("clipboard_retention_hours", 24))
    clip.addRow("Retention (hours)", retention_hours)
    listing = QListWidget()
    clip.addRow(listing)

    def refresh_clipboard():
        listing.clear()
        if not w.db.get("private", False):
            listing.addItems([item["text"] for item in clipboard_history(w.db)])

    def update_capture(checked):
        w.db.set("clipboard_enabled", checked)
        if not checked:
            w.db.set("clipboard_history", [])
        refresh_clipboard()

    def clipboard_changed():
        if getattr(w,"exiting",False) or getattr(w,"paused",False) or not w.db.get("clipboard_enabled",False) or w.db.get("private",False):
            return
        mime = clipboard.mimeData()
        if mime is not None and mime.hasText():
            formats = [name.lower() for name in mime.formats()]
            if any("concealed" in name or "password" in name for name in formats):
                return
            if generated.text() and generated.text() == clipboard.text():
                return
            record_clipboard(w.db, clipboard.text())
        refresh_clipboard()

    def clear_clipboard():
        w.db.set("clipboard_history", [])
        refresh_clipboard()

    def copy_selected(item):
        if not w.db.get("private", False):
            clipboard.setText(item.text())

    capture.toggled.connect(update_capture)
    def update_retention(hours):
        w.db.set("clipboard_retention_hours", hours)
        refresh_clipboard()

    retention_hours.valueChanged.connect(update_retention)
    clipboard.dataChanged.connect(clipboard_changed)
    w.disconnect_clipboard=lambda:clipboard.dataChanged.disconnect(clipboard_changed)
    w.refresh_clipboard=refresh_clipboard
    listing.itemDoubleClicked.connect(copy_selected)
    action(clip, "Clear clipboard history", clear_clipboard)
    retention = QTimer(widget)
    retention.timeout.connect(refresh_clipboard)
    retention.start(60000)
    tabs.currentChanged.connect(refresh_clipboard)
    refresh_clipboard()

    weather = tab("Weather")
    consent = QCheckBox("Allow weather lookups to send the entered city to Open-Meteo")
    consent.setChecked(w.db.get("weather_enabled", False))
    consent.toggled.connect(lambda checked: w.db.set("weather_enabled", checked))
    weather.addRow(consent)
    city = QLineEdit()
    city.setPlaceholderText("City, country")
    city.setMaxLength(100)
    weather.addRow("Location", city)
    forecast = QLabel()
    forecast.setWordWrap(True)

    def update_weather():
        if w.db.get("private", False):
            forecast.setText("Weather is unavailable in private mode.")
            return
        query = city.text().strip()
        if not query:
            forecast.setText("Enter a city and country.")
            return
        cache = w.db.get("weather_cache", {})
        cached = cache.get(query.casefold())
        if consent.isChecked() and cached and (
                w.db.get("offline", False) or time.time() - cached["saved"] < 900):
            forecast.setText(weather_text(cached, cached=True))
            return
        if not weather_allowed(w.db):
            forecast.setText("Enable weather and go online to look up this location.")
            return
        forecast.setText("Fetching current conditions…")

        def work(cancel, emit):
            try:
                return request_weather(query, cancel)
            except (OSError, ValueError, KeyError, TypeError) as error:
                return f"Weather lookup failed. {error}"

        def done(result):
            if not weather_allowed(w.db):
                return
            if isinstance(result, dict):
                current_cache = w.db.get("weather_cache", {})
                current_cache[query.casefold()] = result
                recent = sorted(current_cache.items(), key=lambda pair: pair[1]["saved"], reverse=True)
                w.db.set("weather_cache", dict(recent[:10]))
            if city.text().strip() != query:
                return
            if isinstance(result, dict):
                forecast.setText(weather_text(result))
            elif cached:
                forecast.setText(weather_text(cached, cached=True))
            else:
                forecast.setText(result or "Weather request cancelled.")

        w.run(work, done)

    city.returnPressed.connect(update_weather)
    action(weather, "Get current conditions", update_weather)
    weather.addRow(forecast)
    attribution = QLabel(
        '<a href="https://open-meteo.com/">Weather by Open-Meteo</a> · '
        '<a href="https://www.geonames.org/">Location data by GeoNames</a>')
    attribution.setOpenExternalLinks(True)
    weather.addRow(attribution)
    return widget
