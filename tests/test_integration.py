import importlib.util, os, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from app.design import QApplication, QLockFile, QTimer, QWizard, QPushButton, QMessageBox, ACTIONS, QInputDialog
from app.store import Store
from app import search, desktop, preferences, router, ai_docs, ai_local, tasks, monitor
from app.window import Window

class Storage(unittest.TestCase):
    def test_job_stream_and_cancel(self):
        from app.desk_dev import stream_project
        import sys
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
            lines=[]
            cancel=threading.Event()
            args=[sys.executable,"-B","-u","-c"]
            status=stream_project(args+["print(42)"],folder,cancel,lines.append,check=True)
            self.assertIn("code 0",status)
            self.assertEqual(lines,["42"])
            status=stream_project(args+["import time;print('ready');time.sleep(5)"],folder,cancel,lambda line:cancel.set())
            self.assertIn("cancelled",status)

    def test_qr_png(self):
        from app.utilities import qr_png
        import io
        from PIL import Image
        with Image.open(io.BytesIO(qr_png("https://example.org/hello"))) as qr:
            self.assertEqual(qr.format,"PNG")
            self.assertEqual(qr.width,qr.height)
            self.assertEqual(len(qr.getcolors()),2)

    def test_scanned_pdf(self):
        from PIL import Image, ImageDraw, ImageFont
        with tempfile.TemporaryDirectory() as td:
            image=Image.new("RGB",(1150,350),"white")
            draw=ImageDraw.Draw(image)
            draw.text((75,100),"Local document 123",font=ImageFont.truetype("C:/Windows/Fonts/arial.ttf",76),fill="black")
            path=Path(td)/"scanned.pdf"
            image.save(path,format="PDF",resolution=144)
            self.assertIn("Local document 123",ai_docs.read(path,threading.Event(),str))

    def test_approval_detects_same_size_edit(self):
        from app.desk_dev import script_command,script_record
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
            script=Path(folder)/"approved.py"
            script.write_text("print(1)")
            stat=script.stat()
            approval=script_record(script,folder)
            script.write_text("print(2)")
            os.utime(script,ns=(stat.st_atime_ns,stat.st_mtime_ns))
            with self.assertRaisesRegex(ValueError,"script changed"):
                script_command(script,approval)

    def test_persist_backup(self):
        with tempfile.TemporaryDirectory() as td:
            db=Store(td)
            db.set("name","Mira")
            tasks.add_reminder(db,"Read",time.time()+100)
            db.backup(db.root/"copy.sqlite")
            with self.assertRaises(FileExistsError):db.backup(db.root/"copy.sqlite")
            db.close()
            db=Store(td)
            self.assertEqual(db.get("name"),"Mira")
            self.assertEqual(db.get("reminders")[0]["title"],"Read")
            db.close()

    def test_lock(self):
        with tempfile.TemporaryDirectory() as td:
            path=td+"/lock"
            a,b=QLockFile(path),QLockFile(path)
            self.assertTrue(a.tryLock(0))
            self.assertFalse(b.tryLock(0))
            a.unlock()

    def test_search_and_documents(self):
        with tempfile.TemporaryDirectory(dir=".") as td:
            root=Path(td).resolve()
            (root/"sub").mkdir()
            path=root/"sub"/"source.txt"
            ai_docs.export(path,"First line")
            self.assertEqual(ai_docs.read(path,threading.Event(),str),"First line")
            args=root,[root],".TXT",0,1
            event=threading.Event()
            self.assertEqual(search.scan(*args,event,str)[0][0],str(path))
            event.set()
            self.assertFalse(search.scan(*args,event,str))

    def test_pdf(self):
        from PySide6.QtGui import QFontDatabase
        app=QApplication.instance() or QApplication([])
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
        with tempfile.TemporaryDirectory() as td:
            a,b,c=[Path(td)/f"{x}.pdf" for x in "abc"]
            ai_docs.export(a,"Example")
            ai_docs.combine([a,a],b,threading.Event())
            ai_docs.combine([b],c,threading.Event(),(2,2))
            self.assertIn("Example",ai_docs.read(c,threading.Event(),str))
            self.assertEqual(ai_docs.read(b,threading.Event(),str).count("Example"),2)
            before=c.read_bytes()
            with self.assertRaises(ValueError):
                ai_docs.combine([a],c,threading.Event(),(2,3))
            self.assertEqual(c.read_bytes(),before)
            cancel=threading.Event()
            cancel.set()
            ai_docs.combine([a],c,cancel)
            self.assertEqual(c.read_bytes(),before)
            a.write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError,"password"):
                ai_docs.read(a,threading.Event(),str)

    def test_docx_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"sample.docx"
            ai_docs.export(path,"Notes\nExample 123")
            self.assertIn("Example 123",ai_docs.read(path,threading.Event(),str))

class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Store(self.tmp.name)
        self.db.set("low",True)
        self.w=Window(self.db,True)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.quit()
        from PySide6.QtCore import QCoreApplication,QEvent
        self.w.deleteLater()
        self.w.floating.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
        self.app.processEvents()
        self.db.close()
        self.tmp.cleanup()

    def wait(self):
        until=time.monotonic()+3
        while self.w.jobs and time.monotonic()<until:
            self.app.processEvents()
            time.sleep(.01)
        self.assertFalse(self.w.jobs)

    def test_navigation(self):
        for i,b in enumerate(self.w.nav):
            b.click()
            self.app.processEvents()
            self.assertEqual(self.w.stack.currentIndex(),i)
            self.assertTrue(b.isChecked())
        self.wait()
        self.assertTrue(self.w.low)
        self.assertTrue(monitor.memory()[0]>0)
        self.assertIn("CPU",self.w.stats())

    def test_preferences_and_button_connections(self):
        from app.design import QCheckBox,QSpinBox
        w=self.w
        count=0
        for index in range(w.stack.count()):
            for button in w.stack.widget(index).findChildren(QPushButton):
                if button.isEnabled() and not button.menu():
                    count+=1
                    self.assertGreater(button.receivers("2clicked(bool)"),0,(index,button.text()))
        self.assertGreater(count,80)
        prefs=w.stack.widget(12)
        boxes={x.text():x for x in prefs.findChildren(QCheckBox)}
        for key,(text,default) in preferences.FLAGS.items():
            if key=="startup":continue
            control=boxes[text]
            value=control.isChecked()
            control.click()
            self.assertEqual(w.db.get(key),not value,key)
            control.click()
            self.assertEqual(w.db.get(key),value,key)
        for spin in prefs.findChildren(QSpinBox):
            old=spin.value()
            spin.setValue(old+1 if old<spin.maximum() else old-1)
            self.assertEqual(w.db.get(spin.objectName()),spin.value(),spin.objectName())
            spin.setValue(old)

    def test_relative_file_commands(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
            root=Path(folder)
            self.db.set("approved_roots",[folder])
            self.w.show_folder(folder)
            (root/"original.txt").write_text("temporary")
            with patch.object(desktop,"confirm",return_value=False):
                router.route(self.w,"rename file original.txt to next.txt")
                self.assertTrue((root/"original.txt").exists())
            with patch.object(desktop,"confirm",return_value=True):
                router.route(self.w,"create folder saved")
                router.route(self.w,"rename file original.txt to next.txt")
                router.route(self.w,"copy file next.txt to saved")
                self.wait()
                self.assertEqual((root/"saved/next.txt").read_text(),"temporary")
                action=router.route(self.w,"move file next.txt to saved")
                self.assertIn("already exists",action.result)
                with self.assertRaises(ValueError):router.route(self.w,"create folder ../outside")

    def test_preference_reset_keeps_content(self):
        self.db.set("notes",[{"body":"Keep"}])
        self.db.set("approved_scripts",{"script":{}})
        self.db.set("mute",True)
        self.db.reset_preferences()
        self.assertEqual(self.db.get("notes")[0]["body"],"Keep")
        self.assertIsNone(self.db.get("approved_scripts"))
        self.assertIsNone(self.db.get("mute"))

    def test_actions(self):
        w=self.w
        self.db.set("projects",[str(Path.cwd())])
        buttons={b.text():b for b in w.stack.widget(0).findChildren(QPushButton)}
        with (patch.object(desktop,"launch") as launch,patch.object(desktop,"open_path"),
              patch.object(desktop,"validated",side_effect=lambda p,*a,**kw:Path(p)),
              patch.object(desktop,"screenshot") as shot,patch.object(desktop,"confirm",return_value=False),
              patch.object(w.ai,"pick",return_value=[]),
              patch.object(QInputDialog,"getText",side_effect=[("read in 10 minutes",True),("ideas",True)])):
            for a in ACTIONS:
                w.go(0)
                buttons[a].click()
                self.assertNotEqual(w.mode,'error',a)
            self.assertEqual(launch.call_count,2)
            shot.assert_called_once()
            self.assertEqual(self.db.get("notes")[0]["body"],"ideas")
            self.assertIn("read",w.pending())
        self.wait()

    def test_commands(self):
        with patch.object(desktop,"launch") as launch:
            for verb in ("Launch","Open","Start"):
                action=router.route(self.w,verb+" Chrome")
                self.assertIn("chrome",action.result)
            self.assertEqual(launch.call_count,3)
        self.w.command("Remember that my project is called VisionPath AI")
        self.w.command("What is my project name?")
        self.assertEqual(self.w.output.text(),"VisionPath AI")
        self.w.command("calculate 2 + 7")
        self.assertEqual(self.w.output.text(),"9")
        self.w.command("open unregistered xyz")
        self.assertIn("unavailable",self.w.output.text())

    def test_safety(self):
        observed=[]
        def decline():
            dialog=self.app.activeModalWidget()
            if isinstance(dialog,QMessageBox):
                observed.append((dialog.text(), dialog.defaultButton() == dialog.button(QMessageBox.No)))
                dialog.button(QMessageBox.No).click()
        with patch.object(desktop.subprocess,"Popen") as process:
            QTimer.singleShot(0,decline)
            router.route(self.w,"shutdown")
            self.assertEqual(len(observed),1)
            self.assertIn("Shut down",observed[0][0])
            self.assertTrue(observed[0][1])
            process.assert_not_called()
        self.db.set("private",True)
        self.w.command("check battery")
        self.assertFalse(self.db.get("activity",[]))

    def test_missing_model(self):
        with patch.object(ai_local,"models",return_value=None),patch.object(self.w.ai,"enough_memory",return_value=True):
            with self.assertLogs(level='ERROR'):
                self.w.command('Explain the tides')
                self.wait()
            self.assertEqual(self.w.mode,"error")
            self.assertIn("Ollama",self.w.output.text())
            self.assertEqual(len(self.db.get("chats")[0]["messages"]),1)

    def test_similarity(self):
        from app.ml import similarity
        matches=similarity(["silver moon","silver moon","different story"])
        self.assertIn("100.0%",matches.splitlines()[0])
        self.assertIn("silver",matches)

    def test_conversation_privacy_and_render(self):
        ai=self.w.ai
        with patch.object(ai,"enough_memory",return_value=True),patch.object(ai_local,"generate",return_value="**Done**"):
            ai.ask("Public text")
            self.wait()
            self.assertIn("Done",ai.view.toPlainText())
            self.db.set("private",True)
            ai.ask("Private text")
            self.wait()
            self.assertNotIn("Private text",str(self.db.get("chats")))
            self.assertEqual(len(self.db.get("chats")),1)

    def test_disabled_microphone(self):
        self.db.set("voice",False)
        self.w.ai.listen()
        self.assertFalse(self.w.jobs)
        self.assertIn("Enable voice",self.w.output.text())

    def test_workflow_completion(self):
        self.db.set("routines",{"Study":{"steps":["notify Start work"],"trigger":"study now","enabled":True}})
        with patch.object(desktop,"confirm",return_value=True):
            self.w.command("study now")
            self.wait()
            self.assertIn("Finished Study",self.w.output.text())

    def test_region_cancel(self):
        from app.windows_controls import Region
        from app.design import QPixmap,QRect
        class Screen:
            def grabWindow(self,handle):return QPixmap(160,160)
            def geometry(self):return QRect(0,0,160,160)
        region=Region(Screen())
        QTimer.singleShot(0,region.reject)
        self.assertFalse(region.exec())
        self.assertFalse(self.w.jobs)

    def test_cancel_workflow(self):
        self.db.set("routines",{"Work":["wait 3","notify finished"]})
        with patch.object(desktop,"confirm",return_value=True):
            router.route(self.w,"run routine Work")
            self.assertTrue(self.w.jobs)
            self.w.cancel()
            self.wait()
            self.assertEqual(self.w.mode,"cancelled")

    def test_floating_and_theme(self):
        self.w.toggle_float()
        self.assertTrue(self.w.floating.isVisible())
        self.w.toggle_float()
        from app.design import QComboBox
        picker=next(x for x in self.w.stack.widget(12).findChildren(QComboBox) if x.findText("Plum")>=0)
        picker.setCurrentText("Plum")
        self.assertEqual(self.db.get("theme"),"Plum")
        self.assertIn("#16151d",self.app.styleSheet())

    def test_onboarding(self):
        def finish():
            d=self.app.activeModalWidget()
            if isinstance(d,QWizard):
                for _ in range(8):d.next()
                d.accept()
        QTimer.singleShot(10,finish)
        preferences.onboarding(self.w)
        self.assertTrue(self.db.get("onboarded"))
        self.assertEqual(self.w.stack.count(),13)
