import ctypes, logging, sys, threading, time, traceback
from datetime import datetime
from .design import *
from . import monitor, desktop, tasks, utilities, ml, router, search, preferences
from .intelligence import Intelligence
from .conversation import Conversation, State
from . import commands

class Window(QMainWindow):
    dispatch=Signal(object)
    def __init__(self,db,testing=False):
        super().__init__()
        self.db=db
        self.testing=testing
        self.app_index=[] if testing else None
        self.low=db.get("low",monitor.memory()[0]<=8*1024**3)
        self.mode="idle"
        from collections import deque
        self.levels=deque([0.]*15,maxlen=15)
        self.amplitude=0.
        self.jobs={}
        self.paused=self.exiting=False
        self.compute_lock=threading.Lock()
        self.dispatch.connect(self.deliver,Qt.QueuedConnection)
        self.monitor=monitor.Monitor()
        self.ai=Intelligence(self)
        self.session=Conversation(self)
        self.plan_id=0
        self.pending_dialog=None
        QApplication.instance().setStyleSheet(theme(db.get("theme","Midnight")))
        shell(self)
        self.floating=preferences.Floating(self)
        self.tray=QSystemTrayIcon(self.windowIcon(),self)
        self.shortcuts=[]
        self.statusBar().setSizeGripEnabled(False)
        pages=[dashboard(self),self.ai.chat(),self.ai.voice(),search.page(self),self.ai.documents(),
               monitor.page(self),tasks.page(self),desktop.workflows(self),desktop.developer(self),
               desktop.memory(self),utilities.page(self),self.activity(),preferences.settings(self)]
        for page in pages:
            page.setMinimumSize(page.minimumSizeHint())
            self.stack.addWidget(scroll(page))
        self.resize(1200,760)
        self.restoreGeometry(QByteArray.fromHex(db.get("geometry","").encode()))
        self.go(0)
        self.time.setText(datetime.now().strftime('%a, %d %b   %H:%M'))
        self.tick_count=0
        self.pulse=QTimer(self)
        self.pulse.timeout.connect(self.tick)
        self.pulse.start(1000)
        self.tick()
        self.state('Idle')
        if not testing:
            preferences.tray(self)
            self.keys()
            self.ai.detect()
            if db.get("float",False):self.floating.show()
            self.session.start()
            QTimer.singleShot(1500,self.startup_greeting)

    def activity(self):
        p,l=panel()
        self.history=QListWidget()
        self.history.addItems(self.db.get("activity",[]))
        l.addLayout(row(label("Recent activity","title"),None,btn("Clear",lambda:self.clear("activity",[],self.history.clear))))
        l.addWidget(self.history)
        return p

    def clear(self,key,default,callback):
        if desktop.confirm(self,"Clear "+key.replace("_"," ")+"? This cannot be undone."):
            self.db.set(key,default)
            callback()

    def log(self,message):
        if self.db.get("private",False):return
        # Avoid saving free-form command parameters in the event log.
        if utilities.SENSITIVE.search(message):message="Sensitive event hidden"
        item=datetime.now().strftime("%d %b  %H:%M   ")+message[:145]
        items=([item]+self.db.get("activity",[]))[:self.db.get("retention",150)]
        self.db.set("activity",items)
        self.history.clear()
        self.history.addItems(items)

    def notify(self,text):
        if not text:return
        text=str(text)
        self.reply(text)
        self.statusBar().showMessage(text[:150],9000)
        if self.mode=='error':self.ai.caption.setText(text[:200])
        self.log("Reminder due" if "reminder:" in text.lower() else "Notification  /  "+self.title.text())
        if self.tray.isVisible() and self.db.get("notifications",True):
            self.tray.showMessage("NeuroDesk AI",text[:250])

    def reply(self,text):
        if hasattr(self.ai,"action_reply") and self.stack.currentIndex()==1:
            self.ai.action_reply.setText(text[:320])
            self.ai.action_reply.show()
        self.last_answer=text
        self.output.setText(text[:230])
        self.floating.response.setPlainText(text[:4000])

    def level(self,value):
        self.amplitude=min(1.,max(0.,value))
        self.levels.append(self.amplitude)
        self.ai.meter.setValue(round(self.amplitude*100))
    def state(self,name):
        if name=="Idle":
            name="Standby" if self.session.ready else "Disabled"
            if self.paused:name="Paused"
            elif self.db.get("mute",False):name="Muted"
        self.mode=State(name.lower()).value
        mic = "Microphone off"
        if self.session.ready:
            mic = "Mic active  ·  Say Hey Jarvis" if not self.session.active else "Mic active  ·  Conversation"
        elif self.mode=="listening":mic="Mic active"
        elif self.db.get("deep_sleep",False):mic="Deep sleep  ·  Resume in tray"
        self.wake_label.setText(mic)
        summary="JARVIS  ·  "+name.title()+"  ·  "+mic
        self.status.setText("●   "+name.upper())
        self.floating.caption.setText(summary)
        self.tray.setToolTip("NeuroDesk AI  ·  "+summary)
        if hasattr(self,"tray_status"):self.tray_status.setText(summary)
        self.ai.chat_status.setText(summary)
        self.ai.meter.setFormat(name.title())
        self.ai.meter.setTextVisible(True)
        self.orb.sync()
        self.floating.orb.sync()
        if self.mode in ("completed","error","cancelled"):
            QTimer.singleShot(2500,lambda: self.state("Idle") if self.mode==name.lower() and not self.exiting else None)

    def sync_options(self):
        for key,control in self.options.items():
            value=self.db.get(key)
            if value is None and key=="wake_enabled":value=False
            if value is None:continue
            with QSignalBlocker(control):
                if isinstance(control,QCheckBox):control.setChecked(value)
                elif isinstance(control,QLineEdit):control.setText(value)
                elif isinstance(control,QComboBox):control.setCurrentText(value)
                elif isinstance(control,QSpinBox):control.setValue(value)

    def toggle_mic(self):
        self.db.set("mic_muted",not self.db.get("mic_muted",False))
        self.sync_options()
        self.session.configure()

    def resume_assistant(self):
        self.db.set("deep_sleep",False)
        self.sync_options()
        self.session.configure()

    def set_paused(self,value):
        self.paused=value
        if value:self.cancel()
        self.session.configure()

    def clear_context(self):
        self.cancel()
        self.ai.selector.setCurrentIndex(-1)
        self.last_answer=""
        self.transcript.clear()
        self.floating.heard.clear()
        self.reply("Context cleared.")

    def startup_greeting(self):
        if self.exiting or not self.db.get("greet",False) or QApplication.activeModalWidget():return
        hour=datetime.now().hour
        part="morning" if hour<12 else "afternoon" if hour<18 else "evening"
        count=sum(item["status"]=="pending" for item in self.db.get("reminders",[]))
        self.monitor.sample()
        battery=self.monitor.values[2]
        greeting=f"Good {part}, {self.db.get('name','Jees')}. You have {count} pending tasks."
        if battery is not None:greeting+=f" Battery is at {battery} percent."
        self.reply(greeting)
        if not monitor.quiet(self.db):self.speak(greeting)

    def ai_status(self,text):
        self.badge.setText(text)
        self.engine.setText(text+("  ·  Offline mode" if self.db.get("offline",False) else ""))
        if hasattr(self,"setup_status"):self.setup_status.setText(text)

    def go(self,i):
        current=self.stack.currentIndex()
        if current>=0 and current!=i and not getattr(self,"retracing",False):
            self.session.history=(self.session.history+[current])[-30:]
            self.session.future.clear()
        if self.statusBar().currentMessage() == getattr(self,"selection_hint",None):
            self.statusBar().clearMessage()
        if i!=5 and getattr(self,"sampling",None) in self.jobs:
            self.sampling.set()
        self.title.setText(PAGES[i])
        for j,b in enumerate(self.nav):b.setChecked(j==i)
        self.stack.setCurrentIndex(i)
        if i==0:self.refresh()
        if i==5:self.sample()
        if i==6:self._refresh_tasks()
        if i==9:self.refresh_memory()
        if i==10:self.refresh_clipboard()

    def refresh(self):
        now=datetime.now()
        part="morning" if now.hour<12 else "afternoon" if now.hour<18 else "evening"
        name=self.db.get("name","").strip()
        self.greeting.setText("How can I help you, "+self.db.get("address","Sir")[:18]+"?")
        recent=self.db.get("activity",[])[:2]
        self.summary.setText(self.pending().splitlines()[0][:100]+"\n"+ml.suggest(self)+"\n"+"\n".join(recent))

    def sample(self):
        self.monitor.update(self)
        cpu,ram,*_=self.monitor.values
        if cpu is not None:ml.observe(self,cpu,ram)
        current=getattr(self,"sampling",None)
        if self.stack.currentIndex()==5 and (current not in self.jobs or current.is_set()):
            self.sampling=self.run(self.monitor.processes,self.processes.setPlainText)

    def tick(self):
        self.tick_count+=1
        visible=self.isVisible() and not self.isMinimized()
        if visible:
            self.time.setText(datetime.now().strftime("%a, %d %b   %H:%M"))
        if self.paused:return
        if self.tick_count%5==1:
            tasks.tick(self)
            if visible and self.stack.currentIndex()==0:self.refresh()
        active=visible and self.stack.currentIndex() in (0,5)
        interval=max(self.db.get("interval",2),3 if self.low else 2) if active else 30
        if self.tick_count==1 or ((active or self.db.get("proactive",True) or (not self.low and self.db.get("background",False))) and self.tick_count%interval==0):
            self.sample()

    def stats(self):return self.monitor.sample()
    def pending(self):return tasks.pending(self)
    def launch_observed(self,name):
        ml.launch(self,name)
        self.log('Launched '+name)
    def ask_ai(self,text):self.ai.ask(text)
    def speak(self,text):self.ai.speak(text)

    def quick(self,a):
        if a in ("Create Reminder","New Note"):
            self.go(6)
            value,ok=QInputDialog.getText(self,a,"Reminder and time, e.g. Study at 7 PM" if a=="Create Reminder" else "Note text")
            if ok and value.strip():
                answer=tasks.handle(self,("remind me to " if a=="Create Reminder" else "note ")+value)
                self.notify(answer or "Try a time like 7 PM or in 20 minutes.")
        elif a=="Read PDF":
            self.go(4)
            self.ai.open_docs(self.ai.pick("PDF (*.pdf)"))
        elif a=="System Check":
            self.go(5)
        else:self.command(a)

    def command(self,text,*,voice=False):
        if not text.strip():return
        self.voice_input=voice
        if voice and not any(k in self.session.context for k in ("pending","note","dictation")):
            text=commands.correct_speech(self,text)
        commands.execute(self,text)

    def failure(self,exc):
        logging.error("%s %s",type(exc).__name__,[(x.name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
        if isinstance(exc,ImportError):message="Dependency unavailable. Run setup. "+str(exc.name or "")
        elif isinstance(exc,PermissionError):message="Access denied. Check Windows permissions and try again."
        elif isinstance(exc,(ValueError,RuntimeError,OSError)):message=str(exc)[:210]
        else:message=type(exc).__name__+" while performing the action. Check diagnostics."
        self.state("Error")
        self.notify(message)

    @Slot(object)
    def deliver(self,fn):
        if not self.exiting:fn()

    def run(self,fn,done,progress=None,*,heavy=False):
        event=threading.Event()
        if len(self.jobs)>=5 or self.exiting:
            event.set()
            if not self.exiting:self.notify("Busy. Stop a running job or try again shortly.")
            return event
        def send(value):
            if progress and not event.is_set():
                self.dispatch.emit(lambda:None if event.is_set() else progress(value))
        def finish(result,error):
            self.jobs.pop(event,None)
            if not event.is_set():
                if error is not None:self.failure(error)
                else:done(result)
        def work():
            try:
                if heavy:
                    with self.compute_lock:
                        result=None if event.is_set() else fn(event,send)
                else:result=fn(event,send)
                self.dispatch.emit(lambda:finish(result,None))
            except Exception as exc:
                self.dispatch.emit(lambda err=exc:finish(None,err))
        thread=threading.Thread(target=work,daemon=True)
        self.jobs[event]=thread
        if self.session.background:self.session.jobs.add(event)
        thread.start()
        return event

    def cancel(self):
        self.plan_id+=1
        self.session.in_plan=False
        for key in ('pending','remaining','note','dictation','expected_editor'):
            self.session.context.pop(key,None)
        if self.pending_dialog:self.pending_dialog.reject()
        for event in self.jobs:event.set()
        self.ai.stop()
        self.state("Cancelled")
        self.log("Cancelled active operations")

    def toggle_float(self):
        self.floating.setVisible(not self.floating.isVisible())
        self.db.set("float",self.floating.isVisible())

    def restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def keys(self):
        if self.testing:return
        user=ctypes.windll.user32
        for key in self.shortcuts:user.UnregisterHotKey(int(self.winId()),key)
        self.shortcuts=[]
        self.routine_keys={}
        for number,(name,record) in enumerate(desktop.saved_routines(self).items(),200):
            data=desktop.routine_record(name,record)
            shortcut=data.get("shortcut","None")
            if shortcut!="None" and data.get("enabled",True):
                if user.RegisterHotKey(int(self.winId()),number,0x4003,ord(shortcut[-1])):
                    self.shortcuts.append(number)
                    self.routine_keys[number]=name
                else:self.notify(shortcut+" unavailable for "+name)
        for i,key in ((101,'stop_key'),(100,'listen_key')):
            code=self.db.get(key,"Ctrl+Space" if i==100 else "Ctrl+Alt+Esc")
            mod,vk=preferences.KEYS[code]
            if user.RegisterHotKey(int(self.winId()),i,mod|0x4000,vk):self.shortcuts.append(i)
            else:self.notify(code+" unavailable. Choose another shortcut in Settings.")

    def nativeEvent(self,kind,message):
        from ctypes.wintypes import MSG
        msg=MSG.from_address(int(message))
        if msg.message==0x312 and msg.wParam in self.shortcuts:
            if msg.wParam==101:self.cancel()
            elif not self.paused and not QApplication.activeModalWidget():
                if msg.wParam==100:self.ai.listen()
                else:self.command("run routine "+self.routine_keys[msg.wParam])
            return True,0
        return super().nativeEvent(kind,message)

    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type()==QEvent.WindowStateChange and hasattr(self,"orb"):
            self.orb.sync()
            if self.isMinimized() and self.tray.isVisible() and self.db.get("tray",False):
                QTimer.singleShot(0,self.hide)

    def closeEvent(self,event):
        if self.tray.isVisible() and self.db.get("tray",False) and not self.exiting:
            event.ignore()
            self.hide()
        else:self.quit()

    def quit(self):
        if self.exiting:return
        self.exiting=True
        self.plan_id+=1
        worker_audio=self.session.disconnect()
        for timer in self.findChildren(QTimer):timer.stop()
        if hasattr(self,"disconnect_clipboard"):self.disconnect_clipboard()
        if not getattr(self,"resetting",False):
            self.db.set("geometry",bytes(self.saveGeometry().toHex()).decode())
        for event in self.jobs:event.set()
        self.ai.stop()
        for key in self.shortcuts:ctypes.windll.user32.UnregisterHotKey(int(self.winId()),key)
        self.tray.hide()
        self.floating.hide()
        self.hide()
        for worker in list(self.jobs.values()):worker.join(.35)
        if worker_audio:worker_audio.worker.join(.6)
        if not self.testing:QApplication.quit()
