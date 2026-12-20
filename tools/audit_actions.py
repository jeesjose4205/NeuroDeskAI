"""Regenerate the button inventory, command examples and action contract audit."""
import os
from pathlib import Path
import tempfile
from collections import defaultdict,Counter

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication,QPushButton,QToolButton
from app import commands, page_actions
from app.design import PAGES
from app.window import Window
from app.store import Store

# Each entry is a route to the corresponding operation, not just navigation.
# ? requires a spoken parameter, ! requires review, ~ requires a GUI interaction.
ROUTES={
0:"-|-|stop|~customize dashboard|open VS Code|open browser|take screenshot|?find my resume|system check|?create reminder|~read PDF|start coding mode|open downloads|?create a new note",
1:"refresh models|unload model|~|new conversation|~rename chat|~|~export chat|~|regenerate|copy last answer|read last answer|~attach files|remove attachment|~|-|stop",
2:"-|stop|test voice|pause speaking|resume|~|find devices|~",
3:"?find my resume|stop|~open containing folder|~approve folder|~approved folders|up one folder|?open the first one|~recent files|refresh files|!organize my downloads folder|!undo organization|find duplicate files|stop|!delete this file|?create a folder|?rename it|~bulk rename|?copy this file to Desktop|?move this file to Documents|~create zip|~extract this zip file|~choose screenshot folder",
4:"~read screen region|~capture region|~open a document|next document|read aloud|stop|summarize document|~compare files|~merge these PDFs|~split PDF|~export document",
5:"",
6:"~load selected note|~|~toggle pin|~export notes|!delete note abcdef12|?remind me to study at 7 PM|~edit selected task|snooze for 10 minutes|?mark my assignment as completed|~|!delete reminder abcdef12",
7:"~approve script|~|~register app|?open Notepad|~|~add favorite|?open favorite Portfolio|~copy favorite link|~|?search google for AI|~new routine|~edit routine|?run routine Morning Routine|cancel routine|~|~routine preferences",
8:"~register project|~|open the project folder|check git status|!run my project|stop the server|?open VisionPath AI in VS Code|open powershell here|!open Codex in this project|copy project output|!explain this terminal error",
9:"?remember my name is Jees|~edit memory|!forget my name|refresh memories",
10:"~|~|~preview qr|~save qr code|~|?start a five-minute timer|pause timer|reset timer|start a stopwatch|reset stopwatch|record lap|?calculate 2 + 7|~|?convert 5 km to m",
11:"~",
12:"open help|open troubleshooting|show licenses|open data and logs|~|analyze resource sample|show confusion matrix|~|~|~|~|open microphone permissions|~|show the floating assistant|open voice settings|open Jarvis|~"}
EXTRA={"Refresh application index":"refresh application index","Microphone, language, Whisper and voice":"open voice settings"}
STATUS={"?":"Requires clarification","!":"Voice accessible with confirmation","~":"Requires manual interaction","-":"Not applicable","":"Voice accessible"}
DOC=Path("docs")


def audit(w):
    rows=[]
    counts=Counter()
    for index,title in enumerate(PAGES):
        w.go(index)
        page=w.stack.widget(index)
        buttons=[b for b in page.findChildren(QPushButton) if b.isEnabled()]
        routes=ROUTES[index].split("|") if ROUTES[index] else []
        assert len(routes)==len(buttons),(title,len(buttons))
        extras=[b for b in page.findChildren(QToolButton) if b.text() and b.isEnabled()]
        pairs=list(zip(buttons,routes))+[(b,EXTRA.get(b.text(),"~")) for b in extras]
        rows.extend(["",f"## {title}","","Control | Classification | Example or starting command","---|---|---"])
        if not pairs:
            rows.append("Live counters | Voice accessible | Check RAM, check CPU, check battery")
        for button,route in pairs:
            prefix=route[0] if route[0] in "?!~-" else ""
            phrase=route[len(prefix):]
            if phrase:
                spec,_=commands.resolve(commands.plan(phrase)[0])
                assert spec or phrase.lower()=="read pdf",phrase
            counts[prefix]+=1
            rows.append(f"{button.text()} | {STATUS[prefix]} | {phrase or '—'}")
    total=sum(counts.values())
    direct=counts[""]+counts["!"]
    print(total,counts,direct)
    header=f"""# NeuroDesk AI voice control audit

The offscreen default profile exposes {total} enabled, labelled page buttons including JARVIS tool buttons.
{direct} of {total} ({direct/total:.1%}) have a direct or confirmation-gated route. Including {counts['?']} parameter-dependent routes gives {direct+counts['?']} of {total} ({(direct+counts['?'])/total:.1%}). {counts['~']} require manual interaction and {counts['-']} are input triggers. The denominator includes input triggers. This measures command reachability by source inspection, not microphone accuracy or successful live execution.

The inventory comes from Qt widget order. Review mappings after page changes. A route can require an existing selection, configured project, active job or enabled preference. A phrase next to a manual control opens a dialog or requires mouse or keyboard work. Monitoring is listed separately with no button count. Navigation, form fields, tray, onboarding, dynamic menus and custom routines are outside this button metric. The registry audit covers additional command families.
"""
    (DOC/"voice_command_coverage.md").write_text(header+"\n".join(rows)+"\n",encoding="utf8")


def registry():
    examples=defaultdict(list)
    for line in Path("tests/voice_commands.tsv").read_text(encoding="utf-8-sig").splitlines():
        key,phrase=line.split("\t")
        examples[key].append(phrase)
    table=["# NeuroDesk AI action registry","",
        f"{len(commands.REGISTRY)} registered handler families, {sum(map(len,examples.values()))} example utterances. A family can handle several operations. This count includes navigation, clarification, responses and controls.",
        "", "The pattern lists accepted forms after normalization. Named groups are extracted slots. Other values are parsed and checked inside each handler. Review and cancellation flags are family-level hints. Specific operations can require dialogs. A dispatch or queued request has no verified success guarantee.",
        "","ID | Handler | Permission | Review | Cancel | Named groups | Pattern","---|---|---|---|---|---|---"]
    guide=["# JARVIS voice commands","","Say Hey Jarvis after enabling wake detection, or use Activate Jarvis. Commands also work in the dashboard, floating input and chat without attachments. Use Stop or Ctrl+Alt+Esc to cancel. Review dialogs require a manual choice.","",
           "Try **Create a folder on my desktop**, answer **College**, then **Create a file inside it called Notes** and **Write Hello World inside it**. For an explanation, begin with **How do I**. Use **Open it in Notepad** to request the associated editor. Avoid sensitive dictation.","",
           "These examples exercise classification. Some require setup, a selection, an open window or confirmation. Names are examples and do not imply installation."]
    for key,spec in commands.REGISTRY.items():
        pattern=spec.pattern.pattern.replace("|",r"\|")
        table.append(f"{key} | {spec.handler.__module__}.{spec.handler.__name__} | {spec.permission} | {spec.confirmation} | {spec.cancellable} | {', '.join(spec.parameters)} | `{pattern}`")
        assert examples[key],key
        guide.extend(["",f"## {spec.name}","",*["- "+phrase for phrase in examples[key]]])
    for name,lines in [("action_registry",table),("JARVIS_VOICE_COMMANDS",guide)]:
        (DOC/(name+".md")).write_text("\n".join(lines)+"\n",encoding="utf8")


if __name__=="__main__":
    registry()
    app=QApplication([])
    with tempfile.TemporaryDirectory() as temp:
        db=Store(temp)
        w=Window(db,testing=True)
        try:
            audit(w)
        finally:
            w.quit()
            db.close()
