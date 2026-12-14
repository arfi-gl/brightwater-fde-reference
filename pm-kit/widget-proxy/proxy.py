"""Brightwater chat page + a safe relay to Langflow. Standard library only.

Why this exists: Langflow's embed snippet puts a Langflow API key in the page. That key can do anything the
Langflow user can do: read global variables, create flows, run custom code. So the key stays here, on the
server, and the page talks to this relay instead. The relay:
  - runs one flow only (FLOW_ID), and only as chat in, chat out
  - drops tweaks, session ids and extra headers sent by the browser, so visitors cannot change the flow
  - caps message length and requests per visitor
  - can ask for a shared staff password (STAFF_PASSWORD) before showing anything

Settings (environment variables): LANGFLOW_URL, LANGFLOW_API_KEY, FLOW_ID, STAFF_PASSWORD (optional),
MAX_CHARS (default 1000), PER_MINUTE (default 6), PORT (Cloud Run sets it).
"""
import base64
import hmac
import json
import os
import time
import urllib.error
import urllib.request
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LANGFLOW_URL = os.environ["LANGFLOW_URL"].rstrip("/")
API_KEY = os.environ["LANGFLOW_API_KEY"]
FLOW_ID = os.environ["FLOW_ID"]
PASSWORD = os.getenv("STAFF_PASSWORD", "")
MAX_CHARS = int(os.getenv("MAX_CHARS", "1000"))
PER_MINUTE = int(os.getenv("PER_MINUTE", "6"))
PAGE = (Path(__file__).with_name("index.html").read_text()
        .replace("__FLOW_ID__", FLOW_ID).replace("__TITLE__", os.getenv("PAGE_TITLE", "Brightwater follow-ups")))
recent: dict[str, deque] = defaultdict(deque)


class Relay(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json", extra=()):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(data)))
        self.send_header("x-content-type-options", "nosniff")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _allowed(self):
        if not PASSWORD:
            return True
        auth = self.headers.get("authorization", "")
        if auth.startswith("Basic "):
            _, _, given = base64.b64decode(auth[6:]).decode(errors="ignore").partition(":")
            if hmac.compare_digest(given, PASSWORD):
                return True
        self._send(401, "Staff password needed", "text/plain", [("www-authenticate", 'Basic realm="Brightwater"')])
        return False

    def do_GET(self):
        if not self._allowed():
            return
        if self.path in ("/", "/index.html"):
            return self._send(200, PAGE, "text/html; charset=utf-8")
        self._send(404, '{"detail": "not found"}')

    def do_POST(self):
        if not self._allowed():
            return
        if self.path.split("?")[0] != f"/api/v1/run/{FLOW_ID}":
            return self._send(404, '{"detail": "not found"}')
        visitor = self.headers.get("x-forwarded-for", self.client_address[0]).split(",")[0].strip()
        window = recent[visitor]
        while window and window[0] < time.time() - 60:
            window.popleft()
        if len(window) >= PER_MINUTE:
            return self._send(429, '{"detail": "Too many messages. Wait a minute."}')
        window.append(time.time())
        try:
            sent = json.loads(self.rfile.read(min(int(self.headers.get("content-length", 0)), 20000)) or b"{}")
            message = str(sent.get("input_value", ""))[:MAX_CHARS]
        except (ValueError, TypeError):
            return self._send(400, '{"detail": "bad request"}')
        body = json.dumps({"input_value": message, "input_type": "chat", "output_type": "chat"}).encode()
        req = urllib.request.Request(f"{LANGFLOW_URL}/api/v1/run/{FLOW_ID}", body,
                                     {"content-type": "application/json", "x-api-key": API_KEY})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return self._send(200, r.read())
        except urllib.error.HTTPError as e:
            self.log_error("langflow returned %s: %s", e.code, e.read()[:500])
        except OSError as e:
            self.log_error("langflow unreachable: %s", e)
        self._send(502, '{"detail": "The assistant is not available right now."}')


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "8080"))), Relay).serve_forever()
