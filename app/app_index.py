"""Read Windows launch metadata. Never use speech as a command line."""
import os
import re
import json
import subprocess
import time
from difflib import get_close_matches
from pathlib import Path
from . import desktop, desk_dev
from .action_files import Result, ask

# Only registered Store IDs and argument-free shortcuts. No script input.
_INVENTORY = r"""
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$ws = New-Object -ComObject WScript.Shell
$dirs = 'StartMenu','CommonStartMenu','DesktopDirectory','CommonDesktopDirectory'
foreach ($dir in $dirs) {
  $root = [Environment]::GetFolderPath($dir)
  if (!$root) { continue }
  Get-ChildItem -LiteralPath $root -Filter *.lnk -File -Recurse:($dir -like '*StartMenu') -ErrorAction SilentlyContinue |
    ForEach-Object {
      try {
        $s = $ws.CreateShortcut($_.FullName)
        if (!$s.Arguments -and $s.TargetPath -like '*.exe') {
          @($_.BaseName,$s.TargetPath,$_.FullName,$s.IconLocation) | ConvertTo-Json -Compress
        }
      } catch {}
    }
}
Get-StartApps -ErrorAction SilentlyContinue | Where-Object { $_.AppID -like '*!*' } |
  ForEach-Object { @($_.Name,$_.AppID,'','') | ConvertTo-Json -Compress }
"""
STORE = re.compile(r"[\w.-]+_[A-Za-z0-9]{13}![\w.-]+")
BLOCK = desktop.CRITICAL | set(("cmd powershell powershell_ise pwsh wscript cscript mshta rundll32 "
    "regsvr32 msiexec reg taskkill shutdown diskpart python pythonw bash wsl wt conhost").split())


def normalize(value):
    return re.sub(r"[\W_]+", " ", value.casefold()).strip()


def allowed(path):
    p = Path(path)
    return (p.is_absolute() and not p.anchor.startswith("\\\\") and p.suffix.lower()==".exe"
            and p.stem.lower() not in BLOCK and p.name.lower() not in BLOCK
            and not re.search(r"(?i)unins|install|setup|updater|unwise",p.stem)
            and p.is_file())


def paths():
    import winreg as reg
    base = r"Software\Microsoft\Windows\CurrentVersion\App Paths"
    for hive in (reg.HKEY_CURRENT_USER, reg.HKEY_LOCAL_MACHINE):
        for view in (reg.KEY_WOW64_64KEY, reg.KEY_WOW64_32KEY):
            try:
                with reg.OpenKey(hive,base,0,reg.KEY_READ|view) as key:
                    for n in range(reg.QueryInfoKey(key)[0]):
                        try:
                            name = reg.EnumKey(key,n)
                            target = os.path.expandvars(reg.QueryValue(key,name).strip('"'))
                            yield Path(name).stem,target,"",""
                        except OSError:
                            continue
            except OSError:
                continue


def discover(db, cancel):
    rows = {}
    def add(name,target,shortcut="",icon=""):
        if not normalize(name) or re.search(r"(?i)unins|remove |install |setup",name):
            return
        if not STORE.fullmatch(target) and not allowed(target):
            return
        rows[target.casefold()] = dict(name=name,key=normalize(name),target=target,
                                       shortcut=shortcut,icon=icon or target)
    for row in paths():
        add(*row)
    for folder in db.get("app_folders",[]):
        try:
            for path in Path(folder).glob("*.exe"):
                add(path.stem,str(path))
        except OSError:
            continue
    try:
        run = subprocess.run([str(desk_dev.powershell_executable()),"-NoProfile","-NonInteractive",
                              "-Command",_INVENTORY],capture_output=True,timeout=20,
                             creationflags=subprocess.CREATE_NO_WINDOW)
        for line in run.stdout.decode("utf8","replace").splitlines():
            if cancel.is_set():
                return []
            try:
                row=json.loads(line)
                if isinstance(row,list) and len(row)==4 and all(isinstance(x,str) for x in row):
                    add(*row)
            except ValueError:
                continue
    except (OSError,subprocess.TimeoutExpired):
        pass
    for name,target in db.get("registered_apps",{}).items():
        add(name,target)
    return sorted(rows.values(),key=lambda row:row["key"])


def matches(rows, name):
    key=normalize(name)
    if not key or len(key)>100 or any(c in name for c in "\\/:"):
        return [],False
    exact=[r for r in rows if key==r["key"]]
    if exact:
        return exact,True
    subset=[r for r in rows if (" "+key+" ") in (" "+r["key"]+" ")]
    if subset:
        return subset,False
    close=get_close_matches(key,[r["key"] for r in rows],n=5,cutoff=.78)
    return [r for r in rows if r["key"] in close],False


def dispatch(w, row):
    name, target = row["name"], row["target"]
    if STORE.fullmatch(target):
        os.startfile("shell:AppsFolder\\"+target)
    elif allowed(target):
        child=subprocess.Popen([target])
        if child.poll() not in (None,0):
            raise RuntimeError("Application exited with an error.")
        w.opened_apps={k:v for k,v in getattr(w,"opened_apps",{}).items() if v.poll() is None}
        w.opened_apps[name.lower()]=child
    else:
        raise ValueError("Application no longer available. Refresh the app index.")
    w.session.context.update(app=name,provider=None,last_object='application')
    w.launch_observed(name)
    if not w.db.get("private",False):
        stats=w.db.get("app_launches",{})
        stats[target]=[time.time(),stats.get(target,[0,0])[1]+1]
        w.db.set("app_launches",stats)
    return Result("application","Opening "+name+".",target=target)


def choose(w, name, rows):
    found, exact = matches(rows,name)
    if not found:
        return Result("application","I couldn't find that application on your computer. It may be unavailable.","FAILED")
    if len(found)==1 and exact:
        return dispatch(w,found[0])
    choices=found[:5]
    def pick(value):
        key=re.sub(r"^(?:use |open )?(?:the )?| one$","",value.lower())
        for i,row in enumerate(choices):
            if key in (str(i+1),["first","second","third","fourth","fifth"][i]):
                return dispatch(w,row)
        raise ValueError("No application selected. Try opening it by its full name.")
    labels=", ".join(f"{i+1}. {row['name']}" for i,row in enumerate(choices))
    return ask(w,"application","Which application should I open? "+labels,pick)


def refresh(w, name=None):
    token=w.plan_id
    def done(rows):
        w.app_index=rows
        if token != w.plan_id:
            return
        if name:
            try:
                w.last_result=choose(w,name,rows)
                w.session.answer(w.last_result.response)
            except (ValueError,OSError,RuntimeError) as exc:
                w.failure(exc)
        else:
            w.session.answer(f"Found {len(rows)} application targets.")
    w.run(lambda cancel,emit:discover(w.db,cancel),done)
    return Result("apps.refresh","Checking installed applications.")
