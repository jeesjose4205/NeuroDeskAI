import math
from pathlib import Path
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import *

ROOT = Path(__file__).resolve().parents[1]
PAGES = "Dashboard|JARVIS|JARVIS Voice|File Manager|Documents|System Monitor|Tasks & Reminders|Automations|Developer Tools|JARVIS Memory|Utilities|Activity History|Settings".split("|")
ACTIONS = "Open VS Code|Open Browser|Take Screenshot|Find File|System Check|Create Reminder|Read PDF|Start Coding|Open Downloads|New Note".split("|")
GLYPHS = "E80F E8BD E720 E8B7 E8A5 E9D9 E9D5 E945 E943 E7EE E90F E81C E713".split()

def label(text="", role=""):
    x=QLabel(text)
    x.setObjectName(role)
    x.setTextFormat(Qt.PlainText)
    return x

def btn(text, fn, role=""):
    b=QPushButton(text)
    b.setObjectName(role)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda checked=False: fn())
    return b

def row(*items):
    r=QHBoxLayout()
    for x in items:
        if x is None: r.addStretch()
        elif isinstance(x,QLayout): r.addLayout(x)
        else: r.addWidget(x)
    return r

def panel(role="card"):
    f=QFrame()
    f.setObjectName(role)
    l=QVBoxLayout(f)
    l.setContentsMargins(16,14,16,14)
    l.setSpacing(9)
    return f,l

def icon(code):
    pm=QPixmap(30,30)
    pm.fill(Qt.transparent)
    p=QPainter(pm)
    p.setPen(QColor("#abc6ff"))
    p.setFont(QFont("Segoe MDL2 Assets",14))
    p.drawText(pm.rect(),Qt.AlignCenter,chr(int(code,16)))
    p.end()
    return QIcon(pm)

def theme(mode):
    css="""
    QWidget {color:#ecf2ff; font: 10pt 'Segoe UI';}
    QMainWindow,QDialog,QWidget#base,QScrollArea,QTabWidget::pane,QStackedWidget,QScrollArea > QWidget > QWidget,QWizardPage {background:#090f1d;border:0;}
    QFrame#rail,QMenu,QToolTip {background:#10192b;border:1px solid #23314a;}
    QFrame#card {background:#131f34;border:1px solid #223450;border-radius:16px;}
    QFrame#hero {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #19284a,stop:0.55 #121e39,stop:1 #231e45);border:1px solid #354978;border-radius:20px;}
    QLabel[role=title],QLabel#title {font:600 16pt 'Segoe UI';}
    QLabel#big {font:600 21pt 'Segoe UI';}
    QLabel#sub {color:#a3b6d4;font:9pt 'Segoe UI';}
    QLabel#accent {color:#63e2ec;font:600 9pt 'Segoe UI';}
    QPushButton,QToolButton,QTabBar::tab,QHeaderView::section {background:#1c2b45;border:1px solid #2c4061;border-radius:8px;padding:7px 11px;}
    QPushButton#nav {text-align:left;background:transparent;border:0;padding:8px;color:#b9cbe6;}
    QPushButton:hover,QPushButton#nav:hover,QMenu::item:selected {background:#28395d;}
    QPushButton#nav:checked,QTabBar::tab:selected {background:#293965;color:white;border-left:3px solid #7e88ff;}
    QPushButton#primary {background:#5554dc;border:1px solid #817bff;color:white;font-weight:600;}
    QPushButton#primary:hover {background:#706bff;}
    QPushButton:disabled {color:#8090a9;}
    QLineEdit,QTextEdit,QPlainTextEdit,QAbstractItemView,QAbstractSpinBox,QComboBox,QTextBrowser {background:#0c1528;border:1px solid #2c4061;padding:6px;border-radius:7px;selection-background-color:#4756ab;}
    QLineEdit:focus,QTextEdit:focus {border:1px solid #788aff;}
    QScrollBar:vertical {background:#10192b;width:10px;}
    QScrollBar::handle:vertical {background:#394868;min-height:30px;border-radius:5px;}
    QMenu::item {padding:7px 14px;}
    QGroupBox {border:1px solid #304363;margin-top:12px;padding-top:16px;}
    QGroupBox::title {subcontrol-origin:margin;}
    QProgressBar {border:0;background:#202f4a;text-align:center;}
    QProgressBar::chunk {background:#4756ab;}
    """
    if mode == "Daylight":
        return css + """
        QWidget {color:#172845;}
        QMainWindow,QDialog,QWidget#base,QScrollArea,QTabWidget::pane,QStackedWidget,QScrollArea > QWidget > QWidget,QWizardPage { background:#edf5ff; }
        QFrame#card,QFrame#rail,QMenu,QToolTip,QFrame#hero {background:#f9fcff;border:1px solid #c1d6eb;}
        QLineEdit,QTextEdit,QPlainTextEdit,QAbstractItemView,QAbstractSpinBox,QComboBox,QTextBrowser {background:white;color:#172845;}
        QPushButton,QToolButton,QTabBar::tab,QHeaderView::section {background:#daeaff;color:#18355c;}
        QPushButton#nav,QLabel#sub,QLabel#accent {color:#24567d;}
        QPushButton:hover,QPushButton#nav:hover,QMenu::item:selected {background:#bdeafa;}
        QPushButton#nav:checked,QTabBar::tab:selected,QPushButton#primary {background:#324794;color:white;}
        """
    return css if mode=="Midnight" else css.replace("#090f1d","#16151d").replace("#131f34","#242132").replace("#10192b","#201e2c").replace("#5554dc","#8147bd").replace("#293965","#533779")

class Orb(QWidget):
    def __init__(self,w):
        super().__init__()
        self.w=w
        self.phase=0
        self.setMinimumSize(90,90)
        self.clock=QTimer(self)
        self.clock.timeout.connect(self.step)

    def sync(self):
        self.clock.stop()
        if self.isVisible() and not self.window().isMinimized() and self.w.db.get("animate",True):
            self.clock.start((175 if self.w.low else 100) if self.w.mode in ("idle","muted","standby","disabled","paused") else 42)
        self.update()

    def showEvent(self,e): self.sync()
    def hideEvent(self,e): self.clock.stop()
    def step(self):
        self.phase+=self.clock.interval()/1000
        self.update()

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.rect().center())
        s=min(self.width(),self.height())/220
        p.scale(s,s)
        t=self.phase
        mode=self.w.mode
        if mode=="follow up listening":mode="listening"
        if mode=="waiting for input":mode="thinking"
        c=QColor(dict(listening="#19ebff",completed="#38f5ad",error="#ff537b",muted="#64748b",
                      speaking="#34ebec",thinking="#ab8bff",standby="#4084c5",disabled="#69809e").get(mode,"#569cff"))
        r=59+4*math.sin(t*(7 if mode=="speaking" else 2))
        g=QRadialGradient(0,0,109)
        for a,k in [(0,195),(.55,88),(1,0)]:
            c.setAlpha(k)
            g.setColorAt(a,c)
        p.setBrush(g)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(),109,109)
        c.setAlpha(255)
        g=QRadialGradient(-16,-25,94)
        for a,k in [(0,"#d5fbff"),(.21,c),(.52,"#514fec"),(.78,"#151955"),(1,c)]:g.setColorAt(a,QColor(k))
        p.setBrush(g)
        p.setPen(QPen(c,1.4))
        p.drawEllipse(QPointF(),r,r)
        p.setBrush(Qt.NoBrush)
        p.save()
        p.rotate(t*(16 if mode in ("idle","standby","disabled") else 86))
        for i in range(5):
            p.rotate(36)
            p.setPen(QPen(QColor(140,175,255,125),1))
            p.drawEllipse(QPointF(),87,53+9*math.sin(t+i))
            p.setPen(QPen(c,4,Qt.SolidLine,Qt.RoundCap))
            p.drawPoint(QPointF(87,0))
        p.restore()
        if mode in ("thinking","executing","wake detected","listening"):
            p.setPen(QPen(c,2.5,Qt.SolidLine,Qt.RoundCap))
            radius=86+(20*(t%1) if mode=="wake detected" else 10*self.w.amplitude)
            for i in range(3):
                p.drawArc(QRectF(-radius,-radius,2*radius,2*radius),int(16*(120*i-110*t)),880)
        if mode in ("listening","speaking"):
            p.setPen(QPen(Qt.white,3,Qt.SolidLine,Qt.RoundCap))
            for i in range(-7,8):
                h=2+26*(self.w.levels[i+7] if mode=="listening" else .6*abs(math.sin(t*9+i)))
                p.drawLine(QPointF(5*i,h),QPointF(5*i,-h))
        p.end()

def scroll(widget):
    a=QScrollArea()
    a.setWidgetResizable(True)
    a.setWidget(widget)
    a.setFrameShape(QFrame.NoFrame)
    return a

def dashboard(w):
    page,v=panel("base")
    hero,h=panel("hero")
    w.greeting=label("","big")
    w.status=label("Idle","accent")
    w.orb=Orb(w)
    w.orb.setFixedSize(194,174)
    w.output=label("Try “Show my pending tasks” or “Check RAM”.","sub")
    w.transcript=label("","sub")
    w.transcript.setWordWrap(True)
    w.wake_label=label("Microphone off","accent")
    w.output.setWordWrap(True)
    w.output.setTextInteractionFlags(Qt.TextSelectableByMouse)
    w.output.setMaximumHeight(68)
    col=QVBoxLayout()
    col.addLayout(row(label("JARVIS","title"),None,w.status))
    col.addWidget(w.greeting)
    col.addWidget(w.wake_label)
    col.addWidget(w.transcript)
    col.addWidget(w.output)
    h.addLayout(row(col,w.orb))
    w.input=QLineEdit()
    w.input.setPlaceholderText("Ask Jarvis anything…")
    w.input.setMinimumHeight(42)
    def send():
        text=w.input.text()
        w.input.clear()
        w.command(text)
    w.input.returnPressed.connect(send)
    mic=btn("Activate Jarvis",lambda:w.ai.listen())
    mic.setIcon(icon("E720"))
    h.addLayout(row(mic,w.input,btn("Send",send,"primary"),btn("Stop",w.cancel)))
    v.addWidget(hero)
    w.metrics=[]
    cards=row()
    for title in ("CPU","Memory","Battery","Storage"):
        f,l=panel()
        x=label("—","title")
        l.addWidget(label(title,"sub"))
        l.addWidget(x)
        cards.addWidget(f,1)
        w.metrics.append(x)
    v.addLayout(cards)
    w.actions=QGridLayout()
    def refresh():
        while w.actions.count():w.actions.takeAt(0).widget().deleteLater()
        for i,a in enumerate(w.db.get("quick",ACTIONS)):
            b=btn(a,lambda a=a:w.quick(a))
            b.setIcon(icon("E943 E774 E722 E721 E9D9 E823 E8B7 E756 E896 E70B".split()[ACTIONS.index(a)]))
            w.actions.addWidget(b,i//4,i%4)
    def customize():
        d=QDialog(w)
        d.setWindowTitle("Quick actions")
        l=QVBoxLayout(d)
        boxes=[]
        for a in ACTIONS:
            c=QCheckBox(a)
            c.setChecked(a in w.db.get("quick",ACTIONS))
            boxes.append(c)
            l.addWidget(c)
        l.addWidget(btn("Save",d.accept))
        if d.exec():
            w.db.set("quick",[c.text() for c in boxes if c.isChecked()])
            refresh()
    v.addLayout(row(label("Quick actions","title"),None,btn("Customize",customize)))
    v.addLayout(w.actions)
    refresh()
    w.summary=label("","sub")
    w.summary.setWordWrap(True)
    v.addWidget(w.summary)
    v.addStretch()
    return page

def shell(w):
    w.setWindowTitle("NeuroDesk AI")
    w.setWindowIcon(QIcon(str(ROOT/"assets/logo.svg")))
    base=QWidget()
    base.setObjectName("base")
    w.setCentralWidget(base)
    layout=QHBoxLayout(base)
    layout.setContentsMargins(0,0,0,0)
    rail,l=panel("rail")
    l.setContentsMargins(9,14,9,10)
    l.setSpacing(4)
    logo=btn("",lambda:w.go(0),"nav")
    logo.setIcon(w.windowIcon())
    logo.setIconSize(QSize(32,32))
    brand=label("NeuroDesk AI")
    brand.setStyleSheet('font:600 14pt "Segoe UI"')
    l.addLayout(row(logo,brand))
    w.nav=[]
    for i,title in enumerate(PAGES):
        b=btn(title,lambda i=i:w.go(i),"nav")
        b.setCheckable(True)
        b.setIcon(icon(GLYPHS[i]))
        b.setIconSize(QSize(22,22))
        b.setToolTip(title)
        l.addWidget(b)
        w.nav.append(b)
    l.addStretch()
    w.badge=label("Local tools ready","accent")
    l.addWidget(w.badge)
    side=scroll(rail)
    layout.addWidget(side)
    def collapse(small):
        side.setFixedWidth(78 if small else 225)
        brand.setVisible(not small)
        w.badge.setVisible(not small)
        for b in w.nav:b.setText("" if small else b.toolTip().replace("&","&&"))
        w.db.set("small",small)
    collapse(w.db.get("small",False))
    w.title=label("","title")
    w.time=label("","sub")
    w.engine=label("Local","accent")
    menu=btn("",lambda:collapse(not w.db.get("small",False)))
    menu.setIcon(icon("E700"))
    profile=QPushButton("Profile")
    options=QMenu(profile)
    for name,fn in [("Preferences",lambda:w.go(12)),("Floating assistant",w.toggle_float),("Exit",w.quit)]:
        options.addAction(name,fn)
    profile.setMenu(options)
    top=row(menu,w.title,None,w.time,w.engine)
    for code,i in [("EA8F",11),("E713",12)]:
        b=btn("",lambda i=i:w.go(i))
        b.setIcon(icon(code))
        b.setToolTip(PAGES[i])
        top.addWidget(b)
    top.addWidget(profile)
    w.stack=QStackedWidget()
    body=QVBoxLayout()
    body.setContentsMargins(7,12,14,5)
    body.addLayout(top)
    body.addWidget(w.stack)
    layout.addLayout(body,1)
