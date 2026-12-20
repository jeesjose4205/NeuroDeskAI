"""Qt rendering and Windows working set checks. Run with python -m tools.inspect_ui."""
import time
start=time.perf_counter()
import tempfile, ctypes, os, sys
from pathlib import Path
from app.window import QApplication, Window
from app.store import Store
from app.design import QTimer, Qt

def working_set():
    c=ctypes
    class Counters(c.Structure):
        _fields_=[("size",c.c_ulong),("faults",c.c_ulong)]+[(f"s{i}",c.c_size_t) for i in range(8)]
    stats=Counters()
    if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1),c.byref(stats),c.sizeof(stats)):
        return round(stats.s1/1048576,1)

def inspect():
    app=QApplication(sys.argv)
    app.setStyle("Fusion")
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtWidgets import QPushButton
    for name in ("segoeui","seguisb","segoeuib","segmdl2","consola"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+name+".ttf")
    tmp=tempfile.TemporaryDirectory()
    db=Store(tmp.name)
    w=Window(db,testing=True)
    w.show()
    app.processEvents()
    buttons=[b for i in range(w.stack.count()) for b in w.stack.widget(i).findChildren(QPushButton) if b.isEnabled()]
    print("Enabled page buttons",len(buttons),"without click connections",[(b.text(),b.objectName()) for b in buttons if not b.menu() and not b.receivers("2clicked(bool)")])
    print("first show seconds",round(time.perf_counter()-start,3),"working set MiB",working_set())
    folder=Path("docs/screenshots")
    folder.mkdir(parents=True,exist_ok=True)
    scale=w.devicePixelRatioF()
    for width,height in [(1366,768),(1920,1080)]:
        w.resize(round(width/scale),round((height-72)/scale))
        for i in range(13):
            w.go(i)
            app.processEvents()
            screen=w.grab()
            if i in (0,1,2,3,4,5,6,7,8,9,10,11,12) and width==1366 and not (i==5 and w.processes.toPlainText()):
                screen.save(str(folder/f"{i}-{scale}.png"))
            overflow=w.stack.currentWidget().horizontalScrollBar().maximum()
            if overflow:print(width,i,"horizontal scrolling",overflow)
    w.go(0)
    before=time.process_time()
    t=time.perf_counter()
    QTimer.singleShot(4000,app.quit)
    app.exec()
    print("Scale",scale,"working set after navigation MiB",working_set(),"CPU seconds",round(time.process_time()-before,3),"over",round(time.perf_counter()-t,2))
    w.quit()
    db.close()

if __name__=="__main__":inspect()
