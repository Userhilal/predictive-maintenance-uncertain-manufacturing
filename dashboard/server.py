"""Serve the academic evidence dashboard on IPv4 loopback."""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from src.integration.evidence import Evidence
from src.rag.groq import configure_groq
from src.rag.scania import DEFAULT_INDEX, ScaniaDocuments

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
HERE = Path(__file__).resolve().parent


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, port, evidence, documents=None, *, groq_status=None):
        super().__init__(("127.0.0.1", port), Handler)
        self.evidence = evidence
        self.documents = documents
        self.groq_status = groq_status or {}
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
        elif path == "/api/health":
            self.json_reply(200, {"status": "READY", "groq": self.server.groq_status})
        elif path == "/api/status":
            statuses = self.server.evidence.status()
            if self.server.documents:
                statuses["rag"] = self.server.documents.status()
            statuses["groq"] = self.server.groq_status
            self.json_reply(200, statuses)
        elif path in ("/api/vision", "/api/vision/search"):
            args = parse_qs(query, max_num_fields=1) if "&" not in query else {}
            search = path.endswith("/search")
            field = "q" if search else "image_id"
            if set(args) != {field}:
                self.json_reply(400, {"error": "Supply one catalog search term or image ID."})
                return
            try:
                lookup = self.server.evidence.find_visual_references if search else self.server.evidence.visual_reference
                result = lookup(args[field][0])
            except ValueError as exc:
                self.json_reply(400, {"error": str(exc)})
                return
            except OSError:
                self.json_reply(503, {"error": "The local catalog is unavailable."})
                return
            self.json_reply(404 if result.get("status") == "REFERENCE_NOT_FOUND" else 200, result)
        else:
            self.json_reply(404, {"error": "Page or endpoint not found."})

    def do_POST(self):
        if not self.allowed():
            return
        if self.path not in ("/api/ai4i", "/api/rag"):
            self.json_reply(404, {"error": "Endpoint not found."})
            return
        if self.headers.get("Transfer-Encoding"):
            self.json_reply(415, {"error": "Send a JSON request body."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 8192:
                self.json_reply(413, {"error": "Send a JSON body of up to 8192 bytes."})
                return
            body = self.rfile.read(length)
            if self.headers.get_content_type() != "application/json":
                self.json_reply(415, {"error": "Send a JSON request body."})
                return
            payload = json.loads(body.decode("utf-8"))
        except (ValueError, TimeoutError):
            self.json_reply(400, {"error": "The request body must be valid UTF-8 JSON."})
            return
        try:
            if self.path == "/api/rag":
                self.query_documents(payload)
                return
            result = self.server.evidence.predict_ai4i(payload)
        except ValueError as exc:
            self.json_reply(400, {"error": str(exc)})
            return
        self.json_reply(503 if result["status"] == "MODEL_PACKAGE_UNAVAILABLE" else 200, result)

    def query_documents(self, payload):
        if not isinstance(payload, dict) or set(payload) != {"question"}:
            raise ValueError("Provide exactly one question")
        if not self.server.documents:
            self.json_reply(503, {"error": "Build the approved SCANIA PDF index to enable document search."})
            return
        self.json_reply(200, self.server.documents.query(payload["question"]))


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
    documents = None
    models, groq_status = configure_groq()
    allow_excerpts = os.getenv("GROQ_ALLOW_PUBLIC_PDF_EXCERPTS") == "1"
    if DEFAULT_INDEX.exists():
        try:
            documents = ScaniaDocuments(llm=models.get("text") if allow_excerpts else None, allow_cloud=allow_excerpts)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(f"SCANIA PDF index failed verification: {exc}")
    with DashboardServer(args.port, evidence, documents, groq_status=groq_status) as server:
        print(f"Academic evidence dashboard at http://{server.authority}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
