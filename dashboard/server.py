"""Serve the academic evidence dashboard on IPv4 loopback."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from src.integration.evidence import Evidence

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
HERE = Path(__file__).resolve().parent


class DashboardServer(HTTPServer):
    def __init__(self, port, evidence):
        super().__init__(("127.0.0.1", port), Handler)
        self.evidence = evidence
        self.authority = f"127.0.0.1:{self.server_port}"


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *_):
        """Avoid recording academic case identifiers or caller inputs."""

    def reply(self, status, body, media_type):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def json_reply(self, status, payload):
        self.reply(status, json.dumps(payload, allow_nan=False).encode(), "application/json")

    def allowed(self):
        origin = self.headers.get("Origin")
        if self.headers.get("Host") == self.server.authority and origin in (
            None, f"http://{self.server.authority}"
        ):
            return True
        self.json_reply(403, {"error": "Use the dashboard's loopback address."})
        return False

    def do_GET(self):
        if not self.allowed():
            return
        path, _, query = self.path.partition("?")
        if path in ASSETS:
            name, kind = ASSETS[path]
            self.reply(200, (HERE / name).read_bytes(), kind)
        elif path == "/api/status":
            self.json_reply(200, self.server.evidence.status())
        elif path == "/api/vision":
            args = parse_qs(query, max_num_fields=1) if "&" not in query else {}
            if set(args) != {"image_id"}:
                self.json_reply(400, {"error": "Supply one catalog image ID."})
                return
            try:
                result = self.server.evidence.visual_reference(args["image_id"][0])
            except ValueError as exc:
                self.json_reply(400, {"error": str(exc)})
                return
            except OSError:
                self.json_reply(503, {"error": "The local catalog is unavailable."})
                return
            self.json_reply(404 if result["status"] == "REFERENCE_NOT_FOUND" else 200, result)
        else:
            self.json_reply(404, {"error": "Page or endpoint not found."})

    def do_POST(self):
        if not self.allowed():
            return
        if self.path != "/api/ai4i":
            self.json_reply(404, {"error": "Endpoint not found."})
            return
        if self.headers.get_content_type() != "application/json" or self.headers.get("Transfer-Encoding"):
            self.json_reply(415, {"error": "Send a JSON request body."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 8192:
                self.json_reply(413, {"error": "Send a JSON body of up to 8192 bytes."})
                return
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, TimeoutError):
            self.json_reply(400, {"error": "The request body must be valid UTF-8 JSON."})
            return
        try:
            result = self.server.evidence.predict_ai4i(payload)
        except ValueError as exc:
            self.json_reply(400, {"error": str(exc)})
            return
        self.json_reply(503 if result["status"] == "MODEL_PACKAGE_UNAVAILABLE" else 200, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--ai4i-package", type=Path)
    parser.add_argument("--ai4i-integrity-sha256")
    args = parser.parse_args()
    if (args.ai4i_package is None) != (args.ai4i_integrity_sha256 is None):
        parser.error("supply both the AI4I package directory and trusted integrity SHA-256")
    evidence = Evidence()
    if args.ai4i_package:
        try:
            evidence = Evidence.from_package(args.ai4i_package, args.ai4i_integrity_sha256.lower())
        except (OSError, ValueError, RuntimeError, KeyError, ImportError) as exc:
            parser.error(f"AI4I package verification failed: {exc}")
    with DashboardServer(args.port, evidence) as server:
        print(f"Academic evidence dashboard at http://{server.authority}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
