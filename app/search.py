import time
from .design import *
from . import desktop as desk

def scan(folder,roots,query,minimum,days,cancel,emit):
    queue=[desk.validated(folder,roots)]
    results=[]
    count=0
    while queue and len(results)<2000:
        directory=queue.pop()
        if cancel.is_set():break
        try:
            for f in desk.validated(directory,roots).iterdir():
                if cancel.is_set() or len(results)>=2000:break
                try:
                    desk.validated(f,roots)
                    count+=1
                    if count%100==0:emit(f"Checked {count} entries…")
                    if f.is_dir():
                        queue.append(f)
                    elif query.casefold() in f.name.casefold():
                        info=f.stat()
                        if info.st_size>=minimum*1048576 and (not days or time.time()-info.st_mtime<=days*86400):
                            results.append((str(f),info.st_size,info.st_mtime))
                except (OSError,ValueError):continue
        except (OSError,ValueError):continue
    return results

def page(w):
    tabs=w.filetabs=QTabWidget()
    tabs.addTab(desk.files(w),"Manage")
    p,l=panel()
    w.query=QLineEdit()
    w.query.setPlaceholderText("File name or extension")
    size,days=QSpinBox(),QSpinBox()
    for x,unit in [(size," MiB min"),(days," days")]:
        x.setMaximum(1000000)
        x.setSuffix(unit)
    days.setSpecialValueText("All dates")
    status=label("Search returns up to 2,000 matching files.","sub")
    table=QTableWidget(0,3)
    table.setHorizontalHeaderLabels(["File","Bytes","Modified"])
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
    table.setColumnWidth(2,165)
    def done(rows):
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        for i,(path,n,t) in enumerate(rows):
            for j,x in enumerate((path,n,time.strftime("%Y-%m-%d %H:%M",time.localtime(t)))):
                item=QTableWidgetItem()
                item.setData(Qt.DisplayRole,x)
                table.setItem(i,j,item)
        table.setSortingEnabled(True)
        status.setText(f"{len(rows)} matches")
    def start():
        roots=desk.roots(w)
        if not roots:return w.notify("Approve a folder in Manage first.")
        folder,ok=QInputDialog.getItem(w,"Search","Approved folder",roots,editable=False)
        if ok:
            args=folder,roots,w.query.text(),size.value(),days.value()
            status.setText("Searching…")
            w.run(lambda c,e:scan(*args,c,e),done,status.setText)
    def reveal():
        if table.currentRow()>=0:
            f=desk.validated(table.item(table.currentRow(),0).text(),desk.roots(w))
            desk.open_path(f.parent)
    l.addLayout(row(w.query,size,days,btn("Search",start,"primary"),btn("Stop",w.cancel)))
    l.addWidget(table)
    l.addLayout(row(status,None,btn("Open containing folder",reveal)))
    tabs.addTab(p,"Find files")
    return tabs
