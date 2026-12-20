"""Guarded UI Automation. Read back text when the control supports it."""
import base64
import re
import subprocess
import time
from . import desktop, listener, windows_controls as win
from .action_files import Result, ask

KEYS = {"select all":"17,65", "copy this":"17,67", "paste here":"17,86",
        "undo":"17,90", "redo":"17,89", "press tab":"9", "press escape":"27",
        "press enter":"13","save this document":"17,83","zoom in":"17,187",
        "zoom out":"17,189","scroll to the top":"17,36","scroll to the bottom":"17,35",
        "backspace":"8","delete the last word":"17,8","undo that":"17,90"}
SYMBOLS = {"new line":"\r\n","new paragraph":"\r\n\r\n","comma":",","full stop":".","question mark":"?"}


def invoke(hwnd, op, payload=""):
    result = subprocess.run([listener.bridge(),"ui",op,str(hwnd)],
        input=base64.b64encode(payload.encode("utf8"))+b"\n",capture_output=True,
        timeout=4,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError("I couldn't verify the foreground control. Check focus and the current contents before retrying.")
    return result.stdout.decode("utf8").strip()


def focus(expected=None):
    hwnd,exe,title = win.foreground()
    if expected and exe != expected:
        raise ValueError("The expected editor isn't in front. No text sent.")
    signature=invoke(hwnd,"focus")
    if not signature or win.foreground()[0]!=hwnd:
        raise ValueError("Choose an accessible text field.")
    return hwnd,signature


def insert(binding,text):
    hwnd,signature=binding
    if not text or len(text)>4000 or "\0" in text:
        raise ValueError("Dictate a shorter text.")
    if invoke(hwnd,"type",signature+"\n"+text)!="VERIFIED":
        return Result("desktop.type","Text sent but not verified. Check the field before retrying.","FAILED")
    return Result("desktop.type","Text inserted.","SUCCESS",True,str(hwnd))


def dictate(w,text):
    ctx=w.session.context
    binding,space=ctx.pop("dictation")
    key=text.casefold().rstrip(".!?")
    if key in ("stop typing","stop dictation","end dictation"):
        return "Dictation stopped."
    if focus()!=binding:
        raise ValueError("The text field changed. Dictation stopped.")
    if key in ("select all","backspace","delete the last word","undo that"):
        invoke(binding[0],"keys",KEYS[key])
        ctx["dictation"]=(binding,False)
        return ""
    value=SYMBOLS.get(key,(" " if space else "")+text)
    result=insert(binding,value)
    if result.verified:
        ctx["dictation"]=(binding,not value.endswith("\n"))
        result.response=""
    return result


def typing(w,m):
    key=m[0].lower()
    if key.startswith("stop "):
        w.session.context.pop("dictation",None)
        return "Dictation stopped."
    if key in ("start typing","start dictation","write what i say"):
        w.session.context["dictation"]=(focus(),False)
        return "Dictation started."
    if key in ("type","type this","write"):
        binding=focus()
        return ask(w,"desktop.type","What should I type?",lambda value:insert(binding,value))
    body=m[0].split(" ",1)[1]
    expected=w.session.context.pop("expected_editor",None)
    if expected and time.monotonic()>=expected[1]:
        raise ValueError("Editor request expired. No text sent.")
    if expected:
        return insert(focus(expected[0]),body)
    return insert(focus(),body)


def control(w,m):
    key=m[0].lower()
    hwnd,exe,title=win.foreground()
    if key in KEYS:
        op,data="keys",KEYS[key]
    else:
        op,data="click",re.sub(r"^(?:click|open) (?:the )?| (?:button|box|menu)$","",key)
    if op=="click" or key in ("press enter","paste here","save this document"):
        if not desktop.confirm(w,f"{m[0]} in {exe}, {title}?\nReview any changes or form submission first."):
            return "Cancelled."
    if win.foreground()!=(hwnd,exe,title):
        raise ValueError("The target window changed.")
    result=invoke(hwnd,op,data)
    if result=="AMBIGUOUS":
        return Result("desktop.control","Several controls match. Focus the intended control first.","FAILED")
    return Result("desktop.control","Control request sent.",target=title)
