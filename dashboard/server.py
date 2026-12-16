"""Serve the academic evidence dashboard on IPv4 loopback."""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
from zipfile import BadZipFile
from src.decision_support.impact import compare

from src.integration.evidence import Evidence
from src.integration.scania_research import ScaniaResearch
from src.integration.vision import MAX_IMAGE_BYTES, Vision
from src.rag.groq import GroqError, configure_groq
from src.rag.scania import DEFAULT_INDEX, ScaniaDocuments

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
HERE = Path(__file__).resolve().parent


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, port, evidence, documents=None, *, groq_status=None, vision=None, scania=None):
        super().__init__(("127.0.0.1", port), Handler)
        self.evidence = evidence
        self.documents = documents
        self.groq_status = groq_status or {}
        self.vision = vision
        self.scania = scania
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
                         "default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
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
            if self.server.vision:
                statuses["vision"].update(self.server.vision.status())
            if self.server.scania:
                statuses["scania"]["research_inference"] = self.server.scania.status()
            statuses["groq"] = self.server.groq_status
            self.json_reply(200, statuses)
        elif path == "/api/vision/preview":
            args = parse_qs(query, max_num_fields=1) if "&" not in query else {}
            if not self.server.vision or set(args) != {"image_id"}:
                self.json_reply(404, {"error": "Select an available catalog image."})
                return
            try:
                image, _ = self.server.vision.catalog_preview(args["image_id"][0])
            except (FileNotFoundError, KeyError):
                self.json_reply(404, {"error": "The authentic image is unavailable for local preview."})
            except (ValueError, OSError, BadZipFile):
                self.json_reply(422, {"error": "The verified archive image could not be decoded."})
            else:
                self.reply(200, image, "image/jpeg")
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
        if self.path in ("/api/vision/upload", "/api/vision/analyze"):
            self.upload_image()
            return
        if self.path not in ("/api/ai4i", "/api/rag", "/api/scania/predict", "/api/decision/impact"):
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
            if self.path == "/api/decision/impact":
                self.json_reply(200, compare(payload))
                return
            if self.path == "/api/rag":
                self.query_documents(payload)
                return
            if self.path == "/api/scania/predict":
                if not isinstance(payload, dict) or set(payload) != {"context_id"}:
                    raise ValueError("Provide one SCANIA research context ID.")
                if self.server.scania is None:
                    self.json_reply(503, {"error": "Configure the authenticated original SCANIA training directory."})
                    return
                self.json_reply(200, self.server.scania.predict(payload["context_id"]))
                return
            result = self.server.evidence.predict_ai4i(payload)
        except ValueError as exc:
            self.json_reply(400, {"error": str(exc)})
            return
        self.json_reply(503 if result["status"] == "MODEL_PACKAGE_UNAVAILABLE" else 200, result)

    def upload_image(self):
        if self.server.vision is None:
            self.json_reply(503, {"error": "The image service is unavailable."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= MAX_IMAGE_BYTES or self.headers.get("Transfer-Encoding"):
                self.json_reply(413, {"error": "Send one image of at most 4 MiB."})
                return
            data = self.rfile.read(length)
            self.json_reply(200, self.server.vision.upload(
                data, self.headers.get_content_type(), analyze=self.path.endswith("/analyze"),
                consent=self.headers.get("X-Image-Cloud-Consent") == "yes",
            ))
        except GroqError as exc:
            self.json_reply(exc.status, {"error": str(exc)})
        except PermissionError as exc:
            self.json_reply(403, {"error": str(exc)})
        except (ValueError, TimeoutError):
            self.json_reply(422, {"error": "Send a valid still JPEG, PNG or WebP image under 20 megapixels, or try again if the model reply was incomplete."})

    def query_documents(self, payload):
        if not isinstance(payload, dict) or "question" not in payload or set(payload) - {"question", "document", "page"}:
            raise ValueError("Provide one question and optional document and page filters.")
        if not self.server.documents:
            self.json_reply(503, {"error": "Build the approved SCANIA PDF index to enable document search."})
            return
        filters = {key: payload[key] for key in ("document", "page") if key in payload}
        self.json_reply(200, self.server.documents.query(payload["question"], **filters))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--ai4i-package", type=Path)
    parser.add_argument("--ai4i-integrity-sha256")
    parser.add_argument("--ai4i-explain", action="store_true", help="enable frozen SHAP explanations with verified dependencies")
    parser.add_argument("--vision-archive", type=Path, help="owner-local pinned Kaggle ZIP")
    parser.add_argument("--scania-train-dir", type=Path, help="original SCANIA Version 2 training-data directory")
    args = parser.parse_args()
    if (args.ai4i_package is None) != (args.ai4i_integrity_sha256 is None) or (args.ai4i_explain and not args.ai4i_package):
        parser.error("supply both the AI4I package directory and trusted integrity SHA-256")
    evidence = Evidence()
    if args.ai4i_package:
        try:
            evidence = Evidence.from_package(args.ai4i_package, args.ai4i_integrity_sha256.lower(), explain=args.ai4i_explain)
        except (OSError, ValueError, RuntimeError, KeyError, ImportError) as exc:
            parser.error(f"AI4I package verification failed: {exc}")
    documents = None
    models, groq_status = configure_groq()
    allow_excerpts = os.getenv("GROQ_ALLOW_PUBLIC_PDF_EXCERPTS") == "1"
    if DEFAULT_INDEX.exists():
        try:
            documents = ScaniaDocuments(llm=models.get("text") if allow_excerpts else None, allow_cloud=allow_excerpts,
                                        hybrid=os.getenv("RAG_ENABLE_LOCAL_HYBRID") == "1")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(f"SCANIA PDF index failed verification: {exc}")
    try:
        vision = Vision(args.vision_archive, models.get("vision"), allow_uploads=os.getenv("GROQ_ALLOW_IMAGE_UPLOADS") == "1")
    except (OSError, ValueError) as exc:
        parser.error(f"Vision archive verification failed: {exc}")
    scania = None
    if args.scania_train_dir:
        print("Verifying the original SCANIA training inputs and research artifacts…", flush=True)
        try:
            scania = ScaniaResearch(args.scania_train_dir)
        except (OSError, ValueError, KeyError) as exc:
            parser.error(f"SCANIA research artifact verification failed: {exc}")
    with DashboardServer(args.port, evidence, documents, groq_status=groq_status, vision=vision, scania=scania) as server:
        print(f"Academic evidence dashboard at http://{server.authority}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
