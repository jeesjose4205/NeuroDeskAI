import ctypes as ct
import os, platform, shutil, time
from collections import deque
from datetime import timedelta
from .design import *

class Memory(ct.Structure):
    _fields_=[("size",ct.c_ulong),("load",ct.c_ulong)]+[(f"n{i}",ct.c_ulonglong) for i in range(7)]

def memory():
    m=Memory()
    m.size=ct.sizeof(m)
    if not ct.windll.kernel32.GlobalMemoryStatusEx(ct.byref(m)):
        raise OSError("Cannot read physical memory.")
    return m.n0,m.n1,m.load

def cpu_times():
    a,b,c=[ct.c_ulonglong() for _ in range(3)]
    if not ct.windll.kernel32.GetSystemTimes(ct.byref(a),ct.byref(b),ct.byref(c)):
        raise OSError("CPU counters are unavailable")
    return a.value,b.value+c.value

class Monitor:
    def __init__(self):
        self.last=cpu_times()
        self.net=None
        self.history=deque(maxlen=90)
        self.alerts=set()
        self.streak={}
        self.sent={}
        self.network=None
        self.values=[]
        self.detail=""
        self.sample()

    def sample(self):
        idle,total=cpu_times()
        prev,base=self.last
        self.last=idle,total
        cpu=round(100*(1-(idle-prev)/(total-base)),1) if total>base else None
        ram,free,load=memory()
        disk=shutil.disk_usage(os.environ["SystemDrive"]+"/")
        power=(ct.c_ubyte*12)()
        ok=ct.windll.kernel32.GetSystemPowerStatus(power)
        battery=power[2] if ok and power[2]<=100 else None
        remaining=int.from_bytes(bytes(power)[4:8],"little")
        self.values=[cpu,load,battery,round(disk.used*100/disk.total,1)]
        if cpu is not None:self.history.append((cpu,load))
        gb=1024**3
        ac=("AC power" if power[0]==1 else "On battery") if ok else "Power unknown"
        if battery is not None and remaining<0xffffffff: ac+=f" • {remaining//60} min remaining"
        self.detail=(f"RAM   {(ram-free)/gb:.2f} GB used   /   {ram/gb:.2f} GB total   •   {free/gb:.2f} GB available\n"
                     f"System drive   {disk.free/gb:.1f} GB free   /   {disk.total/gb:.1f} GB   •   {ac}")
        return self.text()

    def text(self):
        return "    ·    ".join(k+" "+v for k,v in zip(("CPU","RAM","Battery","Disk"),self.labels()))

    def labels(self):
        return ["N/A" if x is None else f"{x}%" for x in self.values]

    def processes(self,cancel,emit):
        if cancel.is_set():return ""
        try:
            import psutil as ps
        except ImportError:
            return "Install psutil via setup for process and network details."
        if cancel.is_set():return ""
        t=time.monotonic()
        n=ps.net_io_counters()
        rate="Sampling throughput…"
        if n and self.net:
            start,prev=self.net
            rate=f"Download   {(n.bytes_recv-prev.bytes_recv)/(t-start)/1024:.1f} KiB/s     Upload   {(n.bytes_sent-prev.bytes_sent)/(t-start)/1024:.1f} KiB/s"
        first=self.net is None
        if n:self.net=t,n
        rows=[]
        for p in ps.process_iter():
            if cancel.is_set(): return ""
            try:
                if p.pid:
                    with p.oneshot():
                        rows.append((p.name(),p.memory_info().rss/1048576,p.cpu_percent()/os.cpu_count()))
            except ps.Error:pass
        freq=ps.cpu_freq()
        lines=[platform.platform(),f"{platform.processor()}   •   {ps.cpu_count(False)} cores   •   {os.cpu_count()} threads",
               f"{freq.current:.0f} MHz" if freq else "Frequency unavailable",
               f"Uptime   {timedelta(seconds=int(time.time()-ps.boot_time()))}   •   {len(rows)} processes",rate,
               "Active adapters   "+", ".join(k for k,v in ps.net_if_stats().items() if v.isup)]
        for i,name,unit in [(1,"Memory","MiB"),(2,"CPU","%")]:
            lines+=["",name+"   /   Top processes"]
            if first and i==2:
                lines.append("Waiting for a second CPU sample...")
                continue
            lines.extend(f"{r[0]:32} {r[i]:7.1f} {unit}" for r in sorted(rows,key=lambda r:-r[i])[:6])
        return "\n".join(lines)

    def update(self,w):
        self.sample()
        for l,t in zip(w.metrics,self.labels()):l.setText(t)
        w.system.setText(self.text()+"\n"+self.detail)
        w.chart.update()
        if not w.db.get("proactive",True):return
        for k,x,limit,tip in zip(("CPU","RAM","Battery","Disk"),self.values,(95,90,20,95),
                                  ("Check busy processes.","Close unused tabs before loading AI.","Connect power.","Review large files.")):
            threshold=w.db.get(k,limit)
            if x is None:continue
            self.alert(w,k,x<=threshold if k=="Battery" else x>=threshold,f"{k} at {x}%. {tip}")
        self.alert(w,"full",self.values[2]==100,"Your laptop is fully charged.")
        if getattr(w,"tick_count",1)%30==0:
            online=bool(ct.windll.wininet.InternetGetConnectedState(ct.byref(ct.c_ulong()),0))
            if self.network is not None and self.network!=online:
                self.alert(w,"network"+str(online),True,"Windows reports network "+("restored." if online else "disconnected."),1)
                self.alerts.discard("network"+str(not online))
            self.network=online
            upcoming=[x for x in w.db.get("reminders",[]) if x["status"]=="pending" and 540<x["due"]-time.time()<=600]
            self.alert(w,"soon",bool(upcoming),"You have a reminder in about ten minutes.",1)

    def alert(self,w,key,condition,message,samples=3):
        if not condition:
            self.alerts.discard(key)
            self.streak[key]=0
            return
        self.streak[key]=self.streak.get(key,0)+1
        now=time.monotonic()
        if self.streak[key]<samples or key in self.alerts or quiet(w.db):return
        if now-self.sent.get(key,-1e9)<60*w.db.get("alert_cooldown",30):return
        self.sent[key]=now
        self.alerts.add(key)
        w.notify(message)
        if w.db.get("spoken_alerts",False) and not w.session.busy() and not w.session.active:
            w.speak(message)


def quiet(db):
    start,end=db.get("quiet_start",22),db.get("quiet_end",7)
    hour=time.localtime().tm_hour
    return db.get("focus",False) or (start<=hour<end if start<=end else hour>=start or hour<end)

class Chart(QWidget):
    def __init__(self,monitor):
        super().__init__()
        self.monitor=monitor
        self.setMinimumHeight(165)
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor("#2b3d58"))
        for i in range(5):
            y=int((self.height()-6)*i/4)+3
            p.drawLine(0,y,self.width(),y)
        for j,col in enumerate(("#22d3ee","#9381ff")):
            p.setPen(QPen(QColor(col),2))
            data=self.monitor.history
            p.drawPolyline(QPolygonF([QPointF(self.width()*i/max(12,len(data)-1),3+(1-v[j]/100)*(self.height()-6)) for i,v in enumerate(data)]))
        p.end()

def page(w):
    page,l=panel("card")
    l.addWidget(label("CPU   /   Cyan                 Memory   /   Violet","accent"))
    w.chart=Chart(w.monitor)
    l.addWidget(w.chart)
    w.system=label()
    l.addWidget(w.system)
    w.processes=QPlainTextEdit()
    w.processes.setReadOnly(True)
    w.processes.setMinimumHeight(285)
    w.processes.setFont(QFont("Consolas",10))
    l.addWidget(w.processes)
    return page
