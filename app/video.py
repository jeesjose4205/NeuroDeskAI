"""Explicit, one-use loopback callback for an optional Chromium extension."""
import json
import re
import secrets
import time
from urllib.parse import urlencode


def choose(w, query, index):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from .commands import browse
    if w.db.get("offline", False):
        return "Online video requests are disabled."
    if not w.db.get("video_extension", False):
        return "Load the optional video extension and enable it in JARVIS settings."
    nonce = secrets.token_hex(24)
    selected = []

    class Result(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            self.request.settimeout(1)
            super().setup()

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if (not 1 <= length <= 4096 or self.path != "/result/" + nonce or
                    not re.fullmatch(r"chrome-extension://[a-p]{32}", self.headers.get("Origin", ""))):
                    raise ValueError
                result = json.loads(self.rfile.read(length))
                ids = result["ids"]
                if (result["query"] != query or not isinstance(ids,list) or not index <= len(ids) <= 2
                        or not all(re.fullmatch(r"[A-Za-z0-9_-]{11}", value) for value in ids)):
                    raise ValueError
                selected.append(ids[index-1])
                self.send_response(204)
                self.end_headers()
            except (ValueError, KeyError, TypeError, OSError):
                self.send_error(400)

    def wait(cancel, emit):
        with HTTPServer(("127.0.0.1", 49371), Result) as server:
            server.timeout=.2
            emit("https://www.youtube.com/results?"+urlencode({"search_query":query})+"#nd-"+nonce)
            until=time.monotonic()+20
            while not selected and not cancel.is_set() and time.monotonic()<until:
                server.handle_request()
        return selected[0] if selected else None

    def play(video):
        if not video:
            w.session.answer("No verified video came back. Check the extension and YouTube results.")
            return
        w.session.context["video"]=video
        browse(w,"https://www.youtube.com/watch?v="+video)
        w.session.answer("Opening the selected video. Playback depends on browser settings.")
    w.run(wait,play,lambda url:browse(w,url))
    return ""
