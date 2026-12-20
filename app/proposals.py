"""Qwen may suggest a narrowly bounded operation. Never parse its text as instructions."""
import json
import re
from . import ai_local, ai_voice, action_files as af, desktop

SCHEMA = {
    "type":"object", "additionalProperties":False, "required":["type","intent","parameters"],
    "properties":{
        "type":{"const":"action"},
        "intent":{"enum":["folder.create","file.create"]},
        "parameters":{"type":"object","additionalProperties":False,"required":["name","location"],
            "properties":{"name":{"type":["string","null"]},
                          "location":{"enum":[*af.KNOWN,None]}}}
    }
}


def validate(data, source):
    from .commands import REGISTRY
    def unique(pairs):
        if len(dict(pairs))!=len(pairs):
            raise ValueError("Duplicate keys")
        return dict(pairs)
    obj=json.loads(data,object_pairs_hook=unique)
    if not isinstance(obj,dict) or set(obj)!={"type","intent","parameters"} or obj["type"]!="action":
        raise ValueError("Invalid action.")
    intent=obj["intent"]
    params=obj["parameters"]
    if intent not in ("folder.create","file.create") or intent not in REGISTRY:
        raise ValueError("Unsupported action.")
    if not isinstance(params,dict) or set(params)!={"name","location"}:
        raise ValueError("Invalid parameters.")
    name,place=params["name"],params["location"]
    if name is not None and (not isinstance(name,str) or not af.fs.safe_component(name)
                             or len(name)>120 or name.casefold() not in source.casefold()):
        raise ValueError("Unrecognized name.")
    if place is not None and (not isinstance(place,str) or place not in af.KNOWN or
                              not re.search(r"\b"+place+r"\b",source,re.I)):
        raise ValueError("Unrecognized location.")
    return intent, name or "", place or ""


def suggest(cancel,text):
    model=ai_local.DEFAULT_MODEL
    if model not in (ai_local.models(cancel) or []):
        raise RuntimeError("Local interpretation unavailable. Say create folder or create file.")
    info=ai_local.api("show",{"model":model},5,cancel)
    if info.get("remote_host") or info.get("remote_model"):
        raise ValueError("Only local models can interpret commands.")
    reply=ai_local.api("chat",dict(model=model,stream=False,format=SCHEMA,keep_alive=20,
        options=dict(num_ctx=1024,num_predict=120,temperature=0),
        messages=[dict(role="system",content="Extract folder.create or file.create from user input. Use only literal names and locations. Use null when missing."),
                  dict(role="user",content=text)]),25,cancel)
    return validate(reply.get("message",{}).get("content","{}"),text)


def interpret(w,text):
    token=w.plan_id
    if not w.ai.enough_memory():
        return
    def work(cancel,emit):
        if w.low:
            ai_voice.release()
        return suggest(cancel,text)
    def review(proposal):
        if token!=w.plan_id:
            return
        action,name,place=proposal
        kind=action.split(".")[0]
        if not desktop.confirm(w,f"Review local AI suggestion\nCreate {kind}\nName: {name or 'ask me'}\nLocation: {place or 'ask me'}"):
            return w.session.answer("Cancelled.")
        try:
            w.last_result=af.create(w,kind,name,place)
            w.session.answer(w.last_result.response)
        except (ValueError,OSError,RuntimeError) as error:
            w.failure(error)
    w.run(work,review,heavy=True)
