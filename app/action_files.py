"""Scoped operations on named Windows folders and recent session objects."""
import ctypes
from dataclasses import dataclass, field
from pathlib import Path
import re
import subprocess
import time
from uuid import UUID
from threading import Event

from . import desktop, desk_files as fs, ai_docs

KNOWN = {
    "desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641",
    "downloads": "374DE290-123F-4565-9164-39C4925E467B",
    "documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
    "pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB",
    "music": "4BD8D571-6D19-48D3-BE97-422220080E43",
    "videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC",
}
TYPES = {"folder": "", "directory": "", "file": ".txt", "text file": ".txt",
         "python file": ".py", "word document": ".docx", "excel spreadsheet": ".xlsx",
         "excel sheet": ".xlsx", "pdf": ".pdf", "markdown file": ".md"}
FOLDER_KINDS = "folder|directory|subfolder"
FILE_KINDS = r"(?:text |python |markdown )?file|word document|excel (?:sheet|spreadsheet)|pdf"
CREATE = (r"(?:create|make|add)(?: me)? (?:an? |the )?(?:new )?"
          r"(?P<kind>{kind})"
          r"(?: (?P<detail>.+))?")
LOCATION = r"(?:on|in|inside|under|at)(?: of)? (?:my |the )?"
REFERENCE = r"(?:it|this|that|here|(?:this|that|the current) folder|the folder i just created)"
OPEN = r"open (?:my |the )?(?:desktop|downloads|documents(?: folder)?|pictures|music|videos|that folder|this folder|folder i just created|that file|it in notepad)"
EDIT = (r"(?P<verb>rename|copy|move|delete|remove|recycle|compress) "
        r"(?P<object>it|(?:that|this) (?:file|folder))(?: (?:to|into) (?P<dest>.+))?")
WRITE = r"(?:write|append) (?P<body>.+?) (?:inside|in|to|into) (?:it|that file|this file)"


@dataclass
class Result:
    action_id: str
    response: str
    status: str = "DISPATCHED"
    verified: bool = False
    target: str = ""
    parameters: dict = field(default_factory=dict)
    error: str = ""
    intent: str = ""

    def __post_init__(self):
        self.intent = self.intent or self.action_id


def known_folder(key):
    guid = ctypes.create_string_buffer(UUID(KNOWN[key]).bytes_le)
    out = ctypes.c_wchar_p()
    hr = ctypes.windll.shell32.SHGetKnownFolderPath(guid, 0, None, ctypes.byref(out))
    if hr or not out.value:
        raise OSError(f"Windows could not locate {key}.")
    try:
        return Path(out.value)
    finally:
        ctypes.windll.ole32.CoTaskMemFree(out)


def ask(w, action, question, callback):
    w.session.context["pending"] = (time.monotonic() + 60, callback)
    return Result(action, question, "WAITING_FOR_INPUT")


def remember(w, path, root):
    ctx = w.session.context
    kind = "folder" if path.is_dir() else "file"
    ctx.update(last_object=kind, recent=(path, root, fs.file_signature(path)[:2]))
    ctx[kind] = str(path)
    if kind == "folder":
        ctx["active_dir"] = ctx["recent"]


def recent(w, key="recent"):
    entry = w.session.context.get(key)
    if not entry:
        raise ValueError("Which file or folder? Create or select one first.")
    path, root, identity = entry
    fs.validated(path, [root])
    if fs.file_signature(path)[:2] != identity:
        raise ValueError("That item has changed. Select it again.")
    return path, root


def location(w, text):
    key = re.sub(r"^(?:create it |use |on |in |inside )*(?:my |the )?| instead$", "", text.lower()).strip()
    key = key.removesuffix(" folder") if key.endswith(" folder") and key[:-7] in KNOWN else key
    if key in KNOWN:
        path = fs.validated(known_folder(key))
        if not path.is_dir():
            raise ValueError("That Windows folder is unavailable.")
        return path, path
    if key in ("here", "this folder", "current folder") and not w.session.context.get("active_dir"):
        path = w.current_folder()
        if path:
            folder = fs.validated(path, desktop.roots(w))
            return folder, folder
    if re.fullmatch(REFERENCE, key) or key in ("current folder", "folder i just created"):
        return recent(w, "active_dir" if key != "it" else "recent")
    matches = {Path(p) for p in desktop.roots(w) + w.db.get("projects", [])
               if Path(p).name.casefold() == key}
    if len(matches) != 1:
        raise ValueError("Name a Windows personal folder or a unique approved folder.")
    folder = fs.validated(matches.pop())
    return folder, folder


def parse_create(match):
    kind = match["kind"].lower()
    detail = re.sub(r"(?:^| )for me$", "", match["detail"] or "", flags=re.I)
    if kind == "subfolder":
        kind = "folder"
        if not re.search(LOCATION, detail, re.I):
            detail += " inside this folder"
    content = ""
    parts = re.split(r"\b(?:containing|with columns|with text) ", detail, 1, flags=re.I)
    if len(parts) == 2:
        detail, content = parts
    detail = detail.strip()
    name, place = detail, ""
    before = re.fullmatch(LOCATION + r"(.+?)(?: (?:called|named) (.+))?", detail, re.I)
    if before:
        place, name = before[1], before[2] or ""
    elif not (detail.startswith('"') and detail.endswith('"')):
        after = re.fullmatch(r"(.+?) " + LOCATION + "(.+)", detail, re.I)
        if after:
            name, place = after[1], after[2]
    return kind, name, place, content


def create(w, kind, name="", place="", content=""):
    action = "folder.create" if not TYPES[kind] else "file.create"
    name = re.sub(r"^(?:called|named|(?:call|name) it) ", "", name, flags=re.I).strip().strip('"')
    if not name:
        title = "folder" if action == "folder.create" else "file"
        return ask(w, action, f"What should I name the {title}, {w.db.get('address','Sir')}?",
                   lambda value: create(w, kind, value, place, content))
    if not fs.safe_component(name) or len(name) > 180 or name.lower() == "desktop.ini":
        raise ValueError("Use a valid Windows name without path separators.")
    if not place:
        def choose(value):
            if value.lower() == "change the name":
                return create(w, kind, "", "", content)
            return create(w, kind, name, value, content)
        return ask(w, action, "Where should I create it?", choose)
    folder, root = location(w, place)
    ext = TYPES[kind]
    if ext:
        suffix = Path(name).suffix.lower()
        if not suffix:
            name += ext
        elif suffix not in TYPES.values() or (kind != "file" and suffix != ext):
            raise ValueError("Use a matching TXT, MD, PY, DOCX, XLSX or PDF extension.")
        else:
            ext = suffix
    path = fs.destination_path(folder, name, [root])
    if path.exists():
        raise FileExistsError(f"{name} already exists. Choose a different name.")
    if not ext:
        if content:
            raise ValueError("Specify a file for that content.")
        path.mkdir()
        valid = path.is_dir()
    elif ext in (".pdf", ".docx", ".xlsx"):
        ai_docs.export(path, content, exclusive=True)
        valid = path.is_file() and path.stat().st_size > 0
    else:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(content)
        valid = path.is_file() and path.read_text(encoding="utf-8") == content
    if not valid:
        raise OSError("I couldn't verify the created item.")
    remember(w, path, root)
    where = "on your desktop" if place.casefold().endswith("desktop") else "in " + folder.name
    return Result(action, f"I've created {name} {where}.", "SUCCESS", True, str(path),
                  {"name": name, "location": str(folder)})


def open_item(w, m):
    key = m[0].lower().removeprefix("open ")
    if key in ("it", "it in notepad", "that file", "that folder", "the folder i just created"):
        path, root = recent(w, "active_dir" if "folder" in key else "recent")
    else:
        path, root = location(w, key)
    if key=="that file" and not path.is_file():
        raise ValueError("Select a file first.")
    if key.endswith("in notepad"):
        if path.suffix.lower() not in (".txt", ".md", ".py") or not path.is_file():
            raise ValueError("Select a text file first.")
        subprocess.Popen([str(desktop.app_executable(w,"notepad")), str(path)])
    elif path.is_dir() or path.suffix.lower() in (".txt",".md",".pdf",".docx",".xlsx"):
        desktop.open_path(path)
    else:
        raise ValueError("Open code as text in Notepad.")
    remember(w, path, root)
    return Result("item.open", "Opening " + path.name + ".", target=str(path))


def write(w, m):
    path, root = recent(w)
    if w.session.context.get("last_object")!="file" or not path.is_file() or path.suffix.lower() not in (".txt", ".md", ".py"):
        raise ValueError("Choose a text file first.")
    if path.stat().st_size and not m[0].lower().startswith("append "):
        raise ValueError("The file isn't empty. Say append to keep its contents.")
    data = m["body"].encode("utf-8")
    with path.open("r+b") as stream:
        offset = stream.seek(0, 2)
        if offset and not m[0].lower().startswith("append "):
            raise ValueError("The file changed.")
        stream.write(data)
        stream.seek(offset)
        if stream.read() != data:
            raise OSError("Could not verify the written text.")
    return Result("file.write", "Wrote the text to " + path.name + ".", "SUCCESS", True, str(path))


def edit(w, m):
    if w.session.context.get("last_object") not in ("file","folder"):
        raise ValueError("Select the file or folder again first.")
    path, root = recent(w)
    verb = m["verb"].lower()
    obj = m["object"].lower()
    if obj != "it" and path.is_dir() != obj.endswith("folder"):
        raise ValueError("The last item is a different type. Select the intended item.")
    if path == root:
        raise ValueError("Cannot modify a root folder.")
    dest = m["dest"]
    if verb in ("delete","remove","recycle"):
        from PySide6.QtCore import QFile
        if dest or not desktop.confirm(w, f"Move this item and its contents to the Recycle Bin?\n{path}"):
            return Result("item.edit", "Cancelled.", "CANCELLED")
        recent(w)
        if not QFile(str(path)).moveToTrash() or path.exists():
            raise OSError("Could not verify recycling.")
        w.session.context.pop("recent", None)
        w.session.context.pop("file" if path.suffix else "folder", None)
        return Result("item.edit", "Moved to the Recycle Bin.", "SUCCESS", True, str(path))
    if verb == "compress":
        return compress(w,path,root)
    if not dest:
        return ask(w, "item.edit", "What new name?" if verb == "rename" else "Which destination folder?",
                   lambda value: edit_target(w, path, root, verb, value))
    return edit_target(w, path, root, verb, dest)


def edit_target(w, path, root, verb, dest):
    if recent(w) != (path, root):
        raise ValueError("The target changed.")
    if verb == "rename":
        folder, target_root = path.parent, root
        name = dest if path.is_dir() or not path.suffix or dest.lower().endswith(path.suffix.lower()) else dest + path.suffix
    else:
        folder, target_root = location(w, dest)
        name = path.name
    if name.lower() == "desktop.ini":
        raise ValueError("Reserved filename.")
    target = fs.destination_path(folder, name, [target_root])
    if target.exists():
        raise FileExistsError("That destination already exists.")
    if path.is_dir() and verb=="move" and not desktop.confirm(w,f"Move {path} and its contents to {target}?"):
        return Result("item.edit","Cancelled.","CANCELLED")
    if verb == "copy":
        if path.stat().st_size > 8 * 1024**2:
            raise ValueError("Use File Manager for large copies.")
        fs.copy_file(path, target, [root, target_root], Event())
        if not target.is_file() or target.read_bytes() != path.read_bytes():
            raise OSError("Could not verify copy.")
    else:
        # Windows rename is exclusive and fails across volumes.
        path.rename(target)
        if path.exists() or not target.exists():
            raise OSError("Could not verify move.")
    remember(w, target, target_root)
    return Result("item.edit", {"copy":"Copied", "move":"Moved", "rename":"Renamed"}[verb]
                  + " to " + target.name + ".", "SUCCESS", True, str(target))


def compress(w,path,root):
    from zipfile import ZipFile, ZIP_DEFLATED
    target=fs.destination_path(path.parent,path.name+".zip",[root])
    if target.exists():
        raise FileExistsError("Archive already exists.")
    if not desktop.confirm(w,f"Compress {path} and its contents into {target}?"):
        return Result("item.edit","Cancelled.","CANCELLED")
    def work(cancel,emit):
        pending=[path]
        count=total=0
        with target.open("xb") as output:
            with ZipFile(output,"w",ZIP_DEFLATED) as archive:
                while pending:
                    if cancel.is_set():
                        raise InterruptedError("Archive cancelled. Check the partial ZIP.")
                    item=fs.validated(pending.pop(),[root])
                    count+=1
                    if count>5000:
                        raise ValueError("Archive limit reached. Check the partial ZIP.")
                    relative=item.relative_to(path.parent).as_posix()
                    if item.is_dir():
                        archive.writestr(relative+"/",b"")
                        for child in item.iterdir():
                            if len(pending)+count>=5000:
                                raise ValueError("Archive too large. Check the partial ZIP.")
                            pending.append(child)
                    elif item.is_file():
                        total+=item.stat().st_size
                        if total>1024**3:
                            raise ValueError("Archive exceeds 1 GiB. Check the partial ZIP.")
                        with item.open("rb") as src,archive.open(relative,"w") as dst:
                            fs.copy_stream(src,dst,cancel)
        with ZipFile(target) as archive:
            if len(archive.infolist())!=count or archive.testzip():
                raise OSError("Archive verification failed.")
        return Result("item.edit","Created "+target.name+".","SUCCESS",True,str(target))
    def done(result):
        w.last_result=result
        w.session.answer(result.response)
    w.run(work,done)
    return Result("item.edit","Archiving "+path.name+".")


def batch(w,m):
    text=m["items"]
    split=re.split(" "+LOCATION,text,1,flags=re.I)
    names=re.split(r",\s*(?:and )?| and ",split[0],flags=re.I)
    number=m["count"]
    if number and not number.isdigit():
        number=str("zero one two three four five six seven eight nine ten".split().index(number.lower()))
    if not 2<=len(names)<=10 or (number and int(number)!=len(names)):
        raise ValueError("Specify two to ten folder names matching the count.")
    def apply(place):
        parent,root=location(w,place)
        paths=[fs.destination_path(parent,name,[root]) for name in names]
        if len(set(paths))!=len(paths) or any(p.exists() for p in paths):
            raise ValueError("One or more names are repeated or already exist.")
        if not desktop.confirm(w,"Create these folders?\n"+"\n".join(map(str,paths))):
            return Result("folder.batch","Cancelled.","CANCELLED")
        made=[]
        for path in paths:
            try:
                fs.validated(path,[root],missing=True).mkdir()
                if not path.is_dir():
                    raise OSError("Creation could not be verified.")
                made.append(path.name)
            except (OSError,ValueError) as exc:
                return Result("folder.batch",f"Created {len(made)} folders. Stopped at {path.name}.",
                              "PARTIALLY_COMPLETED" if made else "FAILED",error=str(exc))
        w.session.context.pop("recent",None)
        return Result("folder.batch",f"Created {len(made)} folders in {parent.name}.","SUCCESS",True,str(parent))
    return apply(split[1]) if len(split)==2 else ask(w,"folder.batch","Where should I create them?",apply)
