"""Explicit safe page operations shared with existing Qt button callbacks."""
from PySide6.QtWidgets import QPushButton
from .action_files import Result

BINDINGS = {
    "customize dashboard":(0,"Customize"),
    "copy last answer":(1,"Copy last"), "read last answer":(1,"Read last"),
    "open containing folder":(3,"Open containing folder"),
    "choose screenshot folder":(3,"Screenshot folder"),
    "create zip":(3,"Create ZIP"),
    "open a document":(4,"Open"), "next document":(4,"Next"),
    "read aloud":(4,"Read aloud"), "summarize document":(4,"Summarize"),
    "load selected note":(6,"Load selected note"), "export notes":(6,"Export notes"),
    "toggle pin":(6,"Toggle pin"),"new task":(6,"New task"),"edit selected task":(6,"Edit"),
    "edit routine":(7,"Edit"),"copy favorite link":(7,"Copy link"),
    "copy project output":(8,"Copy output"), "edit memory":(9,"Edit"),
    "refresh memories":(9,"Refresh"),"preview qr":(10,"Preview QR"),
    "save qr code":(10,"Save QR code"),"record lap":(10,"Record lap"),
    "open help":(12,"Help"), "open troubleshooting":(12,"Troubleshooting"),
    "show licenses":(12,"Licenses"),"open data and logs":(12,"Open data and logs"),
    "show confusion matrix":(12,"View intent confusion matrix"),
    "open microphone permissions":(12,"Windows microphone permissions"),
    "analyze resource sample":(12,"Analyze latest resource sample"),
}


def button(w, index, label):
    candidates=[b for b in w.stack.widget(index).findChildren(QPushButton)
                if b.text()==label and b.isEnabled()]
    if len(candidates)!=1:
        raise ValueError("That page action isn't available.")
    return candidates[0]


def dispatch(w,m):
    index,label=BINDINGS[m[0].casefold()]
    target=button(w,index,label)
    w.go(index)
    w.restore()
    target.click()
    return Result("page.action","",target=label)
