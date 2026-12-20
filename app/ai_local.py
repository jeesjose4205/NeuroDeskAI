"""Loopback-only Ollama client. Never use system proxies or redirects."""
import json
import socket
from threading import Event, Thread
from http.client import HTTPConnection, HTTPException


DEFAULT_MODEL = "qwen2.5:1.5b"


def request(path, data=None, timeout=3, cancel=None):
    if cancel and cancel.is_set():
        return
    conn = HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    finished = Event()
    try:
        conn.request("GET" if data is None else "POST", "/api/" + path,
                     None if data is None else json.dumps(data),
                     {"Content-Type": "application/json"})
        if cancel is not None:
            sock = conn.sock
            def interrupt():
                while not finished.wait(.2):
                    if cancel.is_set():
                        try:
                            sock.shutdown(socket.SHUT_RDWR)
                        except OSError:
                            pass
                        return
            Thread(target=interrupt, daemon=True).start()
        with conn.getresponse() as response:
            if response.status != 200:
                raise RuntimeError(response.read(512).decode(errors="replace"))
            for line in response:
                if cancel and cancel.is_set():
                    break
                if line.strip():
                    yield line
    except (OSError, HTTPException) as exc:
        if not cancel or not cancel.is_set():
            raise RuntimeError("Ollama connection failed. Check the local server on port 11434.") from exc
    finally:
        finished.set()
        conn.close()


def pull(cancel, emit):
    if cancel.is_set():
        return
    for line in request("pull", {"model": DEFAULT_MODEL, "stream": True}, 120, cancel):
        if cancel.is_set():
            return
        item = json.loads(line)
        if "error" in item:
            raise RuntimeError(item["error"])
        status = item["status"]
        if item.get("total"):
            status += f"  {100 * item.get('completed', 0) / item['total']:.1f}%"
        emit(status)
        if status == "success":
            return DEFAULT_MODEL
    if not cancel.is_set():
        raise RuntimeError("Model download interrupted.")


def api(path, data=None, timeout=3, cancel=None):
    body = b"".join(request(path, data, timeout, cancel))
    if cancel and cancel.is_set():
        return {}
    return json.loads(body)


def models(cancel=None):
    try:
        return [item["name"] for item in api("tags", None, 3, cancel)["models"]
                if "cloud" not in item["name"].lower() and not item.get("remote_host") and not item.get("remote_model")]
    except (OSError, ValueError, RuntimeError, KeyError):
        return None


def bounded(messages, limit):
    system = []
    if messages and messages[0]["role"] == "system":
        intro = messages[0]["content"][:min(600, limit // 3)]
        system.append(dict(role="system", content=intro))
        limit -= len(intro)
        messages = messages[1:]
    result = []
    for message in reversed(messages):
        if limit <= 0:
            break
        text = message["content"][:limit]
        result.append(dict(role=message["role"], content=text))
        limit -= len(text)
    return system + list(reversed(result))


def generate(cancel, emit, options, messages):
    model, context, output, temp, *preferences = options
    streaming, timeout = preferences or [True, 120]
    if cancel.is_set():
        return ""
    installed = models(cancel)
    if cancel.is_set():
        return ""
    if installed is None:
        raise RuntimeError("Start Ollama on 127.0.0.1:11434 and refresh.")
    if model not in installed:
        raise RuntimeError(f"Install {model} in Ollama or refresh and select an installed model.")
    info = api("show", {"model": model}, 15, cancel)
    if info.get("remote_host") or info.get("remote_model"):
        raise ValueError("Only local models are supported.")
    if cancel.is_set():
        return ""
    data = dict(model=model, stream=streaming, keep_alive=timeout,
                messages=bounded(messages, max(256, context - output) * 2),
                options=dict(num_ctx=context, num_predict=output, temperature=temp))
    result = []
    for line in request("chat", data, 120, cancel):
        if cancel.is_set():
            return ""
        chunk = json.loads(line)
        if "error" in chunk:
            raise RuntimeError(chunk["error"])
        text = chunk.get("message", {}).get("content", "")
        if text:
            result.append(text)
            emit(text)
        if chunk.get("done"):
            answer = "".join(result)
            if not answer.strip():
                raise RuntimeError("Ollama returned an empty reply. Increase the output limit and regenerate.")
            return answer
    if cancel.is_set():
        return ""
    raise RuntimeError("Ollama disconnected.")
