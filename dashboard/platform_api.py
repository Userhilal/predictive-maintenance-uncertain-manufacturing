"""Manufacturing, fleet, decision and report routes of the local platform."""
import io
import json
from http.cookies import CookieError, SimpleCookie
from sqlite3 import OperationalError
from urllib.parse import parse_qs
from zipfile import ZipFile

from src import dossier, monitoring, registry, reports, telemetry
from src.decision_support import labels, routing
from src.decision_support.case import assess
from src.integration.vision import FORMATS, MAX_IMAGE_BYTES, prepare_image
from src.manufacturing.fusion import aggregate
from src.rag import library
from src.rag.manufacturing import unavailable
from src.registry import Unavailable
from src.mlops import summary
from src.store import ACTIONS, SESSION_HOURS, VISITOR, Conflict, PlanConflict

GET = {"/api/overview", "/api/dossier", "/api/fleet/evaluation", "/api/evaluations", "/api/monitoring", "/api/resources", "/api/session", "/api/platform", "/api/manufacturing/examples",
       "/api/fleet/vehicles", "/api/fleet/vehicle", "/api/decisions", "/api/records", "/api/reports", "/api/agent/status", "/api/agent/run", "/api/agent/runs",
       "/api/experiments", "/api/manufacturing/diagnosis", "/api/decision/rules",
       "/api/documents", "/api/documents/file", "/api/documents/page"}
POST = {"/api/login", "/api/logout", "/api/manufacturing/predict", "/api/manufacturing/simulate", "/api/manufacturing/image",
        "/api/manufacturing/image/remove", "/api/manufacturing/catalog-image", "/api/manufacturing/report",
        "/api/manufacturing/documents", "/api/manufacturing/assessment", "/api/manufacturing/proposal", "/api/work-orders/plan", "/api/resources/save",
        "/api/documents/declare", "/api/documents/upload", "/api/documents/decide", "/api/documents/search",
        "/api/fleet/evaluate", "/api/fleet/report", "/api/decisions/decide", "/api/work-orders/advance",
        "/api/agent/ask"}
COOKIE = "maintenance_session"
NAMED = {"/api/overview", "/api/dossier", "/api/documents", "/api/decisions", "/api/records", "/api/fleet/vehicle", "/api/manufacturing/diagnosis"}  # Their answers hold names of people.
LIMITS = {"/api/manufacturing/assessment": 32768, "/api/agent/ask": 32768}  # Machine links make this form longer than the others.


def fields(payload, required, optional=()):
    if not isinstance(payload, dict) or not set(required) <= set(payload) <= {*required, *optional}:
        raise ValueError("La requête a des champs manquants ou inattendus.")
    return payload


def integer(value, label):
    if type(value) is str and value.isascii() and value.isdigit() and len(value) <= 15:
        value = int(value)
    if type(value) is not int or not 0 <= value < 10 ** 15:
        raise ValueError(f"Numéro de {label} invalide.")
    return value


class Platform:
    def __init__(self, store, *, modes=None, inspector=None, documents=None, fleet=None, vision=None, examples=()):
        self.store, self.modes, self.inspector = store, modes, inspector
        self.documents, self.fleet, self.vision, self.examples = documents, fleet, vision, list(examples)
        self.rules, self.library = routing.load(), library.Library(store)
        self.agent = None  # Set by the server when the agent environment is used.
        self.telemetry = telemetry.Telemetry(store)

    # Identity
    def token(self, handler):
        try:
            cookie = SimpleCookie(handler.headers.get("Cookie", "")).get(COOKIE)
        except CookieError:
            return None
        return cookie.value if cookie else None

    def user(self, handler):
        return self.store.session(self.token(handler))

    def actor(self, handler):
        user = self.user(handler)
        return user["username"] if user else VISITOR

    def dispatch(self, handler, method, path, query):
        try:
            if path == "/api/documents/file":
                args = {key: values[0] for key, values in parse_qs(query, max_num_fields=4).items()}
                data, kind = self.library.file(integer(args.get("id"), "document"), self.user(handler))
                handler.reply(200, data, kind, {"Content-Disposition": "inline"})
                return
            if method == "GET":
                args = {key: values[0] for key, values in parse_qs(query, max_num_fields=4).items()}
                status, body, headers = 200, self.get(handler, path, args), {}
            elif path == "/api/manufacturing/image":
                args = {key: values[0] for key, values in parse_qs(query, max_num_fields=4).items()}
                status, body, headers = 200, self.upload(handler, args), {}
            elif path == "/api/documents/upload":
                args = {key: values[0] for key, values in parse_qs(query, max_num_fields=4).items()}
                if not self.user(handler):
                    raise PermissionError("Connectez-vous pour importer un document.")
                data = self.body(handler, library.MAX_BYTES)
                status, body, headers = 200, self.library.receive(integer(args.get("document"), "document"), data, self.user(handler)), {}
            else:
                status, body, headers = self.post(handler, path, self.json_body(handler, LIMITS.get(path, 8192)))
            if path.startswith("/api/manufacturing/") and isinstance(body, dict):  # Every way to read a diagnosis goes through here.
                body = library.readable(body, self.user(handler))
            if path in NAMED and not self.user(handler):
                body = reports.masked(body)
        except Unavailable as exc:
            status, body, headers = 503, {"error": str(exc)}, {}
        except PermissionError as exc:
            status, body, headers = 403, {"error": str(exc)}, {}
        except PlanConflict as exc:
            status, body, headers = 409, {"error": str(exc), "status": "RESOURCE_CONFLICT"}, {}
        except Conflict as exc:
            status, body, headers = 409, {"error": str(exc)}, {}
        except UnicodeEncodeError:  # Half of an emoji, for example. It cannot be stored.
            status, body, headers = 400, {"error": "Le texte contient un caractère non valide."}, {}
        except OperationalError as exc:
            if "locked" not in str(exc):
                raise
            status, body, headers = 503, {"error": "La base de données est occupée par un autre programme. Réessayez dans un instant."}, {}
        except (ValueError, TimeoutError) as exc:
            status, body, headers = 400, {"error": str(exc)}, {}
        handler.json_reply(status, body, headers)

    @staticmethod
    def body(handler, limit):
        length = int(handler.headers.get("Content-Length", "0"))
        if handler.headers.get("Transfer-Encoding") or not 1 <= length <= limit:
            raise ValueError(f"Envoyez un contenu de 1 à {limit} octets.")
        return handler.rfile.read(length)

    def json_body(self, handler, limit=8192):
        if handler.headers.get_content_type() != "application/json":
            raise ValueError("Envoyez un contenu JSON.")
        try:
            return json.loads(self.body(handler, limit).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
            raise ValueError("Le contenu doit être du JSON UTF-8 valide.") from None

    # Reads
    def status(self):
        return {
            "manufacturing": self.modes.status() if self.modes else {"status": "MODEL_PACKAGE_UNAVAILABLE"},
            "inspection": self.inspector.status() if self.inspector else {"status": "MODEL_PACKAGE_UNAVAILABLE"},
            "manufacturing_documents": self.documents.status() if self.documents
            else {"status": "DOCUMENT_INDEX_UNAVAILABLE", "documents": []},
            "fleet": self.fleet.status() if self.fleet else {"status": "MODEL_PACKAGE_UNAVAILABLE"},
        }

    def get(self, handler, path, args):
        if path == "/api/session":
            return {"user": self.user(handler)}
        if path == "/api/manufacturing/examples":
            return {"examples": self.examples}
        if path == "/api/manufacturing/diagnosis":
            identifier = integer(args.get("id"), "analyse")
            return self.store.prediction(identifier, "MANUFACTURING") | {
                "events": self.store.history(prediction=identifier), "proposal": next(iter(self.store.decision_center(identifier)), None)}
        if path == "/api/overview":
            return dossier.overview(self.store, self.fleet)
        if path == "/api/dossier":
            if args.get("context") not in ("MANUFACTURING", "SCANIA"):
                raise ValueError("Choisissez une activité.")
            return dossier.case(self.store, args["context"], integer(args.get("id"), "analyse"), bool(self.user(handler)))
        if path == "/api/documents":
            return self.library.list(self.user(handler))
        if path == "/api/documents/page":
            return self.library.page(integer(args.get("id"), "document"), integer(args.get("page"), "page"), self.user(handler))
        if path == "/api/decision/rules":
            return self.rules | {"routes": routing.ROUTES, "actions": ACTIONS, "route_actions": routing.ACTIONS,
                                 "impact_levels": routing.LEVEL_NAMES, "labels": labels.EVERYTHING}
        if path == "/api/platform":
            loaded = {"ai4i_modes": self.modes, "vision_defects": self.inspector,
                      "scania_c1": self.fleet, "scania_survival": self.fleet}
            audit = self.store.audit()
            if not self.user(handler):
                audit["latest"] = []
            counts = self.store.monitoring()
            return {"models": [{"name": name, "loaded": loaded[name] is not None, **row}
                               for name, row in registry.models().items()],
                    "monitoring": counts, "audit": audit, "operations": self.telemetry.summary() | {
                        "abstention": telemetry.abstention(counts["manufacturing_outcomes"])}}
        if path == "/api/agent/status":
            return self.agent.status() if self.agent else {"status": "AGENT_UNAVAILABLE", "mode": None, "tools": []}
        if path in ("/api/agent/run", "/api/agent/runs"):
            user = self.user(handler)
            if not user:
                raise PermissionError("Connectez-vous pour relire vos demandes.")
            if path == "/api/agent/runs":
                return {"runs": self.store.recent_agent_runs(user["username"])}
            run = self.store.agent_run(integer(args.get("id"), "demande"), user["username"])
            run["memory"] = run.pop("continuation", {}).get("memory")
            return run
        if path == "/api/monitoring":
            return monitoring.summary(self.store.diagnoses(), self.modes.sha256 if self.modes else None)
        if path == "/api/resources":
            if not self.user(handler):  # The list names people.
                raise PermissionError("Connectez-vous pour voir les ressources.")
            return {"resources": self.store.resources()}
        if path == "/api/experiments":
            return summary.read()
        if path == "/api/evaluations":
            return self.evaluations()
        if path == "/api/decisions":
            return {"proposals": self.store.decision_center()}
        if path == "/api/records":
            return self.store.records()
        if path == "/api/reports":
            return reports.readable(self.store.report(integer(args.get("id"), "rapport")), self.user(handler))
        fleet = self.need(self.fleet, "Le modèle de surveillance de flotte n'est pas installé.")
        if path == "/api/fleet/vehicles":
            return fleet.vehicles(args.get("q", "")[:12], offset=integer(args.get("offset", "0"), "page"),
                                  by_risk=args.get("sort") == "risk")
        if path == "/api/fleet/evaluation":
            return self.saved_evaluation(integer(args.get("id"), "analyse"))
        vehicle = integer(args.get("id"), "véhicule")
        return fleet.history(vehicle, args.get("sensor")) | {"events": self.store.history(vehicle), "evaluations": self.store.evaluations(vehicle)}

    def evaluations(self):
        """Measured results from docs/modeling, shown only for the packages that are loaded."""
        def load(name):
            path = registry.ROOT / "docs/modeling" / name
            return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

        fleet, documents = load("scania_holdout_evaluation.json"), load("manufacturing_rag_evaluation.json")
        if not self.fleet or not fleet or fleet["c1_package_sha256"] != self.fleet.sha256:
            fleet = None
        modes, comparison = self.modes and self.modes.status(), load("ai4i_modes_summary.json")
        if modes and comparison and comparison["comparison"]["served_package_sha256"] != modes["package_sha256"]:
            comparison = None
        shares = load("ai4i_importance.json")
        if modes and shares and shares["served_package_sha256"] != modes["package_sha256"]:
            shares = None
        modes = modes and {"comparison": comparison, "status": modes, "importance": shares}
        pictures, repeated = self.inspector and self.inspector.status(), load("vision_validation.json")
        if not pictures or not repeated or repeated["served_package_sha256"] != pictures["package_sha256"]:
            repeated = None
        unseen = load("vision_unseen_pictures.json")
        if not pictures or not unseen or unseen["package_sha256"] != pictures["package_sha256"]:
            unseen = None
        return {"ai4i": modes, "vision": pictures.get("test") if pictures else None, "vision_validation": repeated, "vision_unseen": unseen,
                "scania": fleet, "documents": documents if self.documents else None,
                "documents_fr": load("manufacturing_rag_evaluation_fr.json") if self.documents else None}

    @staticmethod
    def need(service, message):
        if service is None:
            raise Unavailable(message)
        return service

    # Writes
    def post(self, handler, path, payload):
        if path == "/api/login":
            fields(payload, ("username", "password"))
            token = self.store.login(payload["username"], payload["password"])
            if token is None:
                raise PermissionError("Connexion refusée. Vérifiez vos identifiants, ou attendez 15 minutes après cinq essais.")
            return 200, {"user": self.store.session(token)}, {
                "Set-Cookie": f"{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_HOURS * 3600}"}
        if path == "/api/logout":
            self.store.logout(self.token(handler))
            return 200, {"user": None}, {"Set-Cookie": f"{COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"}
        if path == "/api/manufacturing/predict":
            return 200, self.predict(fields(payload, ("record",))["record"], self.actor(handler), self.user(handler)), {}
        if path == "/api/manufacturing/simulate":
            fields(payload, ("before", "after"), ("vary",))
            modes = self.need(self.modes, "Le modèle de diagnostic industriel n'est pas installé.")
            return 200, modes.simulate(payload["before"], payload["after"], payload.get("vary")), {}
        if path == "/api/manufacturing/image/remove":
            identifier = integer(fields(payload, ("diagnosis",))["diagnosis"], "diagnostic")
            return 200, self.record_visual(identifier, None, "unknown", self.actor(handler)), {}
        if path == "/api/manufacturing/catalog-image":
            fields(payload, ("diagnosis", "image_id", "component"))
            return 200, self.catalog(payload, self.actor(handler)), {}
        if path == "/api/manufacturing/documents":
            documents = self.need(self.documents, "L'index documentaire industriel n'est pas construit.")
            return 200, documents.query(fields(payload, ("question",))["question"]), {}
        if path == "/api/manufacturing/report":
            identifier = integer(fields(payload, ("diagnosis",))["diagnosis"], "diagnostic")
            return 200, {"report": self.report("MANUFACTURING", identifier, self.actor(handler))}, {}
        if path == "/api/documents/declare":
            fields(payload, ("title", "collection", "owner", "version", "rights", "confidentiality"))
            return 200, self.library.declare(payload, self.user(handler)), {}
        if path == "/api/documents/decide":
            fields(payload, ("document", "decision", "reason"))
            return 200, self.library.decide(integer(payload["document"], "document"), payload["decision"], payload["reason"], self.user(handler)), {}
        if path == "/api/documents/search":
            fields(payload, ("question", "context"))
            if payload["context"] not in tuple(library.BY_CONTEXT):
                raise ValueError("Choisissez une activité.")
            return 200, self.library.query(payload["question"], payload["context"], self.user(handler)), {}
        if path == "/api/manufacturing/assessment":
            fields(payload, ("diagnosis", "values"))
            return 200, self.assess(integer(payload["diagnosis"], "diagnostic"), payload["values"], self.actor(handler)), {}
        if path == "/api/manufacturing/proposal":
            fields(payload, ("diagnosis", "action", "reason", "plan"))
            return 200, self.store.submit(integer(payload["diagnosis"], "diagnostic"), payload["action"], payload["reason"],
                                          payload["plan"], self.user(handler)), {}
        if path == "/api/work-orders/plan":
            fields(payload, ("work_order", "version", "plan"), ("accept_conflicts",))
            return 200, self.store.plan(integer(payload["work_order"], "ordre de travail"), integer(payload["version"], "version"),
                                        payload["plan"], self.user(handler), accept_conflicts=payload.get("accept_conflicts") is True), {}
        if path == "/api/resources/save":
            fields(payload, ("name", "kind", "quantity", "note", "version"))
            return 200, {"resources": self.store.save_resource(*(payload[key] for key in ("name", "kind", "quantity", "note", "version")),
                                                               self.user(handler))}, {}
        if path == "/api/fleet/evaluate":
            fields(payload, ("vehicle", "step"))
            return 200, self.evaluate(payload["vehicle"], payload["step"], self.actor(handler)), {}
        if path == "/api/fleet/report":
            identifier = integer(fields(payload, ("evaluation",))["evaluation"], "évaluation")
            return 200, {"report": self.report("SCANIA", identifier, self.actor(handler))}, {}
        if path == "/api/decisions/decide":
            fields(payload, ("proposal", "version", "decision", "reason"))
            proposal = integer(payload["proposal"], "proposition")
            service = self.need(self.modes, "Le modèle de diagnostic industriel n'est pas installé.") \
                if self.store.proposal_context(proposal) == "MANUFACTURING" \
                else self.need(self.fleet, "Le modèle de surveillance de flotte n'est pas installé.")
            return 200, self.store.decide(proposal, integer(payload["version"], "version"), payload["decision"],
                                          payload["reason"], self.user(handler), service.sha256), {}
        if path == "/api/agent/ask":
            agent = self.need(self.agent, "L'agent de maintenance n'est pas installé. Lancez l'application avec l'option -Agent.")
            return 200, agent.ask(payload, self.actor(handler), self.user(handler)), {}
        fields(payload, ("work_order", "status"), ("note", "used", "version"))
        return 200, self.store.advance(integer(payload["work_order"], "ordre de travail"), payload["status"], self.user(handler),
                                       note=payload.get("note"), used=payload.get("used"),
                                       version=integer(payload["version"], "version") if "version" in payload else None), {}

    def evaluate(self, vehicle, step, actor):
        """Score one recorded readout and save it. The store applies the proposal rule."""
        fleet = self.need(self.fleet, "Le modèle de surveillance de flotte n'est pas installé.")
        result = fleet.evaluate(vehicle, step)
        identifier, proposal, historical = self.store.record_evaluation(result, actor)
        return result | {"id": identifier, "recorded_proposal": proposal, "older_than_latest": historical,
                         "waiting_proposal": self.store.waiting_proposal(vehicle)}

    def saved_evaluation(self, identifier):
        """A recorded analysis of a vehicle, exactly as it was saved, with the present state of its proposal."""
        saved = self.store.prediction(identifier, "SCANIA")
        proposal = next(iter(self.store.decision_center(identifier)), None)
        newest = self.store.latest_evaluation(saved["vehicle"])
        return saved | {"recorded_proposal": {key: proposal[key] for key in ("id", "status", "version")} if proposal else None,
                        "older_than_latest": newest != identifier, "waiting_proposal": self.store.waiting_proposal(saved["vehicle"])}

    def report(self, kind, identifier, actor):
        """Freeze a stored analysis into a report and return its number."""
        record = self.store.prediction(identifier, kind)
        proposal = next(iter(self.store.decision_center(identifier)), None)
        if kind == "MANUFACTURING":
            content = reports.manufacturing(record, proposal, self.store.history(prediction=identifier))
        else:
            content = reports.scania(record, proposal, self.store.history(record["vehicle"]))
        return self.store.save_report(kind, identifier, content, actor)

    def predict(self, record, actor, user=None):
        modes = self.need(self.modes, "Le modèle de diagnostic industriel n'est pas installé.")
        prediction = modes.predict(record)
        relevant = prediction["detected"] + prediction.get("uncertain", [])
        diagnosis = {"record": record, "prediction": prediction, "visual": None, "fusion": aggregate(prediction), "assessment": None,
                     "recommendations": self.documents.recommend(relevant) if self.documents else unavailable(relevant),
                     "documents": self.library.for_modes(relevant, user)}
        return diagnosis | {"id": self.store.record_diagnosis(diagnosis, actor)}

    def inspect(self, identifier, component, data, media_type, origin, actor):
        from PIL import Image, ImageOps

        from src.prediction.vision.defects import DUPLICATE_COSINE

        inspector = self.need(self.inspector, "Le modèle d'analyse d'images n'est pas installé.")
        diagnosis = self.store.prediction(identifier, "MANUFACTURING")
        aggregate(diagnosis["prediction"], None, component)
        _, metadata = prepare_image(data, media_type)
        with Image.open(io.BytesIO(data), formats=list(FORMATS.values())) as image:
            visual = inspector.inspect(ImageOps.exif_transpose(image))
        digest = metadata["sha256"]
        role = ("NEW_PICTURE" if self.vision is None or digest not in self.vision.catalog_ids else
                "CATALOG_TEST_PICTURE" if digest in inspector.package["data"]["test_image_sha256"] else
                "CATALOG_TRAINING_PICTURE")
        if role == "NEW_PICTURE" and (visual.get("scope_similarity") or 0) > DUPLICATE_COSINE:  # A copy with another size or format.
            role = "NEAR_TRAINING_PICTURE"
        visual |= {"image_sha256": digest, "component": component, "origin": origin, "picture_role": role}
        return self.record_visual(identifier, visual, component, actor)

    def record_visual(self, identifier, visual, component, actor):
        """Attach, replace or remove the picture evidence. The reading results never change.

        The routing depends on the agreement with the picture, so a saved assessment is computed again.
        """
        stored = self.store.prediction(identifier, "MANUFACTURING")
        diagnosis = {key: stored[key] for key in ("record", "prediction", "recommendations", "documents") if key in stored} | {
            "visual": visual, "fusion": aggregate(stored["prediction"], visual, component)}
        diagnosis["assessment"] = assess(diagnosis["prediction"], diagnosis["fusion"], stored["assessment"]["inputs"], self.rules) \
            if stored.get("assessment") else None
        self.store.update_diagnosis(identifier, diagnosis, actor, before=stored)
        return diagnosis | {"id": identifier}

    def assess(self, identifier, values, actor):
        """Save the impact, the comparison and the routing computed from the user's own figures. None removes them."""
        stored = self.store.prediction(identifier, "MANUFACTURING")
        diagnosis = {key: stored[key] for key in ("record", "prediction", "recommendations", "documents", "visual", "fusion") if key in stored}
        diagnosis["assessment"] = None if values is None else assess(diagnosis["prediction"], diagnosis["fusion"], values, self.rules)
        self.store.update_diagnosis(identifier, diagnosis, actor, before=stored, assessment=True)
        return diagnosis | {"id": identifier}

    def upload(self, handler, args):
        data = self.body(handler, MAX_IMAGE_BYTES)
        return self.inspect(integer(args.get("diagnosis"), "diagnostic"), args.get("component", ""), data,
                            handler.headers.get_content_type(), "Image fournie par l'utilisateur", self.actor(handler))

    def catalog(self, payload, actor):
        vision = self.vision
        if vision is None or vision.archive is None:
            raise Unavailable("La bibliothèque d'images de référence n'est pas configurée.")
        if not isinstance(payload["image_id"], str) or payload["image_id"] not in vision.retained_ids:
            raise ValueError("Choisissez une image retenue du catalogue.")
        reference = vision.catalog_ids[payload["image_id"]]
        with ZipFile(vision.archive) as archive:
            data = archive.read(reference)
        return self.inspect(integer(payload["diagnosis"], "diagnostic"), payload["component"], data, None, f"Kaggle {reference}", actor)


def examples():
    """The lowest-UDI Validation row for each recorded outcome. No result decides the choice."""
    from src.manufacturing import ai4i_data as data
    from src.manufacturing.predict import NAMES

    held = data.load()["validation"]
    total = held["labels"].sum(axis=1)
    picks = [("Aucune panne enregistrée", total == 0), *[
        (f"{NAMES[mode]}, sans autre panne ({mode})", (total == 1) & (held["labels"][:, i] == 1))
        for i, mode in enumerate(data.MODES)], ("Plusieurs pannes enregistrées", total > 1)]
    result = []
    for label, mask in picks:
        if not mask.any():
            continue
        row = int(min(mask.nonzero()[0], key=lambda i: held["udi"][i]))
        result.append({"label": label, "udi": int(held["udi"][row]),
                       "recorded_modes": [m for i, m in enumerate(data.MODES) if held["labels"][row, i]],
                       "record": {"product_type": str(held["type"][row]),
                                  **dict(zip(data.FIELDS, held["values"][row].tolist(), strict=True))}})
    return result
