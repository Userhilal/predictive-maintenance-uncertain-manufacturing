"""Serve the academic evidence dashboard on IPv4 loopback."""
import argparse
import json
import logging
import os
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from sqlite3 import DatabaseError
from threading import Lock
from time import monotonic, perf_counter
from urllib.parse import parse_qs
from zipfile import BadZipFile
from src.decision_support.impact import compare

from src.integration.evidence import Evidence
from src.integration.scania_research import ScaniaResearch
from src.integration.vision import MAX_IMAGE_BYTES, Vision
from src.rag.groq import GroqError, Services, configure_groq
from src.rag.scania import DEFAULT_INDEX, ScaniaDocuments
from src import registry, reports
from src.store import Store
from src.telemetry import place

from . import platform_api

SCRIPTS = ("core.js", "motion.js", "scene.js", "journey.js", "chart.js", "app.js", "diagnosis.js", "inspection.js", "simulate.js", "resources.js", "monitoring.js", "fleet.js", "decisions.js", "costs.js", "assistant.js",
           "agent.js", "assessment.js", "planning.js", "library.js", "reports.js", "admin.js", "research.js", "report.js")
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/logo.svg": ("logo.svg", "image/svg+xml"),
    **{f"/{name}": (name, "text/css; charset=utf-8") for name in ("app.css", "experience.css", "report.css")},
    **{f"/{name}": (name, "text/javascript; charset=utf-8") for name in SCRIPTS},
    **{f"/scenes/{name}.webp": (f"scenes/{name}.webp", "image/webp") for name in ("motor", "motor-spin", "truck", "hall", "works")},
}
HERE = Path(__file__).resolve().parent
# Requests that compute or write, by address and by minute. Far above a person's use: they stop a loop, not a user.
MAXIMUM_POSTS, MAXIMUM_LOGINS = 600, 30
ROUTES = platform_api.GET | platform_api.POST | {
    "/api/health", "/api/readiness", "/api/status", "/api/vision", "/api/vision/search", "/api/vision/preview", "/api/vision/upload",
    "/api/vision/analyze", "/api/ai4i", "/api/rag", "/api/scania/predict", "/api/decision/impact"}


def route(path):
    """The monitored name of an address. An unknown address is never stored."""
    path = path.partition("?")[0]
    return (path if path in ROUTES else "interface" if path in ASSETS else "/reports" if path.startswith("/reports/") else "inconnue")


class RateLimit:
    """Count the recent requests of each address in one sliding minute."""

    def __init__(self, seconds=60):
        self.seconds, self._lock, self._recent = seconds, Lock(), {}

    def accept(self, address, maximum):
        moment = monotonic()
        with self._lock:
            recent = self._recent.setdefault(address, deque())
            while recent and moment - recent[0] >= self.seconds:
                recent.popleft()
            if len(recent) >= maximum:
                return False
            recent.append(moment)
            if len(self._recent) > 1000:
                self._recent = {key: value for key, value in self._recent.items() if value and moment - value[-1] < self.seconds}
            return True


class DashboardServer(ThreadingHTTPServer):
    # A page opens many connections at once. The default queue of 5 refuses some on a busy computer.
    request_queue_size = 128
    # On Windows, address reuse would let a second server share the port while the old one keeps answering.
    allow_reuse_address = os.name != "nt"

    def __init__(self, port, evidence, documents=None, *, groq=None, vision=None, scania=None, platform=None, address="127.0.0.1"):
        super().__init__((address, port), Handler)
        self.posts, self.logins = RateLimit(), RateLimit()
        self.evidence = evidence
        self.documents = documents
        self.groq = groq or Services()
        self.vision = vision
        self.scania = scania
        self.platform = platform
        self.authority = f"127.0.0.1:{self.server_port}"


class Handler(BaseHTTPRequestHandler):
    timeout = 10
    answered = None

    def log_message(self, *_):
        """Avoid recording academic case identifiers or caller inputs."""

    def reply(self, status, body, media_type, headers=None):
        self.answered = status
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(body)))
        # The drawings never change while the page is open. Everything else is read again each time.
        self.send_header("Cache-Control", "max-age=3600" if media_type == "image/webp" else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def json_reply(self, status, payload, headers=None):
        self.reply(status, json.dumps(payload, allow_nan=False).encode(), "application/json", headers)

    def allowed(self):
        origin = self.headers.get("Origin")
        if self.headers.get("Host") == self.server.authority and origin in (
            None, f"http://{self.server.authority}"
        ):
            return True
        self.json_reply(403, {"error": "Utilisez l'adresse locale du tableau de bord."})
        return False

    def measured(self, action):
        started, self.answered = perf_counter(), None
        try:
            action()
        except (ConnectionError, TimeoutError):
            raise  # The browser left. Nobody waits for an answer.
        except Exception as exc:
            # The type and the place are enough to find the cause. The message may hold what the person typed.
            logging.getLogger(__name__).error("Unexpected error on %s (%s, %s)", route(self.path), type(exc).__name__, place(exc))
            if self.answered is None:
                self.close_connection = True
                self.json_reply(500, {"error": "Une erreur interne est survenue. Actualisez la page pour voir ce qui a été enregistré, puis réessayez."})
        finally:
            if self.server.platform:
                self.server.platform.telemetry.record(route(self.path), self.answered or 500, (perf_counter() - started) * 1000)

    def do_GET(self):
        self.measured(self.get)

    def do_POST(self):
        self.measured(self.post)

    def get(self):
        if not self.allowed():
            return
        path, _, query = self.path.partition("?")
        if path in ASSETS:
            name, kind = ASSETS[path]
            self.reply(200, (HERE / name).read_bytes(), kind)
        elif self.server.platform and path in platform_api.GET:
            self.server.platform.dispatch(self, "GET", path, query)
        elif self.server.platform and path.startswith("/reports/"):
            try:
                saved = self.server.platform.store.report(platform_api.integer(path.removeprefix("/reports/"), "rapport"))
                page = reports.html(reports.readable(saved, self.server.platform.user(self)))
            except ValueError:
                self.json_reply(404, {"error": "Ce rapport n'existe pas."})
            else:
                self.reply(200, page.encode(), "text/html; charset=utf-8")
        elif path == "/api/health":
            self.json_reply(200, {"status": "READY", "groq": self.server.groq.status()})
        elif path == "/api/readiness":
            platform = self.server.platform
            ready = {"ai4i_modes": bool(platform and platform.modes), "vision_defects": bool(platform and platform.inspector),
                     "scania_fleet": bool(platform and platform.fleet), "manufacturing_documents": bool(platform and platform.documents),
                     "scania_documents": bool(self.server.documents), "agent": bool(platform and platform.agent)}
            unavailable = [name for name, available in ready.items() if not available]
            self.json_reply(503 if unavailable else 200, {"status": "DEGRADED" if unavailable else "READY",
                                                         "modules": ready, "unavailable": unavailable})
        elif path == "/api/status":
            statuses = self.server.evidence.status()
            if self.server.documents:
                statuses["rag"] = self.server.documents.status()
            if self.server.vision:
                statuses["vision"].update(self.server.vision.status())
            if self.server.scania:
                statuses["scania"]["research_inference"] = self.server.scania.status()
            statuses["groq"] = self.server.groq.status()
            if self.server.platform:
                statuses["platform"] = self.server.platform.status()
            self.json_reply(200, statuses)
        elif path == "/api/vision/preview":
            args = parse_qs(query, max_num_fields=1) if "&" not in query else {}
            if not self.server.vision or set(args) != {"image_id"}:
                self.json_reply(404, {"error": "Choisissez une image disponible du catalogue."})
                return
            try:
                image, _ = self.server.vision.catalog_preview(args["image_id"][0])
            except (FileNotFoundError, KeyError):
                self.json_reply(404, {"error": "L'image d'origine n'est pas disponible en local."})
            except (ValueError, OSError, BadZipFile):
                self.json_reply(422, {"error": "L'image de l'archive n'a pas pu être décodée."})
            else:
                self.reply(200, image, "image/jpeg")
        elif path in ("/api/vision", "/api/vision/search"):
            args = parse_qs(query, max_num_fields=1) if "&" not in query else {}
            search = path.endswith("/search")
            field = "q" if search else "image_id"
            if set(args) != {field}:
                self.json_reply(400, {"error": "Fournissez un seul terme de recherche ou identifiant d'image."})
                return
            try:
                lookup = self.server.evidence.find_visual_references if search else self.server.evidence.visual_reference
                result = lookup(args[field][0])
            except ValueError as exc:
                self.json_reply(400, {"error": str(exc)})
                return
            except OSError:
                self.json_reply(503, {"error": "Le catalogue local est indisponible."})
                return
            self.json_reply(404 if result.get("status") == "REFERENCE_NOT_FOUND" else 200, result)
        else:
            self.json_reply(404, {"error": "Page introuvable."})

    def post(self):
        if not self.allowed():
            return
        path, _, query = self.path.partition("?")
        address = self.client_address[0]
        if not self.server.posts.accept(address, MAXIMUM_POSTS) or (path == "/api/login" and not self.server.logins.accept(address, MAXIMUM_LOGINS)):
            self.discard_body()
            self.json_reply(429, {"error": "Trop de demandes en une minute. Attendez un peu, puis recommencez."}, {"Retry-After": "60"})
            return
        if self.server.platform and path in platform_api.POST:
            self.server.platform.dispatch(self, "POST", path, query)
            return
        if self.path == "/api/groq/check":
            self.check_groq()
            return
        if self.path in ("/api/vision/upload", "/api/vision/analyze"):
            self.upload_image()
            return
        if self.path not in ("/api/ai4i", "/api/rag", "/api/scania/predict", "/api/decision/impact"):
            self.json_reply(404, {"error": "Adresse introuvable."})
            return
        if self.headers.get("Transfer-Encoding"):
            self.json_reply(415, {"error": "Envoyez un contenu JSON."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 8192:
                self.json_reply(413, {"error": "Envoyez un contenu JSON de 8192 octets maximum."})
                return
            body = self.rfile.read(length)
            if self.headers.get_content_type() != "application/json":
                self.json_reply(415, {"error": "Envoyez un contenu JSON."})
                return
            payload = json.loads(body.decode("utf-8"))
        except (ValueError, TimeoutError, RecursionError):
            self.json_reply(400, {"error": "Le contenu doit être du JSON UTF-8 valide."})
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
                    raise ValueError("Fournissez un seul cas de recherche SCANIA.")
                if self.server.scania is None:
                    self.json_reply(503, {"error": "Configurez le dossier d'entraînement d'origine de la flotte."})
                    return
                self.json_reply(200, self.server.scania.predict(payload["context_id"]))
                return
            result = self.server.evidence.predict_ai4i(payload)
        except ValueError as exc:
            self.json_reply(400, {"error": str(exc)})
            return
        self.json_reply(503 if result["status"] == "MODEL_PACKAGE_UNAVAILABLE" else 200, result)

    def discard_body(self):
        """Read a small refused body, then close. Windows can cut the answer of a connection closed with unread data."""
        self.close_connection = True
        length = self.headers.get("Content-Length", "0")
        if length.isascii() and length.isdecimal() and int(length) <= 65536:
            try:
                self.rfile.read(int(length))
            except OSError:  # The sender stopped or is too slow.
                pass

    def check_groq(self):
        """Ask each configured model one harmless question. It spends the free quota, so visitors cannot do it."""
        length = self.headers.get("Content-Length", "0")
        if not length.isdecimal() or int(length) > 64 or self.headers.get("Transfer-Encoding"):
            self.discard_body()
            self.json_reply(413, {"error": "Cette adresse n'attend aucun contenu."})
            return
        self.rfile.read(int(length))
        if not self.server.platform or not self.server.platform.user(self):
            self.json_reply(403, {"error": "Connectez-vous pour vérifier les services Groq."})
            return
        try:
            self.json_reply(200, {"groq": self.server.groq.check()})
        except GroqError as exc:
            self.json_reply(exc.status, {"error": str(exc)})
        except ValueError as exc:
            self.json_reply(503, {"error": str(exc)})

    def upload_image(self):
        if self.server.vision is None:
            self.json_reply(503, {"error": "Le service d'images est indisponible."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= MAX_IMAGE_BYTES or self.headers.get("Transfer-Encoding"):
                self.json_reply(413, {"error": "Envoyez une image de 4 Mio maximum."})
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
            self.json_reply(422, {"error": "Envoyez une image fixe JPEG, PNG ou WebP valide de moins de 20 mégapixels."})

    def query_documents(self, payload):
        if not isinstance(payload, dict) or "question" not in payload or set(payload) - {"question", "document", "page", "cloud_consent"}:
            raise ValueError("Fournissez une question, avec un filtre de document ou de page si besoin.")
        cloud_consent = payload.get("cloud_consent", False)
        if type(cloud_consent) is not bool:
            raise ValueError("Le consentement à l'envoi externe doit être explicite.")
        if not self.server.documents:
            self.json_reply(503, {"error": "Construisez l'index documentaire de la flotte pour activer la recherche."})
            return
        filters = {key: payload[key] for key in ("document", "page") if key in payload}
        self.json_reply(200, self.server.documents.query(payload["question"], use_cloud=cloud_consent, **filters))


def load_platform(vision, database=None):
    """Load each registered local package. A missing one disables its feature, a changed one stops startup."""
    from src.rag import manufacturing

    try:
        store = Store(database) if database else Store()
    except DatabaseError as exc:
        raise SystemExit(f"La base de données ne s'ouvre pas ({exc}). Elle n'a pas été modifiée. Restaurez une sauvegarde : "
                         "python -m src.backup restore SAUVEGARDE.zip NOUVEAU_DOSSIER") from None
    services = {}
    path, digest = registry.entry("ai4i_modes")
    if path.exists():
        from src.manufacturing.predict import ModePredictor
        services["modes"] = ModePredictor(path, digest)
        try:
            services["examples"] = platform_api.examples()
        except FileNotFoundError:
            pass
    from src.prediction.vision.numpy_clip import DEFAULT_WEIGHTS
    path, digest = registry.entry("vision_defects")
    if path.exists() and not DEFAULT_WEIGHTS.exists():
        print("The picture model is installed, but its public CLIP weights are not in the local cache. Pictures are not analysed.")
    elif path.exists():
        from src.prediction.vision.defects import DefectInspector
        services["inspector"] = DefectInspector(path, digest)
    if manufacturing.DEFAULT_INDEX.exists():
        services["documents"] = manufacturing.from_environment()
    path, digest = registry.entry("scania_c1")
    survival, survival_digest = registry.entry("scania_survival")
    if path.exists() and survival.exists():
        from src.fleet import Fleet
        services["fleet"] = Fleet(path, digest, survival, survival_digest)
    return platform_api.Platform(store, vision=vision, **services)


def load_agent(platform, evidence, papers, groq=None, groq_state="CREDENTIALS_MISSING"):
    """The agent needs LangGraph, which only the agent environment installs. Without it the application is unchanged."""
    try:
        from src.agent.llm import from_environment
        from src.agent.service import Agent
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.partition(".")[0] in ("langgraph", "pydantic"):
            return None
        raise
    return Agent(platform, evidence, papers, from_environment(groq, groq_state))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--ai4i-package", type=Path)
    parser.add_argument("--ai4i-integrity-sha256")
    parser.add_argument("--ai4i-explain", action="store_true", help="enable frozen SHAP explanations with verified dependencies")
    parser.add_argument("--vision-archive", type=Path, help="owner-local pinned Kaggle ZIP")
    parser.add_argument("--scania-train-dir", type=Path, help="original SCANIA Version 2 training-data directory")
    parser.add_argument("--database", type=Path, help="decision database, default data/processed/app/maintenance.sqlite3")
    parser.add_argument("--container", action="store_true",
                        help="listen inside a container. Publish the port on 127.0.0.1 only, as compose.yaml does")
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
    groq = Services(models, groq_status)
    if DEFAULT_INDEX.exists():
        try:
            documents = ScaniaDocuments(llm=groq.models.get("documents"), allow_cloud="documents" in groq.models,
                                        hybrid=os.getenv("RAG_ENABLE_LOCAL_HYBRID") == "1")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(f"SCANIA PDF index failed verification: {exc}")
    try:
        vision = Vision(args.vision_archive, groq.models.get("vision"), allow_uploads="vision" in groq.models)
    except (OSError, ValueError) as exc:
        parser.error(f"Vision archive verification failed: {exc}")
    scania = None
    if args.scania_train_dir:
        print("Verifying the original SCANIA training inputs and research artifacts…", flush=True)
        try:
            scania = ScaniaResearch(args.scania_train_dir)
        except (OSError, ValueError, KeyError) as exc:
            parser.error(f"SCANIA research artifact verification failed: {exc}")
    print("Loading the registered local models...", flush=True)
    try:
        platform = load_platform(vision, args.database)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(f"A registered model package failed verification: {exc}")
    try:
        platform.agent = load_agent(platform, evidence, documents, groq.models.get("agent"), groq_status["text"]["state"])
    except (ValueError, PermissionError) as exc:
        parser.error(f"The agent language model is not configured correctly: {exc}")
    if platform.agent:
        print(f"Maintenance agent: {platform.agent.status()['mode']}", flush=True)
    try:
        server = DashboardServer(args.port, evidence, documents, groq=groq, vision=vision, scania=scania, platform=platform,
                                 address="0.0.0.0" if args.container else "127.0.0.1")
    except OSError as exc:
        parser.error(f"Port {args.port} is not available. Close the other window that uses it, or choose another --port. ({exc})")
    with server:
        print(f"Academic evidence dashboard at http://{server.authority}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            platform.telemetry.flush()


if __name__ == "__main__":
    main()
