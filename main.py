import sys, os, time, tempfile, logging
start=time.perf_counter()
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ.setdefault(key,"2")
from app.window import Window, QApplication, QTimer, QLockFile, QMessageBox, preferences
from app.store import Store, setup_log

def main():
    smoke="--smoke" in sys.argv
    tmp=tempfile.TemporaryDirectory() if smoke else None
    app=QApplication(sys.argv)
    app.setApplicationName("NeuroDesk AI")
    app.setStyle("Fusion")
    db=Store(tmp.name if tmp else None)
    setup_log(db.root)
    lock=QLockFile(str(db.root/"instance.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.information(None,"NeuroDesk AI","Already running. Open the application from the tray.")
        db.close()
        return 1
    errors=[]
    w=Window(db,testing=smoke)
    def handle(kind,exc,tb):
        errors.append(kind.__name__)
        if not w.exiting:w.failure(exc)
    sys.excepthook=handle
    if smoke:
        w.show()
        def test():
            try:
                if w.stack.count() != 13:
                    raise RuntimeError("Page count mismatch")
                for i in range(13):
                    w.go(i)
                    if w.stack.currentIndex() != i:
                        raise RuntimeError("Navigation failed")
                w.go(0)
                w.command("check RAM")
                if w.grab().isNull() or w.mode == "error":
                    raise RuntimeError("Dashboard smoke failed")
                if not errors and os.getenv("NEURODESK_SMOKE_REPORT"):
                    with open(os.environ["NEURODESK_SMOKE_REPORT"], "x") as report:
                        report.write("13 pages OK")
                if sys.stdout:print("Shell + pages (s)",round(time.perf_counter()-start,3),errors)
            except Exception as exc:
                handle(type(exc), exc, exc.__traceback__)
            finally:
                w.quit()
                app.exit(int(bool(errors)))
        QTimer.singleShot(160,test)
    else:
        if db.get("minimized",False):w.showMinimized()
        else:w.show()
        if not db.get("onboarded",False):QTimer.singleShot(0,lambda:preferences.onboarding(w))
    app.aboutToQuit.connect(w.quit)
    result=app.exec()
    db.close()
    lock.unlock()
    logging.shutdown()
    return 1 if smoke and errors else result

if __name__=="__main__":sys.exit(main())
