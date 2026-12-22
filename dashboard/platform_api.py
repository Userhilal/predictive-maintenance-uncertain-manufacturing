"""Manufacturing, fleet, decision and report routes of the local platform."""
import io
import json
from http.cookies import CookieError, SimpleCookie
from urllib.parse import parse_qs
from zipfile import ZipFile

from src import registry, reports
from src.integration.vision import MAX_IMAGE_BYTES, prepare_image
from src.manufacturing.fusion import aggregate
from src.rag.manufacturing import unavailable
from src.store import SESSION_HOURS, Conflict

GET = {"/api/session", "/api/platform", "/api/manufacturing/examples", "/api/fleet/vehicles",
       "/api/fleet/vehicle", "/api/decisions", "/api/reports"}
POST = {"/api/login", "/api/logout", "/api/manufacturing/predict", "/api/manufacturing/image",
        "/api/manufacturing/catalog-image", "/api/manufacturing/report", "/api/manufacturing/documents",
        "/api/fleet/evaluate", "/api/fleet/report", "/api/decisions/decide", "/api/work-orders/advance"}
COOKIE = "maintenance_session"


class Unavailable(Exception):
    """A local model or index is not installed."""


def fields(payload, required, optional=()):
    if not isinstance(payload, dict) or not set(required) <= set(payload) <= {*required, *optional}:
        raise ValueError("The request has missing or unexpected fields.")
    return payload


def integer(value, label):
    if type(value) is str and value.isascii() and value.isdigit() and len(value) <= 15:
        value = int(value)
    if type(value) is not int or not 0 <= value < 10 ** 15:
        raise ValueError(f"Send a valid {label} number.")
    return value


class Platform:
    def __init__(self, store, *, modes=None, inspector=None, documents=None, fleet=None, vision=None, examples=()):
        self.store, self.modes, self.inspector = store, modes, inspector
        self.documents, self.fleet, self.vision, self.examples = documents, fleet, vision, list(examples)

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
        return user["username"] if user else "local visitor"

    def dispatch(self, handler, method, path, query):
        try:
            if method == "GET":
                args = {key: values[0] for key, values in parse_qs(query, max_num_fields=4).items()}
                status, body, headers = 200, self.get(handler, path, args), {}
            elif path == "/api/manufacturing/image":
                args = {key: values[0] for key, values in parse_qs(query, max_num_fields=4).items()}
                status, body, headers = 200, self.upload(handler, args), {}
            else:
                status, body, headers = self.post(handler, path, self.json_body(handler))
        except Unavailable as exc:
            status, body, headers = 503, {"error": str(exc)}, {}
        except PermissionError as exc:
            status, body, headers = 403, {"error": str(exc)}, {}
        except Conflict as exc:
            status, body, headers = 409, {"error": str(exc)}, {}
        except (ValueError, TimeoutError) as exc:
            status, body, headers = 400, {"error": str(exc)}, {}
        handler.json_reply(status, body, headers)

    @staticmethod
    def body(handler, limit):
        length = int(handler.headers.get("Content-Length", "0"))
        if handler.headers.get("Transfer-Encoding") or not 1 <= length <= limit:
            raise ValueError(f"Send a body of 1 to {limit} bytes.")
        return handler.rfile.read(length)

    def json_body(self, handler):
        if handler.headers.get_content_type() != "application/json":
            raise ValueError("Send a JSON request body.")
        try:
            return json.loads(self.body(handler, 8192).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("The request body must be valid UTF-8 JSON.") from None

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
        if path == "/api/platform":
            loaded = {"ai4i_modes": self.modes, "vision_defects": self.inspector,
                      "scania_c1": self.fleet, "scania_survival": self.fleet}
            audit = self.store.audit()
            if not self.user(handler):
                audit["latest"] = []
            return {"models": [{"name": name, "loaded": loaded[name] is not None, **row}
                               for name, row in registry.models().items()],
                    "monitoring": self.store.monitoring(), "audit": audit}
        if path == "/api/decisions":
            return {"proposals": self.store.decision_center()}
        if path == "/api/reports":
            return self.store.report(integer(args.get("id"), "report"))
        fleet = self.need(self.fleet, "The SCANIA fleet package is not installed.")
        if path == "/api/fleet/vehicles":
            return fleet.vehicles(args.get("q", "")[:12])
        vehicle = integer(args.get("id"), "vehicle")
        return fleet.history(vehicle, args.get("sensor")) | {"events": self.store.history(vehicle)}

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
                raise PermissionError("Sign-in failed. Check the details, or wait 15 minutes after five attempts.")
            return 200, {"user": self.store.session(token)}, {
                "Set-Cookie": f"{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_HOURS * 3600}"}
        if path == "/api/logout":
            self.store.logout(self.token(handler))
            return 200, {"user": None}, {"Set-Cookie": f"{COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"}
        if path == "/api/manufacturing/predict":
            return 200, self.predict(fields(payload, ("record",))["record"], self.actor(handler)), {}
        if path == "/api/manufacturing/catalog-image":
            fields(payload, ("diagnosis", "image_id", "component"))
            return 200, self.catalog(payload, self.actor(handler)), {}
        if path == "/api/manufacturing/documents":
            documents = self.need(self.documents, "The manufacturing document index is not built.")
            return 200, documents.query(fields(payload, ("question",))["question"]), {}
        if path == "/api/manufacturing/report":
            identifier = integer(fields(payload, ("diagnosis",))["diagnosis"], "diagnosis")
            report = reports.manufacturing(self.store.prediction(identifier, "MANUFACTURING"))
            return 200, {"report": self.store.save_report("MANUFACTURING", identifier, report, self.actor(handler))}, {}
        if path == "/api/fleet/evaluate":
            fields(payload, ("vehicle", "step"))
            fleet = self.need(self.fleet, "The SCANIA fleet package is not installed.")
            result = fleet.evaluate(payload["vehicle"], payload["step"])
            identifier, proposal, historical = self.store.record_evaluation(result, self.actor(handler))
            return 200, result | {"id": identifier, "recorded_proposal": proposal, "older_than_latest": historical}, {}
        if path == "/api/fleet/report":
            identifier = integer(fields(payload, ("evaluation",))["evaluation"], "evaluation")
            evaluation = self.store.prediction(identifier, "SCANIA")
            proposal = next((row for row in self.store.decision_center() if row["prediction_id"] == identifier), None)
            report = reports.scania(evaluation, proposal, self.store.history(evaluation["vehicle"]))
            return 200, {"report": self.store.save_report("SCANIA", identifier, report, self.actor(handler))}, {}
        if path == "/api/decisions/decide":
            fields(payload, ("proposal", "version", "decision", "reason"))
            fleet = self.need(self.fleet, "The SCANIA fleet package is not installed.")
            return 200, self.store.decide(integer(payload["proposal"], "proposal"),
                                          integer(payload["version"], "version"), payload["decision"],
                                          payload["reason"], self.user(handler), fleet.sha256), {}
        fields(payload, ("work_order", "status"))
        return 200, self.store.advance(integer(payload["work_order"], "work order"), payload["status"], self.user(handler)), {}

    def predict(self, record, actor):
        modes = self.need(self.modes, "The AI4I failure-mode package is not installed.")
        prediction = modes.predict(record)
        relevant = prediction["detected"] + prediction.get("uncertain", [])
        diagnosis = {"record": record, "prediction": prediction, "visual": None, "fusion": aggregate(prediction),
                     "recommendations": self.documents.recommend(relevant) if self.documents else unavailable(relevant)}
        return diagnosis | {"id": self.store.record_diagnosis(diagnosis, actor)}

    def inspect(self, identifier, component, data, media_type, origin, actor):
        from PIL import Image, ImageOps

        inspector = self.need(self.inspector, "The visual inspection package is not installed.")
        diagnosis = self.store.prediction(identifier, "MANUFACTURING")
        aggregate(diagnosis["prediction"], None, component)
        _, metadata = prepare_image(data, media_type)
        with Image.open(io.BytesIO(data)) as image:
            visual = inspector.inspect(ImageOps.exif_transpose(image))
        digest = metadata["sha256"]
        role = ("NEW_PICTURE" if self.vision is None or digest not in self.vision.catalog_ids else
                "CATALOG_TEST_PICTURE" if digest in inspector.package["data"]["test_image_sha256"] else
                "CATALOG_TRAINING_PICTURE")
        visual |= {"image_sha256": digest, "component": component, "origin": origin, "picture_role": role}
        diagnosis = {key: diagnosis[key] for key in ("record", "prediction", "recommendations")} | {
            "visual": visual, "fusion": aggregate(diagnosis["prediction"], visual, component)}
        self.store.update_diagnosis(identifier, diagnosis, actor)
        return diagnosis | {"id": identifier}

    def upload(self, handler, args):
        data = self.body(handler, MAX_IMAGE_BYTES)
        return self.inspect(integer(args.get("diagnosis"), "diagnosis"), args.get("component", ""), data,
                            handler.headers.get_content_type(), "User upload", self.actor(handler))

    def catalog(self, payload, actor):
        vision = self.vision
        if vision is None or vision.archive is None:
            raise Unavailable("The original Kaggle archive is not configured.")
        if not isinstance(payload["image_id"], str) or payload["image_id"] not in vision.retained_ids:
            raise ValueError("Choose a retained catalog picture.")
        reference = vision.catalog_ids[payload["image_id"]]
        with ZipFile(vision.archive) as archive:
            data = archive.read(reference)
        return self.inspect(integer(payload["diagnosis"], "diagnosis"), payload["component"], data, None, f"Kaggle {reference}", actor)


def examples():
    """The lowest-UDI Validation row for each recorded outcome. No result decides the choice."""
    from src.manufacturing import ai4i_data as data

    held = data.load()["validation"]
    total = held["labels"].sum(axis=1)
    picks = [("No recorded failure", total == 0), *[
        (f"Recorded {data.MODE_NAMES[mode].lower()} only", (total == 1) & (held["labels"][:, i] == 1))
        for i, mode in enumerate(data.MODES)], ("Several recorded failures", total > 1)]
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
