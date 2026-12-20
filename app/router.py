from dataclasses import dataclass, field
import re
from . import desktop, tasks, utilities, ml
from .design import *

@dataclass
class Action:
    intent:str
    description:str
    parameters:dict=field(default_factory=dict)
    confidence:float=1.
    permissions:tuple=()
    status:str="pending"
    result:str=""
    error:str=""

def route(w,text):
    text=text.strip()
    key=" ".join(text.casefold().split())
    action=Action("command",key.split(" ")[0])
    def finish(intent,result="",permissions=()):
        action.intent=intent
        action.result=result
        action.permissions=permissions
        action.status="completed" if result else "dispatched"
        return action
    if key in ("cancel","stop","stop speaking","cancel task","cancel listening"):
        w.cancel()
        action.status="cancelled"
        return action
    if key in ("capture region","read screen region"):
        from .windows_controls import capture
        capture(w,key.startswith("read"))
        return finish("screen",permissions=("one-time capture",))
    brightness=re.fullmatch(r"(?:set )?brightness(?: to)? (\d{1,3})%?",key)
    if brightness:
        value=int(brightness[1])
        if not 5<=value<=100:return finish("clarify","Choose brightness between 5 and 100 percent.")
        from .windows_controls import brightness as adjust
        w.run(lambda cancel,emit:adjust(value,cancel),w.notify)
        return finish("brightness",permissions=("display",))
    if re.match(r"^(?:how (?:do i|can i|should i|would i|to)|explain how|tell me how|what is a|what is an)\b",key):
        w.ask_ai(text)
        return finish("local chat")
    custom=desktop.routine_trigger(w,key)
    if custom:
        desktop.routine(w,custom)
        return finish("workflow")
    if key in ("open","start","launch","close","find","remind me","remember","create reminder"):
        return finish("clarify","What should I "+key+"?")
    if re.fullmatch(r"(?:(?:check|show|show my|what is my) )?(?:ram|cpu|battery|storage|disk|memory|system check)(?: usage| status)?\??",key):
        return finish("system",w.stats())
    if key in ("new note","create note","take note"):
        w.quick("New Note")
        return finish("note")
    if key in ("read pdf","read document","open pdf"):
        w.quick("Read PDF")
        return finish("document")
    if key.startswith(("find file","search files","find my file")):
        query=re.sub(r"^(find (my )?file|search files)( for)?\s*","",text,flags=re.I)
        w.go(3)
        w.filetabs.setCurrentIndex(1)
        w.query.setText(query)
        w.query.setFocus()
        return finish("find","Choose an approved folder and start the search.")
    operation=re.fullmatch(r"(create folder|open folder|open file|copy file|move file|rename file)\s+(.+)",text,re.I)
    if operation:
        from .desk_files import validated, destination_path, move_file, copy_file
        verb,argument=operation.groups()
        verb=verb.lower()
        roots=desktop.roots(w)
        directory=w.current_folder()
        w.go(3)
        w.filetabs.setCurrentIndex(0)
        if not directory:
            return finish("clarify","Select an approved folder in Manage and repeat the command.")
        parent=validated(directory,roots)
        def path(value,missing=False):
            relative=Path(value.strip().strip('"'))
            return validated(relative if relative.is_absolute() else parent/relative,roots,missing=missing)
        if verb in ("create folder","open folder","open file"):
            target=path(argument,verb=="create folder")
            action.parameters={"path":str(target)}
            if verb=="create folder":
                if not desktop.confirm(w,f"Create folder?\n{target}"):
                    return finish("files","Creation cancelled.")
                target.mkdir()
                w.show_folder(parent)
                return finish("files","Created "+target.name,("folder write",))
            if verb=="open file":
                if not target.is_file():return finish("clarify","Choose a regular file.")
                desktop.confirm_open_file(w,target)
            else:
                if not target.is_dir():return finish("clarify","Choose a folder.")
                w.show_folder(target)
            return finish("files")
        parts=re.split(r"\s+to\s+",argument,flags=re.I)
        if len(parts)!=2:return finish("clarify","Specify the source and destination separated by 'to'.")
        source=path(parts[0])
        if not source.is_file():return finish("clarify","Choose a regular file.")
        target=(destination_path(source.parent,parts[1].strip().strip('"'),roots)
                if verb=="rename file" else destination_path(path(parts[1]),source.name,roots))
        if target.exists():return finish("clarify","Destination already exists. Choose a different name.")
        action.parameters={"source":str(source),"target":str(target)}
        if not desktop.confirm(w,f"{verb.title()}?\n{source}\nTo\n{target}"):
            return finish("files","Operation cancelled.")
        if verb=="copy file":
            def copied(_):
                if w.current_folder()==str(parent):w.show_folder(parent)
                w.notify("Copied "+source.name)
            w.run(lambda cancel,emit:copy_file(source,target,roots,cancel),copied)
            return finish("files",permissions=("folder write",))
        move_file(source,target,roots)
        w.show_folder(parent)
        return finish("files","Moved to "+str(target),("folder write",))
    if key in ("create folder","organize folder","rename file","copy file","move file","open folder","open file","organize downloads"):
        w.go(3)
        w.filetabs.setCurrentIndex(0)
        return finish("files","Select the folder and files to continue.")
    if key=="remember my project location" and desktop.memory_enabled(w):
        projects=w.db.get("projects",[])
        if projects:
            location,ok=QInputDialog.getItem(w,"Remember project","Registered project",projects,editable=False)
            if ok:
                desktop.store_memory(w,"project location",location)
                return finish("memory","Project location saved.")
            return finish("memory","No change made.")
    if key in ("open my final year project","open my project") and desktop.memory_enabled(w):
        location=w.db.get("explicit_memories",{}).get("project location")
        if location in w.db.get("projects",[]):
            desktop.open_path(desktop.validated(location,w.db.get("projects",[])))
            return finish("projects","Opened your saved project.")
        w.go(8)
        return finish("projects","Register a project, then say Remember my project location.")
    if key in ("open project","remember my project location"):
        w.go(8)
        return finish("projects","Choose or register your project folder.")
    if key.startswith("remember that my project is called "):
        text="remember project name = "+text[len('remember that my project is called '):].strip()
    if key.rstrip('?')=='what is my project name': text="recall project name"
    if key.startswith("forget ") and desktop.memory_enabled(w):
        items=w.db.get("explicit_memories",{})
        label=key.removeprefix('forget ').removeprefix('my ')
        name=next((k for k in items if k.casefold()==label),label)
        if name in items and desktop.confirm(w,"Forget "+name+"?"):
            del items[name]
            w.db.set("explicit_memories",items)
            return finish("forget","Forgot "+name)
        return finish("forget","No change made.")
    if key=="open github": text="open website https://github.com"
    elif key.startswith("open ") and key[5:].removeprefix("my ") in [x.lower() for x in w.db.get("favorites",{})]:
        text="open favorite "+key[5:].removeprefix("my ")
    elif key in ("start coding mode","coding mode"): text="start coding"
    elif key.startswith(("launch ","start ")) and not key.startswith(("start coding","start timer")):
        text="open "+text.split(maxsplit=1)[1]
    text={"increase volume":"volume up","decrease volume":"volume down","mute volume":"mute",
          "show current time":"time","show current date":"date"}.get(key,text)
    for module in (tasks,utilities,desktop):
        reply=module.handle(w,text)
        if reply is not None:
            return finish(module.__name__.split(".")[-1]+"."+action.description,reply,
                          ("Windows",) if module is desktop else ())
    if key.startswith(("open ","launch ","close ","run ","delete ","move ","rename ","shutdown","restart","start ")):
        return finish("clarify","That action is unavailable. Check the registered apps and routines in Automations.")
    if re.match(r"^(?:create|make|write|type|save|copy|click|press|select|send|install|uninstall|extract|compress|remove|change|set(?! up )|turn|search|play|download|upload|submit|buy|pay|execute|print|paste|add|edit|organize|enable|disable)\b",key):
        return finish("unsupported","I couldn't perform that operation. Please specify a supported action and target.")
    intent,score=ml.predict(w.db,text)
    action.confidence=score
    if score>=.18:
        if intent in ("system_status","battery_status","disk_status"):return finish(intent,w.stats())
        if intent=="list_reminders":return finish(intent,w.pending())
    if (len(text)<=350 and re.match(r"(?i)^(?:set up|prepare|build|put together|i could use|i'd like|i need|give me)\b",text)
            and re.search(r"(?i)\b(?:folder|file|directory)\b",text)):
        if utilities.SENSITIVE.search(text):
            return finish("unsupported","Please use a non-sensitive name.")
        from .proposals import interpret
        interpret(w,text)
        return finish("interpret")
    w.ask_ai(text)
    return finish("local chat")
