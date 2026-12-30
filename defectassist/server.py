"""Local dashboard server. It only listens on loopback."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import core, ollama

STATIC = Path(__file__).parent / "static"
SAMPLES = Path(__file__).parent.parent / "samples" / "scenarios.json"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
MAX_BODY = 40_000


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never write request details to the console.

    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def local_host(self):
        """Reject other Host names, which blocks DNS rebinding from web pages."""
        port = self.server.server_port
        if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return True
        self.close_connection = True
        self.send(403, {"error": "Only local access is allowed."})
        return False

    def do_GET(self):
        if not self.local_host():
            return
        if self.path in FILES:
            name, kind = FILES[self.path]
            self.send(200, (STATIC / name).read_bytes(), kind)
        elif self.path == "/api/health":
            self.send(200, {"model": ollama.MODEL, "available": ollama.model_available()})
        elif self.path == "/api/samples":
            samples = json.loads(SAMPLES.read_text(encoding="utf-8"))
            self.send(200, [{"name": s["name"], "notes": s["notes"]} for s in samples])
        else:
            self.send(404, {"error": "Not found."})

    def do_POST(self):
        if not self.local_host():
            return
        if self.path != "/api/report":
            return self.send(404, {"error": "Not found."})
        # Requiring JSON makes cross-site form posts fail without a CORS preflight.
        if self.headers.get_content_type() != "application/json":
            return self.send(415, {"error": "Send application/json."})
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self.send(411, {"error": "Content-Length is required."})
        if not 0 <= length <= MAX_BODY:
            self.close_connection = True
            return self.send(413, {"error": "Request is too large."})
        try:
            body = json.loads(self.rfile.read(length))
            report, _ = core.generate(body.get("notes") if isinstance(body, dict) else None)
        except ollama.ModelError as exc:
            return self.send(502, {"error": str(exc)})
        except ValueError as exc:
            message = "Invalid JSON." if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError)) else str(exc)
            return self.send(400, {"error": message})
        self.send(200, {"report": report, "markdown": core.to_markdown(report)})


def make_server(port=8765):
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
