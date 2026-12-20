"""Explicit, one-shot controls for Windows devices."""
from .design import *
from .desk_files import validated

class Region(QDialog):
    def __init__(self,screen):
        super().__init__(None,Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.capture=screen.grabWindow(0)
        if self.capture.isNull():raise RuntimeError("Windows could not capture the screen.")
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CrossCursor)
        self.box=QRubberBand(QRubberBand.Rectangle,self)
        self.start=None

    def paintEvent(self,event):
        p=QPainter(self)
        p.drawPixmap(0,0,self.capture)
        p.fillRect(self.rect(),QColor(10,15,30,75))
        p.end()

    def mousePressEvent(self,event):
        self.start=event.position().toPoint()
        self.box.setGeometry(QRect(self.start,QSize()))
        self.box.show()

    def mouseMoveEvent(self,event):
        if self.start is not None:
            self.box.setGeometry(QRect(self.start,event.position().toPoint()).normalized().intersected(self.rect()))

    def mouseReleaseEvent(self,event):
        if self.box.width()>2 and self.box.height()>2:self.accept()
        else:self.reject()

    def selected(self):
        r=self.box.geometry()
        scale=self.capture.devicePixelRatio()
        return self.capture.copy(QRectF(r.x()*scale,r.y()*scale,r.width()*scale,r.height()*scale).toRect())

def capture(w,ocr=False):
    d=Region(QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen())
    if not d.exec():return
    selection=d.selected()
    if ocr:
        from .ai_docs import ocr as recognize
        buffer=QBuffer()
        buffer.open(QIODevice.WriteOnly)
        selection.save(buffer,"PNG")
        data=bytes(buffer.data())
        def work(cancel,emit):
            from PIL import Image
            from io import BytesIO
            with Image.open(BytesIO(data)) as im:return recognize(im)
        w.go(4)
        w.run(work,w.ai.show_doc)
    else:
        name=QFileDialog.getSaveFileName(w,"Save region","region.png","PNG (*.png)")[0]
        if name and not selection.save(str(validated(name,missing=True)),"PNG"):
            raise OSError("Cannot save screenshot.")

def brightness(value,cancel,relative=False):
    import pythoncom, win32com.client
    pythoncom.CoInitialize()
    try:
        wmi=win32com.client.GetObject(r"winmgmts:\\.\root\wmi")
        if relative:
            current=next(iter(wmi.ExecQuery("SELECT * FROM WmiMonitorBrightness WHERE Active=True")))
            value=max(5,min(100,int(current.CurrentBrightness)+value))
        for device in wmi.ExecQuery("SELECT * FROM WmiMonitorBrightnessMethods WHERE Active=True"):
            if not cancel.is_set():
                method=device.Methods_("WmiSetBrightness")
                args=method.InParameters.SpawnInstance_()
                args.Properties_("Timeout").Value=1
                args.Properties_("Brightness").Value=value
                response=device.ExecMethod_("WmiSetBrightness",args)
                if response.ReturnValue==0:return f"Requested {value}% brightness."
    except Exception as exc:
        raise RuntimeError("Windows could not adjust this display's brightness.") from exc
    finally:pythoncom.CoUninitialize()
    raise RuntimeError("No compatible built-in display found.")


def endpoint_mute(value=None, *, scalar=False):
    """Read or set the default multimedia endpoint state via Windows Core Audio."""
    import ctypes as c
    from uuid import UUID
    addr=c.c_void_p
    ole=c.OleDLL("ole32")
    def guid(text):
        return (c.c_byte*16).from_buffer_copy(UUID(text).bytes_le)
    def call(ptr,index,types,*args):
        table=c.cast(ptr,c.POINTER(c.POINTER(addr))).contents
        fn=c.WINFUNCTYPE(c.c_long,addr,*types)(table[index])
        if fn(ptr,*args)<0:
            raise OSError("Windows audio endpoint unavailable.")
    devices,endpoint,volume=addr(),addr(),addr()
    # Qt initializes COM on Windows. Balance only successful initializations here.
    initialized=c.windll.ole32.CoInitializeEx(None,2) in (0,1)
    try:
        ole.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"),None,1,
                             guid("A95664D2-9614-4F35-A746-DE8DB63617E6"),c.byref(devices))
        call(devices,4,[c.c_int,c.c_int,addr],0,1,c.byref(endpoint))
        call(endpoint,3,[addr,c.c_ulong,addr,addr],
             guid("5CDF2C82-841E-4546-9722-0CF74078229A"),23,None,c.byref(volume))
        if scalar:
            if value is not None:
                if not 0 <= value <= 100:
                    raise ValueError("Choose a volume from 0 to 100.")
                call(volume,7,[c.c_float,addr],value/100,None)
            actual=c.c_float()
            call(volume,9,[addr],c.byref(actual))
            return round(actual.value*100)
        if value is not None:
            call(volume,14,[c.c_int,addr],int(value),None)
        muted=c.c_int()
        call(volume,15,[addr],c.byref(muted))
        return bool(muted.value)
    finally:
        for ptr in (volume,endpoint,devices):
            if ptr:call(ptr,2,[])
        if initialized:ole.CoUninitialize()


def foreground():
    import win32gui, win32process, psutil
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        raise ValueError("No foreground application.")
    pid = win32process.GetWindowThreadProcessId(hwnd)[1]
    return hwnd, psutil.Process(pid).name().lower(), win32gui.GetWindowText(hwnd)


def shortcut(w, key):
    import win32api, win32gui
    from .desktop import confirm
    hwnd, exe, title = foreground()
    system = {"show desktop":(0x5B,68), "minimize all windows":(0x5B,77),
              "show all open applications":(0x5B,9),"switch to the previous application":(18,9)}
    browser = {"open new tab":(17,84),"open a new tab":(17,84),"close this tab":(17,87),
               "close youtube":(17,87),"browser back":(18,37),"browser forward":(18,39),
               "refresh the page":(17,82),"scroll down":(34,),"scroll up":(33,),
               "enter fullscreen":(122,), "exit fullscreen":(27,), "mute video":(77,),
               "play the next video":(16,78)}
    if key in browser:
        if exe not in ("brave.exe","chrome.exe","msedge.exe","firefox.exe"):
            raise ValueError("Bring your browser to the foreground first.")
        if key in ("close youtube","mute video","play the next video") and "youtube" not in title.lower():
            raise ValueError("Bring YouTube to the foreground first.")
        if key.startswith("close") and not confirm(w,"Close the current tab?\n"+title):
            return "Cancelled."
        if foreground() != (hwnd,exe,title):
            raise ValueError("The active tab changed. Try again.")
        keys=browser[key]
    elif key in system:
        keys=system[key]
    else:
        code = 11 if key.startswith("next") else 12 if key.startswith("previous") else 47 if key.startswith(("pause","wait")) else 46
        win32gui.PostMessage(hwnd,0x319,hwnd,code << 16)
        return "Media request sent."
    pressed=[]
    try:
        for vk in keys:
            win32api.keybd_event(vk,0,0,0)
            pressed.append(vk)
    finally:
        for vk in reversed(pressed):
            win32api.keybd_event(vk,0,2,0)
    return "Shortcut sent."
