import importlib.util, os, shutil, subprocess, sys, winreg
from .design import *
from . import ml, monitor

KEYS={"Ctrl+Space":(2,32),"Ctrl+Alt+Esc":(3,27),"Ctrl+Alt+N":(3,78),"Ctrl+Shift+Space":(6,32),"Ctrl+Alt+X":(3,88)}
FLAGS={"voice":("Enable push-to-talk",True),"tray":("Minimize and close to tray",False),
       "minimized":("Start minimized",False),"startup":("Start with Windows",False),
       "animate":("Animate assistant",True),"notifications":("Desktop notifications",True),
       "low":("Low RAM mode",monitor.memory()[0]<=8*1024**3),"background":("Monitor in background outside Low RAM mode",False),
       "private":("Private mode • suspend activity, voice and chat history, memory and learning",False),
       "memory":("Enable personal memory",True),"offline":("Disable model downloads and weather",False),
       "top":("Keep floating assistant on top",True)}
NUM={"CPU":(95,1,100),"RAM":(90,1,100),"Battery":(20,1,100),"Disk":(95,1,100),
     "interval":(2,2,60),"retention":(150,5,1000),"opacity":(96,35,100),"orb_size":(92,70,180)}

def autorun(value):
    args=[sys.executable] if getattr(sys,"frozen",False) else [str(Path(sys.executable).with_name("pythonw.exe")),str(ROOT/"main.py")]
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Run") as reg:
        if value:winreg.SetValueEx(reg,"NeuroDeskAI",0,winreg.REG_SZ,subprocess.list2cmdline(args))
        else:
            try:winreg.DeleteValue(reg,"NeuroDeskAI")
            except FileNotFoundError:pass

class Floating(QWidget):
    def __init__(self,w):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint)
        self.w=w
        self.setAttribute(Qt.WA_ShowWithoutActivating,True)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowFlag(Qt.WindowStaysOnTopHint,w.db.get("top",True))
        l=QVBoxLayout(self)
        l.setContentsMargins(0,0,0,0)
        self.orb=Orb(w)
        self.orb.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.orb.setToolTip("Drag to move • Click to expand")
        l.addWidget(self.orb,0,Qt.AlignCenter)
        self.card,c=panel()
        self.caption=label("JARVIS","accent")
        self.heard=label("","sub")
        self.heard.setWordWrap(True)
        self.heard.setMaximumWidth(295)
        self.response=QPlainTextEdit()
        self.response.setReadOnly(True)
        self.response.setFixedSize(295,108)
        self.line=QLineEdit()
        self.line.setPlaceholderText("Ask Jarvis anything…")
        def submit():
            w.command(self.line.text())
            self.line.clear()
        self.line.returnPressed.connect(submit)
        c.addWidget(self.caption)
        c.addWidget(self.heard)
        c.addWidget(self.response)
        c.addWidget(self.line)
        c.addLayout(row(btn("Activate Jarvis",w.ai.listen),btn("Stop",w.cancel),btn("Mic mute",w.toggle_mic)))
        c.addLayout(row(btn("Expand",w.restore),btn("Hide",w.toggle_float)))
        l.addWidget(self.card)
        self.card.hide()
        self.apply()
        self.move(*w.db.get("floating_pos",[80,80]))
        self.origin=None

    def apply(self):
        n=self.w.db.get("orb_size",92)
        self.orb.setFixedSize(n,n)
        self.setWindowOpacity(self.w.db.get("opacity",96)/100)
        self.adjustSize()
        screen=(QGuiApplication.screenAt(self.pos()) or QGuiApplication.primaryScreen()).availableGeometry()
        self.move(max(screen.left(),min(self.x(),screen.right()-self.width())),
                  max(screen.top(),min(self.y(),screen.bottom()-self.height())))
    def showEvent(self,event):self.apply()
    def mousePressEvent(self,e):
        self.origin=e.globalPosition().toPoint()
        self.start=self.pos()
    def mouseMoveEvent(self,e):
        if self.origin is not None:self.move(self.start+e.globalPosition().toPoint()-self.origin)
    def mouseReleaseEvent(self,e):
        if self.origin is None:return
        if (e.globalPosition().toPoint()-self.origin).manhattanLength()<5:
            self.card.setVisible(not self.card.isVisible())
        self.origin=None
        self.apply()
        self.w.db.set("floating_pos",[self.x(),self.y()])

def tray(w):
    if not QSystemTrayIcon.isSystemTrayAvailable():return
    menu=QMenu(w)
    def open_page(i):
        w.restore()
        w.go(i)
    for title,fn in [("Open NeuroDesk AI",w.restore),("Start listening",w.ai.listen),("Stop audio and jobs",w.cancel),
                     ("Show / hide floating assistant",w.toggle_float),("Create reminder",lambda:w.quick("Create Reminder")),
                     ("System check",lambda:w.notify(w.stats())),("Settings",lambda:open_page(12))]:
        menu.addAction(title,fn)
    w.tray_status=menu.addAction("JARVIS · Microphone off")
    w.tray_status.setEnabled(False)
    menu.addAction("Mute / unmute microphone",w.toggle_mic)
    menu.addAction("Resume from deep sleep",w.resume_assistant)
    pause=menu.addAction("Pause monitoring, hotkey and reminders")
    pause.setCheckable(True)
    pause.toggled.connect(w.set_paused)
    menu.addAction("Exit completely",w.quit)
    w.tray.setContextMenu(menu)
    w.tray.activated.connect(lambda reason:w.restore() if reason==QSystemTrayIcon.Trigger else None)
    w.tray.show()

def combo(options,current):
    b=QComboBox()
    b.addItems(list(options))
    b.setCurrentText(current)
    return b

def settings(w):
    tabs=QTabWidget()
    db=w.db
    w.options={}
    def section(title):
        p,l=panel()
        f=QFormLayout()
        l.addLayout(f)
        l.addStretch()
        tabs.addTab(p,title)
        return f
    def changed(key,value):
        if key=="startup":
            if w.testing:return
            autorun(value)
        db.set(key,value)
        if key=="theme":QApplication.instance().setStyleSheet(theme(value))
        if key=="low":w.low=value
        if key=="voice":w.session.configure()
        if key in ("animate","low"):
            w.orb.sync()
            w.floating.orb.sync()
        if key=="top":
            shown=w.floating.isVisible()
            w.floating.setWindowFlag(Qt.WindowStaysOnTopHint,value)
            if shown:w.floating.show()
        if key in ("orb_size","opacity"):w.floating.apply()
        if key.endswith("_key"):w.keys()
        if key=="offline":w.ai_status(w.badge.text())
        if key=="private":
            w.clear_context()
            w.ai.selector.setCurrentIndex(-1)
            w.refresh_clipboard()
        if key in ("memory","private"):w.refresh_memory()
    def flag(form,key):
        text,default=FLAGS[key]
        box=QCheckBox(text)
        box.setChecked(db.get(key,default))
        w.options[key]=box
        box.toggled.connect(lambda v:changed(key,v))
        form.addRow(box)
    def number(form,key,name):
        default,low,high=NUM[key]
        spin=QSpinBox()
        spin.setObjectName(key)
        spin.setRange(low,high)
        spin.setValue(db.get(key,default))
        spin.valueChanged.connect(lambda v:changed(key,v))
        form.addRow(name,spin)
    def choice(form,key,title,options,default):
        b=combo(options,db.get(key,default))
        def selected(value):
            other = {"listen_key":("stop_key","Ctrl+Alt+Esc"),"stop_key":("listen_key","Ctrl+Space")}
            if key in other and value==db.get(*other[key]):
                with QSignalBlocker(b):b.setCurrentText(db.get(key,default))
                w.notify("Choose different shortcuts for listening and stopping.")
                return
            changed(key,value)
        w.options[key]=b
        b.currentTextChanged.connect(selected)
        form.addRow(title,b)
    general=section("General")
    name=QLineEdit(db.get("name","Jees"))
    w.options["name"]=name
    name.setMaxLength(30)
    name.textChanged.connect(lambda v:db.set("name",v))
    general.addRow("Display name",name)
    choice(general,'browser','Open Browser action',['Brave','Windows default','Chrome'],'Brave')
    choice(general,"theme","Theme",["Midnight","Plum","Daylight"],"Midnight")
    for k in ("tray","minimized","startup","notifications","animate","voice","top"):flag(general,k)
    choice(general,"listen_key","Listen",KEYS,"Ctrl+Space")
    choice(general,"stop_key","Emergency stop",KEYS,"Ctrl+Alt+Esc")
    number(general,"orb_size","Floating size")
    number(general,"opacity","Opacity %")
    general.addRow(btn("Show / hide floating assistant",w.toggle_float))
    general.addRow(row(btn("Voice settings",lambda:w.go(2)),btn("Local AI settings",lambda:w.go(1))))
    def reset():
        if QMessageBox.question(w,"Reset","Reset preferences and exit? This also clears registered apps, script approvals, recent files and folder permissions. Notes, chats, tasks and routines remain.",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            if db.get("startup",False) and not w.testing:autorun(False)
            db.reset_preferences()
            w.resetting=True
            w.quit()
    general.addRow(btn("Reset preferences and exit",reset))
    perf=section("Performance")
    for k in ("low","background"):flag(perf,k)
    number(perf,"interval","Refresh interval (seconds)")
    for k in ("CPU","RAM","Battery","Disk"):number(perf,k,k+(" low %" if k=="Battery" else " high %"))
    privacy=section("Privacy")
    for k in ("memory","private","offline"):flag(privacy,k)
    number(privacy,"retention","Activity entries")
    privacy.addRow(label("Private mode still saves explicitly created tasks, notes and preferences.","sub"))
    def clear_chat():
        w.cancel()
        w.ai.chats.clear()
        w.ai.selector.clear()
        w.ai.render()
    for k,default,action in [("chats",[],clear_chat),("explicit_memories",{},lambda:w.notify("Memory cleared.")),
                            ("approved_roots",[],lambda:w.notify("Folder approvals removed."))]:
        privacy.addRow(btn("Clear "+k.replace("_"," "),lambda k=k,v=default,a=action:w.clear(k,v,a)))
    privacy.addRow(btn("Windows microphone permissions",lambda:QDesktopServices.openUrl(QUrl("ms-settings:privacy-microphone"))))
    def backup():
        path=QFileDialog.getSaveFileName(w,"Save private backup to a new file","NeuroDesk.sqlite")[0]
        if path:
            db.backup(path)
            w.notify("Backup saved.")
    privacy.addRow(btn("Back up database (unencrypted)",backup))
    privacy.addRow(label("Destructive operations and project launches always require confirmation.","sub"))
    tabs.addTab(ml.page(w),"Learning")
    about=section("Diagnostics")
    about.addRow(label("NeuroDesk AI   /   0.1.0","title"))
    total,available,_=monitor.memory()
    about.addRow("Available at launch",label(f"{available/1024**3:.2f} of {total/1024**3:.2f} GiB RAM"))
    from .ai_voice import cached as speech_cached
    cached=speech_cached("base")
    about.addRow("Whisper Base",label("Weights found" if cached else "Check cache or use Download base"))
    about.addRow(label("NeuroDesk AI project contributors • Local desktop edition","sub"))
    for pkg in "psutil win32api sounddevice faster_whisper sklearn pytesseract pypdfium2 docx qrcode".split():
        status="Missing"
        if importlib.util.find_spec(pkg):status="Detected"
        elif pkg=="sklearn":status="Portable learning backend"
        elif pkg=="pytesseract" and shutil.which("tesseract"):status="Native Tesseract"
        elif pkg=="qrcode" and (Path(os.environ["ProgramFiles"])/"nodejs/node_modules/npm/node_modules/qrcode-terminal/vendor/QRCode/index.js").is_file():status="Local QR fallback"
        about.addRow(pkg,label(status))
    for cmd in ("tesseract","ollama","git"):
        about.addRow(cmd,label(shutil.which(cmd) or "Unavailable on PATH"))
    for title,path in [("Help","docs/user_guide.md"),("Troubleshooting","docs/troubleshooting.md"),("Licenses","LICENSES.md")]:
        about.addRow(btn(title,lambda path=path:QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT/path)))))
    about.addRow(btn("Open data and logs",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(db.root)))))
    from .jarvis_settings import add_settings
    add_settings(w, tabs)
    return tabs

def onboarding(w):
    d=QWizard(w)
    d.setWindowTitle("Set up NeuroDesk AI")
    d.setWizardStyle(QWizard.ModernStyle)
    d.setButtonText(QWizard.CancelButton,"Skip setup")
    d.setPixmap(QWizard.LogoPixmap,w.windowIcon().pixmap(52,52))
    name=QLineEdit("Jees")
    name.setMaxLength(24)
    style=combo(["Midnight","Plum","Daylight"],"Midnight")
    voice=QCheckBox("Enable push-to-talk")
    voice.setChecked(True)
    w.setup_status=label(w.badge.text())
    pull=QCheckBox("Offer download after setup (about 1 GB)")
    private=QCheckBox("Use private mode")
    shortcut=combo([k for k in KEYS if k!='Ctrl+Alt+Esc'],'Ctrl+Space')
    for title,body,widget in [
        ("Welcome to NeuroDesk AI","Your local workspace. Offline commands are ready.",None),
        ("How should I greet you?","Enter a preferred name or leave blank.",name),
        ("Choose a theme","You can change this later.",style),
        ("Voice assistant","Choose your microphone and speaker on the Voice page. Background wake is off. Enable it separately in JARVIS settings.",voice),
        ("Local models","Ollama is optional. Refresh its status in JARVIS.",w.setup_status),
        ("Qwen 2.5 • 1.5B","Requires a running Ollama installation.",pull),
        ("Privacy","Clipboard capture and usage learning start disabled.",private),
        ("Listen shortcut","Ctrl+Alt+Esc stops active jobs. Pick a different shortcut for listening.",shortcut),
        ("Ready to work","Reminders require NeuroDesk to stay open or in the tray.",None)]:
        p=QWizardPage()
        p.setTitle(title)
        p.setSubTitle(body)
        l=QVBoxLayout(p)
        if widget is not None:l.addWidget(widget)
        d.addPage(p)
    accepted=d.exec()
    w.db.set("onboarded",True)
    if accepted:
        for key,value in dict(name=name.text(),theme=style.currentText(),voice=voice.isChecked(),
                              private=private.isChecked(),listen_key=shortcut.currentText()).items():w.db.set(key,value)
        QApplication.instance().setStyleSheet(theme(style.currentText()))
        w.keys()
        old=w.stack.widget(12)
        w.stack.removeWidget(old)
        old.deleteLater()
        w.stack.addWidget(scroll(settings(w)))
        w.refresh()
        if pull.isChecked():w.ai.pull()
