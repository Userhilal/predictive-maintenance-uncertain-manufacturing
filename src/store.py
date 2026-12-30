"""Local SQLite record of predictions, proposals, human decisions, work orders and audit events."""
import hashlib
import hmac
import json
import secrets
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.decision_support import planning
from src.decision_support.labels import OWNER_INPUT

DEFAULT = Path(__file__).resolve().parents[1] / "data/processed/app/maintenance.sqlite3"
ROLES = ("operator", "approver")
ACTIONS = {"INSPECT": "Inspecter", "MONITOR": "Surveiller", "MAINTAIN": "Entretenir", "REPAIR": "Réparer", "REPLACE": "Remplacer",
           "EXPERT_REVIEW": "Demander un avis d'expert"}
DONE = {"APPROVED": "approuvée", "REJECTED": "refusée", "SUPERSEDED": "remplacée"}
TRANSITIONS = {"OPEN": ("IN_PROGRESS", "ON_HOLD", "CANCELLED"), "IN_PROGRESS": ("DONE", "ON_HOLD", "CANCELLED"),
               "ON_HOLD": ("IN_PROGRESS", "CANCELLED"), "DONE": (), "CANCELLED": ()}
STATUS = {"OPEN": "ouvert", "IN_PROGRESS": "en cours", "ON_HOLD": "en pause", "DONE": "terminé", "CANCELLED": "annulé"}
SESSION_HOURS = 8
RESOURCES = ("PERSON", "TOOL", "PART")
VISITOR = "visiteur local"  # Name written in the journal for somebody who is not signed in. No account may take it.
VERSION = 1
PROPOSALS = """(id INTEGER PRIMARY KEY, prediction_id INTEGER NOT NULL REFERENCES predictions,
  context TEXT NOT NULL CHECK(context IN ('SCANIA','MANUFACTURING')), equipment TEXT NOT NULL, vehicle INTEGER, step REAL,
  action TEXT NOT NULL, reason TEXT NOT NULL, package_sha256 TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('PENDING','APPROVED','REJECTED','SUPERSEDED')), version INTEGER NOT NULL,
  created TEXT NOT NULL, submitted_by TEXT NOT NULL, plan TEXT)"""
WORK_ORDERS = """(id INTEGER PRIMARY KEY, proposal_id INTEGER NOT NULL UNIQUE REFERENCES proposals, equipment TEXT NOT NULL,
  vehicle INTEGER, action TEXT NOT NULL, status TEXT NOT NULL, version INTEGER NOT NULL, created TEXT NOT NULL,
  created_by TEXT NOT NULL REFERENCES users, plan TEXT, closing TEXT)"""
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, salt BLOB NOT NULL, hash BLOB NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('operator','approver')), created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_failures(username TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS predictions(id INTEGER PRIMARY KEY, context TEXT NOT NULL, key TEXT UNIQUE,
  vehicle INTEGER, step REAL, payload TEXT NOT NULL, created TEXT NOT NULL, actor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS proposals{PROPOSALS};
CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY, proposal_id INTEGER NOT NULL UNIQUE REFERENCES proposals,
  decision TEXT NOT NULL CHECK(decision IN ('APPROVED','REJECTED')), username TEXT NOT NULL REFERENCES users,
  reason TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS work_orders{WORK_ORDERS};
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, prediction_id INTEGER NOT NULL REFERENCES predictions,
  payload TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, created TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
  object TEXT NOT NULL, detail TEXT NOT NULL, previous TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS agent_runs(id INTEGER PRIMARY KEY, context TEXT, status TEXT NOT NULL, mode TEXT NOT NULL,
  payload TEXT NOT NULL, created TEXT NOT NULL, actor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS resources(id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('PERSON','TOOL','PART')), quantity INTEGER NOT NULL CHECK(quantity>=0), note TEXT,
  version INTEGER NOT NULL, updated TEXT NOT NULL, updated_by TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS requests(day TEXT NOT NULL, route TEXT NOT NULL, status INTEGER NOT NULL, count INTEGER NOT NULL,
  total_ms REAL NOT NULL, max_ms REAL NOT NULL, buckets TEXT NOT NULL, PRIMARY KEY(day, route, status));
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'append only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT, 'append only'); END;
"""


class Conflict(Exception):
    """The record changed or the action was already taken."""


class PlanConflict(Conflict):
    """The plan needs a resource that another intervention already holds. A person may confirm it."""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)


def _text(value, label, maximum=500):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum:
        raise ValueError(f"Saisissez {label} de 1 à {maximum} caractères.")
    return value.strip()


class Store:
    def __init__(self, path=DEFAULT):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._open() as db:
            if db.execute("PRAGMA user_version").fetchone()[0] > VERSION:
                raise ValueError("Cette base vient d'une version plus récente de l'application. Mettez le projet à jour.")
            db.executescript(SCHEMA)
            if "context" not in {row["name"] for row in db.execute("PRAGMA table_info(proposals)")}:
                self._upgrade(db)
            if not self._has_closing(db):
                with self._write() as alone:  # Another program may have added the column in the meantime.
                    if not self._has_closing(alone):
                        alone.execute("ALTER TABLE work_orders ADD COLUMN closing TEXT")  # Older orders keep an empty closing note.
            # One proposal at a time for an analysis. A refused or replaced one allows a new submission.
            db.executescript("CREATE UNIQUE INDEX IF NOT EXISTS one_active_proposal ON proposals(prediction_id) "
                             f"WHERE status IN ('PENDING','APPROVED'); PRAGMA user_version={VERSION};")

    @staticmethod
    def _has_closing(db):
        return "closing" in {row["name"] for row in db.execute("PRAGMA table_info(work_orders)")}

    def _upgrade(self, db):
        """Rebuild two tables of an older database, after a full copy beside it. Every row is kept."""
        copy = self.path.with_name(f"{self.path.stem}.before-v{VERSION}{self.path.suffix}")
        if not copy.exists():
            with closing(sqlite3.connect(copy)) as target:
                db.backup(target)
        db.execute("PRAGMA foreign_keys=OFF")
        db.execute("BEGIN IMMEDIATE")
        try:
            if "context" not in {row["name"] for row in db.execute("PRAGMA table_info(proposals)")}:
                for table, columns, query in (
                    ("proposals", PROPOSALS, "SELECT p.id, p.prediction_id, 'SCANIA', 'Véhicule '||p.vehicle, p.vehicle, p.step, p.action, "
                     "p.reason, p.package_sha256, p.status, p.version, p.created, r.actor, NULL FROM proposals p "
                     "JOIN predictions r ON r.id=p.prediction_id"),
                    ("work_orders", WORK_ORDERS, "SELECT id, proposal_id, 'Véhicule '||vehicle, vehicle, action, status, 1, created, "
                     "created_by, NULL, NULL FROM work_orders")):
                    before = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    db.execute(f"CREATE TABLE upgraded_{table}{columns}")
                    if db.execute(f"INSERT INTO upgraded_{table} {query}").rowcount != before:
                        raise ValueError("La mise à jour de la base aurait perdu des lignes. Rien n'a été modifié.")
                    db.execute(f"DROP TABLE {table}")
                    db.execute(f"ALTER TABLE upgraded_{table} RENAME TO {table}")
                if db.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("La mise à jour de la base casserait un lien. Rien n'a été modifié.")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        db.execute("COMMIT")
        db.execute("PRAGMA foreign_keys=ON")

    @contextmanager
    def _open(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            yield db
        finally:
            db.close()

    @contextmanager
    def _write(self):
        """One immediate transaction, so concurrent approvals are serialized."""
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("COMMIT")

    @staticmethod
    def _audit(db, actor, action, subject, detail):
        last = db.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
        previous, created = last["hash"] if last else "0" * 64, now()
        text = json.dumps(detail, sort_keys=True)
        digest = hashlib.sha256("|".join((previous, created, actor, action, subject, text)).encode()).hexdigest()
        db.execute("INSERT INTO audit(created,actor,action,object,detail,previous,hash) VALUES(?,?,?,?,?,?,?)",
                   (created, actor, action, subject, text, previous, digest))

    # Accounts
    def add_user(self, username, password, role):
        username = _text(username, "username", 40)
        if username.casefold() == VISITOR:
            raise ValueError("Cet identifiant est réservé aux visiteurs sans compte.")
        if role not in ROLES:
            raise ValueError("Le rôle doit être operator ou approver.")
        if not isinstance(password, str) or len(password) < 10:
            raise ValueError("Choisissez un mot de passe d'au moins 10 caractères.")
        salt = secrets.token_bytes(16)
        with self._write() as db:
            if db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                raise Conflict("Cet identifiant existe déjà.")
            db.execute("INSERT INTO users VALUES(?,?,?,?,?)", (username, salt, _digest(password, salt), role, now()))
            self._audit(db, username, "USER_CREATED", f"user:{username}", {"role": role})

    def login(self, username, password):
        """Return a session token, or None. Five recent failures lock the name for 15 minutes."""
        if not isinstance(username, str) or not isinstance(password, str) or len(password) > 200:
            return None
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat(timespec="milliseconds")
        with self._open() as db:
            user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            failures = db.execute("SELECT COUNT(*) FROM login_failures WHERE username=? AND created>?",
                                  (username, cutoff)).fetchone()[0]
        expected = user["hash"] if user else b"\0" * 64
        valid = hmac.compare_digest(_digest(password, user["salt"] if user else b"\0" * 16), expected)
        with self._write() as db:
            if not (valid and user and failures < 5):
                db.execute("INSERT INTO login_failures VALUES(?,?)", (username[:40], now()))
                return None
            token = secrets.token_urlsafe(32)
            expires = (datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)).isoformat(timespec="milliseconds")
            db.execute("DELETE FROM login_failures WHERE username=?", (username,))
            db.execute("DELETE FROM sessions WHERE expires<?", (now(),))
            db.execute("INSERT INTO sessions VALUES(?,?,?)",
                       (hashlib.sha256(token.encode()).hexdigest(), username, expires))
            self._audit(db, username, "SIGNED_IN", f"user:{username}", {})
        return token

    def session(self, token):
        if not token:
            return None
        with self._open() as db:
            row = db.execute("SELECT u.username, u.role FROM sessions s JOIN users u USING(username) "
                             "WHERE s.token_hash=? AND s.expires>?",
                             (hashlib.sha256(token.encode()).hexdigest(), now())).fetchone()
        return dict(row) if row else None

    def logout(self, token):
        with self._write() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256((token or "").encode()).hexdigest(),))

    # Predictions and proposals
    def record_diagnosis(self, payload, actor):
        with self._write() as db:
            identifier = db.execute("INSERT INTO predictions(context,payload,created,actor) VALUES('MANUFACTURING',?,?,?)",
                                    (json.dumps(payload), now(), actor)).lastrowid
            self._audit(db, actor, "DIAGNOSIS_RECORDED", f"prediction:{identifier}",
                        {"status": payload["prediction"]["status"], "package": payload["prediction"]["package_sha256"]})
        return identifier

    @staticmethod
    def _role(db, actor):
        """The role of a signed-in person, or None for a visitor."""
        row = None if actor == VISITOR else db.execute("SELECT role FROM users WHERE username=?", (actor,)).fetchone()
        return row["role"] if row else None

    def update_diagnosis(self, identifier, payload, actor, *, before=None, assessment=False):
        """Save a new picture or a new impact assessment. An approved analysis is closed, a waiting proposal is withdrawn.

        A visitor never changes the analysis of a signed-in person. Only the author of a waiting proposal, or an approver,
        may change its analysis. `before` is the record the change was computed from: another change in between is refused.
        """
        with self._write() as db:
            row = db.execute("SELECT payload, actor FROM predictions WHERE id=? AND context='MANUFACTURING'", (identifier,)).fetchone()
            if row is None:
                raise ValueError("Lancez d'abord une prédiction.")
            active = db.execute("SELECT id, status, submitted_by FROM proposals WHERE prediction_id=? AND status IN ('PENDING','APPROVED')",
                                (identifier,)).fetchone()
            role = self._role(db, actor)
            if role is None and row["actor"] != actor:
                raise PermissionError("Cette analyse appartient à une personne connectée. Connectez-vous pour la modifier.")
            if active and active["status"] == "APPROVED":
                raise Conflict("Une intervention est déjà approuvée pour cette analyse. Lancez une nouvelle analyse.")
            if active and role != "approver" and active["submitted_by"] != actor:
                raise PermissionError("Une proposition attend une décision. Seuls son auteur ou un approbateur peuvent modifier cette analyse.")
            saved = json.loads(row["payload"])
            if role is None and any((item.get("assessment") or {}).get("context") == OWNER_INPUT for item in (saved, payload)):
                raise PermissionError("Connectez-vous avec un compte habilité pour modifier des valeurs d'exploitation.")
            if before is not None and saved != {key: before[key] for key in before if key not in ("id", "created", "actor")}:
                raise Conflict("Cette analyse a changé entre-temps. Rechargez-la et recommencez.")
            db.execute("UPDATE predictions SET payload=? WHERE id=?", (json.dumps(payload), identifier))
            visual, case = payload["visual"], payload.get("assessment")
            if assessment:
                self._audit(db, actor, "IMPACT_ASSESSED" if case else "IMPACT_REMOVED", f"prediction:{identifier}",
                            {"route": case["routing"]["route"], "rules": case["routing"]["rules"]["sha256"]} if case else {})
            else:
                self._audit(db, actor, "IMAGE_EVIDENCE_ADDED" if visual else "IMAGE_EVIDENCE_REMOVED", f"prediction:{identifier}",
                            {"visual_status": visual["status"], "image_sha256": visual["image_sha256"]} if visual else {})
            if active:
                self._supersede(db, actor, active["id"], identifier)

    def _supersede(self, db, actor, proposal, prediction):
        db.execute("UPDATE proposals SET status='SUPERSEDED', version=version+1 WHERE id=?", (proposal,))
        self._audit(db, actor, "PROPOSAL_SUPERSEDED", f"proposal:{proposal}", {"by_prediction": prediction})

    def prediction(self, identifier, context):
        with self._open() as db:
            row = db.execute("SELECT * FROM predictions WHERE id=? AND context=?", (identifier, context)).fetchone()
        if row is None:
            raise ValueError("Cette prédiction n'existe pas.")
        return json.loads(row["payload"]) | {"id": row["id"], "created": row["created"], "actor": row["actor"]}

    def record_evaluation(self, result, actor):
        """Store a fleet evaluation once. Create a proposal only at the vehicle's newest evaluated step.

        A visitor's evaluation never replaces a waiting proposal. It is kept, and the proposal waits for its decision.
        """
        vehicle, step = result["vehicle"], result["observation_step"]
        package = result["provenance"]["c1_package_sha256"]
        key = f"{vehicle}|{step!r}|{package}|{result['provenance']['survival_parameters_sha256']}"
        with self._write() as db:
            newest = db.execute("SELECT MAX(step) FROM predictions WHERE vehicle=?", (vehicle,)).fetchone()[0]
            existing = db.execute("SELECT id FROM predictions WHERE key=?", (key,)).fetchone()
            if existing:
                identifier = existing["id"]
            else:
                identifier = db.execute(
                    "INSERT INTO predictions(context,key,vehicle,step,payload,created,actor) VALUES('SCANIA',?,?,?,?,?,?)",
                    (key, vehicle, step, json.dumps(result), now(), actor)).lastrowid
                self._audit(db, actor, "VEHICLE_EVALUATED", f"prediction:{identifier}",
                            {"vehicle": vehicle, "step": step, "score": result["risk"]["score"], "package": package})
            if newest is None or step >= newest:
                stale = db.execute("SELECT id FROM proposals WHERE vehicle=? AND status='PENDING' AND prediction_id<>?",
                                   (vehicle, identifier)).fetchall()
                kept = stale and self._role(db, actor) is None
                for row in [] if kept else stale:
                    self._supersede(db, actor, row["id"], identifier)
                known = db.execute("SELECT 1 FROM proposals WHERE prediction_id=?", (identifier,)).fetchone()
                if result["proposal"] and not known and not kept:
                    proposal = db.execute(
                        "INSERT INTO proposals(prediction_id,context,equipment,vehicle,step,action,reason,package_sha256,status,"
                        "version,created,submitted_by) VALUES(?,'SCANIA',?,?,?,?,?,?,'PENDING',1,?,?)",
                        (identifier, f"Véhicule {vehicle}", vehicle, step, result["proposal"]["action"], result["proposal"]["reason"],
                         package, now(), actor)).lastrowid
                    self._audit(db, actor, "PROPOSAL_CREATED", f"proposal:{proposal}", {"prediction": identifier})
            row = db.execute("SELECT id,status,version FROM proposals WHERE prediction_id=?", (identifier,)).fetchone()
        return identifier, dict(row) if row else None, newest is not None and step < newest

    def waiting_proposal(self, vehicle):
        """The number of the vehicle's proposal that waits for a decision, or None."""
        with self._open() as db:
            row = db.execute("SELECT id FROM proposals WHERE vehicle=? AND status='PENDING'", (vehicle,)).fetchone()
        return row["id"] if row else None

    def submit(self, prediction_id, action, reason, plan, user):
        """Propose an intervention for a diagnosis. The software never submits one by itself."""
        if not user:
            raise PermissionError("Connectez-vous pour proposer une intervention.")
        reason, plan = _text(reason, "un motif"), planning.check(plan)
        with self._write() as db:
            row = db.execute("SELECT payload FROM predictions WHERE id=? AND context='MANUFACTURING'", (prediction_id,)).fetchone()
            if row is None:
                raise ValueError("Cette analyse n'existe pas.")
            diagnosis = json.loads(row["payload"])
            case = diagnosis.get("assessment")
            if not case:
                raise ValueError("Évaluez d'abord l'impact. L'orientation dépend de cette évaluation.")
            if not isinstance(action, str) or action not in ACTIONS:
                raise ValueError("Choisissez une intervention de la liste.")
            if db.execute("SELECT 1 FROM proposals WHERE prediction_id=? AND status IN ('PENDING','APPROVED')", (prediction_id,)).fetchone():
                raise Conflict("Une proposition existe déjà pour cette analyse.")
            route = case["routing"]
            plan |= {"route": route["route"], "outside_route": action not in route["actions"],
                     "suggested_priority": route["suggested_priority"]}
            proposal = db.execute(
                "INSERT INTO proposals(prediction_id,context,equipment,action,reason,package_sha256,status,version,created,submitted_by,plan) "
                "VALUES(?,'MANUFACTURING',?,?,?,?,'PENDING',1,?,?,?)",
                (prediction_id, case["equipment_id"], action, reason, diagnosis["prediction"]["package_sha256"], now(),
                 user["username"], json.dumps(plan))).lastrowid
            self._audit(db, user["username"], "PROPOSAL_CREATED", f"proposal:{proposal}",
                        {"prediction": prediction_id, "action": action, "route": route["route"], "outside_route": plan["outside_route"]})
        return {"proposal_id": proposal, "status": "PENDING", "version": 1}

    def proposal_context(self, proposal_id):
        with self._open() as db:
            row = db.execute("SELECT context FROM proposals WHERE id=?", (proposal_id,)).fetchone()
        return row["context"] if row else None

    def decide(self, proposal_id, version, decision, reason, user, current_package):
        if not user or user["role"] != "approver":
            raise PermissionError("Seul un approbateur connecté peut décider.")
        if decision not in ("APPROVED", "REJECTED"):
            raise ValueError("Choisissez approuver ou refuser.")
        reason = _text(reason, "un motif")
        with self._write() as db:
            row = db.execute("SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
            if row is None:
                raise ValueError("Cette proposition n'existe pas.")
            if row["status"] != "PENDING":
                raise Conflict(f"Cette proposition est déjà {DONE[row['status']]}. Rien n'a été modifié.")
            if row["version"] != version:
                raise Conflict("Cette proposition a changé depuis son ouverture. Rechargez-la et relisez-la.")
            if row["package_sha256"] != current_package:
                raise Conflict("Un autre modèle a produit cette proposition. Évaluez de nouveau "
                               + ("le véhicule." if row["context"] == "SCANIA" else "la machine."))
            if row["context"] == "MANUFACTURING" and row["submitted_by"] == user["username"]:
                raise PermissionError("Une autre personne doit valider votre proposition.")
            db.execute("UPDATE proposals SET status=?, version=version+1 WHERE id=?", (decision, proposal_id))
            db.execute("INSERT INTO decisions(proposal_id,decision,username,reason,created) VALUES(?,?,?,?,?)",
                       (proposal_id, decision, user["username"], reason, now()))
            self._audit(db, user["username"], f"PROPOSAL_{decision}", f"proposal:{proposal_id}", {"reason": reason})
            order = None
            if decision == "APPROVED":
                order = db.execute("INSERT INTO work_orders(proposal_id,equipment,vehicle,action,status,version,created,created_by,plan) "
                                   "VALUES(?,?,?,?,'OPEN',1,?,?,?)",
                                   (proposal_id, row["equipment"], row["vehicle"], row["action"], now(), user["username"], row["plan"])).lastrowid
                self._audit(db, user["username"], "WORK_ORDER_CREATED", f"work_order:{order}", {"proposal": proposal_id})
        return {"proposal_id": proposal_id, "decision": decision, "work_order_id": order}

    def advance(self, order_id, status, user, *, note=None, used=None, version=None):
        """Move a work order. Its end needs a written note, and a finished intervention takes its parts from the declared stock.

        `used` names the planned parts that were really used, all of them by default.
        """
        if not user:
            raise PermissionError("Connectez-vous pour modifier un ordre de travail.")
        with self._write() as db:
            row = db.execute("SELECT status, version, plan FROM work_orders WHERE id=?", (order_id,)).fetchone()
            if row is None:
                raise ValueError("Cet ordre de travail n'existe pas.")
            if not isinstance(status, str) or status not in STATUS:
                raise ValueError("Choisissez un état de la liste.")
            if status not in TRANSITIONS[row["status"]]:
                raise Conflict(f"Un ordre de travail ne peut pas passer de « {STATUS[row['status']]} » à « {STATUS[status]} ».")
            if version is not None and row["version"] != version:
                raise Conflict("Cet ordre de travail a changé depuis son ouverture. Rechargez-le et relisez-le.")
            detail, closing = {"from": row["status"], "to": status}, None
            if status in ("DONE", "CANCELLED"):
                note = _text(note, "un compte rendu" if status == "DONE" else "le motif de l'annulation")
                parts = self._parts(db, json.loads(row["plan"] or "null")) if status == "DONE" else {}
                chosen = list(parts) if used is None else used
                if not isinstance(chosen, list) or not all(isinstance(name, str) and name.casefold() in parts for name in chosen):
                    raise ValueError("Indiquez seulement des pièces prévues pour cette intervention.")
                chosen = [parts[key] for key in dict.fromkeys(name.casefold() for name in chosen)]
                empty = [part["name"] for part in chosen if not part["quantity"]]
                if empty:
                    raise Conflict(f"Stock déclaré à zéro : {', '.join(empty)}. Mettez le stock à jour, ou retirez la pièce des pièces utilisées.")
                for part in chosen:
                    db.execute("UPDATE resources SET quantity=quantity-1, version=version+1, updated=?, updated_by=? WHERE key=?",
                               (now(), user["username"], part["key"]))
                    self._audit(db, user["username"], "PART_USED", f"resource:{part['name']}",
                                {"work_order": order_id, "quantity": part["quantity"] - 1})
                closing = {"note": note, "by": user["username"], "at": now(), "used": [part["name"] for part in chosen]}
                detail |= {"note": note}
            db.execute("UPDATE work_orders SET status=?, version=version+1, closing=? WHERE id=?",
                       (status, json.dumps(closing) if closing else None, order_id))
            self._audit(db, user["username"], "WORK_ORDER_UPDATED", f"work_order:{order_id}", detail)
        return {"work_order_id": order_id, "status": status}

    def plan(self, order_id, version, plan, user, *, accept_conflicts=False):
        """Set the priority, dates and resources of an approved intervention. Its action never changes.

        A plan that needs a resource already taken is refused, unless the person confirms it. The journal keeps that choice.
        """
        if not user:
            raise PermissionError("Connectez-vous pour planifier un ordre de travail.")
        with self._write() as db:
            row = db.execute("SELECT status, version, plan FROM work_orders WHERE id=?", (order_id,)).fetchone()
            if row is None:
                raise ValueError("Cet ordre de travail n'existe pas.")
            if row["status"] not in planning.ACTIVE:
                raise Conflict("Cet ordre de travail est fermé. Son planning ne change plus.")
            if row["version"] != version:
                raise Conflict("Cet ordre de travail a changé depuis son ouverture. Rechargez-le et relisez-le.")
            before = json.loads(row["plan"] or "{}")
            plan = planning.check(plan, before=before, started=row["status"] == "IN_PROGRESS")
            own = f"work_order:{order_id}"
            others = [item for item in self._busy(db) if item[0] != own and item[0].startswith("work_order:")]
            # An overlap that was already there does not block a correction that leaves it unchanged.
            stock = self._stock(db)
            known = {(item["with"], name.casefold()) for item in planning.conflicts([(own, before), *others], stock).get(own, [])
                     for name in item["resources"]}
            clashes = [item | {"resources": new} for item in planning.conflicts([(own, plan), *others], stock).get(own, [])
                       if (new := [name for name in item["resources"] if (item["with"], name.casefold()) not in known])]
            short = set(planning.shortages([(own, plan), *others], stock).get(own, [])) - {name.casefold() for name in before.get("resources", [])}
            if short and not accept_conflicts:
                raise PlanConflict(f"Stock déclaré insuffisant : {', '.join(sorted(short))}. Changez la pièce, mettez le stock à jour, ou confirmez.")
            if clashes and not accept_conflicts:
                raise PlanConflict("Ressource déjà prise sur ce créneau : " + "; ".join(
                    f"{', '.join(item['resources'])} (ordre de travail nº {item['with'].partition(':')[2]})" for item in clashes)
                    + ". Changez le créneau ou la ressource, ou confirmez.")
            plan = {key: before[key] for key in ("route", "outside_route", "suggested_priority") if key in before} | plan
            db.execute("UPDATE work_orders SET plan=?, version=version+1 WHERE id=?", (json.dumps(plan), order_id))
            self._audit(db, user["username"], "WORK_ORDER_PLANNED", f"work_order:{order_id}",
                        {key: plan[key] for key in ("priority", "start", "hours", "resources", "assignee")}
                        | ({"accepted_conflicts": [item["with"] for item in clashes]} if clashes else {})
                        | ({"accepted_shortages": sorted(short)} if short else {}))
        return {"work_order_id": order_id, "version": version + 1}

    @staticmethod
    def _busy(db):
        """Every plan that may hold a resource: active work orders, then proposals waiting for a decision."""
        rows = db.execute("SELECT 'work_order:'||id, plan FROM work_orders WHERE status IN ('OPEN','IN_PROGRESS','ON_HOLD') "
                          "UNION ALL SELECT 'proposal:'||id, plan FROM proposals WHERE status='PENDING'").fetchall()
        return [(key, json.loads(plan)) for key, plan in rows if plan]

    # People, tools and parts, declared by hand. No stock and no working hours are supposed.
    @staticmethod
    def _stock(db):
        return {row["key"]: (row["kind"], row["quantity"]) for row in db.execute("SELECT key, kind, quantity FROM resources")}

    @staticmethod
    def _parts(db, plan):
        """The declared parts of a plan, by key."""
        names = planning._names(plan) if plan else {}
        return {row["key"]: dict(row) for row in db.execute("SELECT key, name, quantity FROM resources WHERE kind='PART' ORDER BY key")
                if row["key"] in names}

    def save_resource(self, name, kind, quantity, note, version, user):
        """Declare a resource, or change it when `version` is the one that was read. A quantity of zero keeps its history."""
        if not user:
            raise PermissionError("Connectez-vous pour déclarer une ressource.")
        name, note = _text(name, "un nom", 200), _text(note, "une remarque") if note else None
        if kind not in RESOURCES:
            raise ValueError("Choisissez une personne, un outil ou une pièce.")
        if type(quantity) is not int or not 0 <= quantity <= 100000:
            raise ValueError("La quantité est un nombre entier, de 0 à 100000.")
        with self._write() as db:
            row = db.execute("SELECT version FROM resources WHERE key=?", (name.casefold(),)).fetchone()
            if (row["version"] if row else 0) != version:
                raise Conflict("Cette ressource existe déjà ou a changé. Rechargez la liste." if row else "Cette ressource n'existe pas.")
            db.execute("INSERT INTO resources(key,name,kind,quantity,note,version,updated,updated_by) VALUES(?,?,?,?,?,1,?,?) "
                       "ON CONFLICT(key) DO UPDATE SET name=excluded.name, kind=excluded.kind, quantity=excluded.quantity, note=excluded.note, "
                       "version=version+1, updated=excluded.updated, updated_by=excluded.updated_by",
                       (name.casefold(), name, kind, quantity, note, now(), user["username"]))
            self._audit(db, user["username"], "RESOURCE_SAVED", f"resource:{name}", {"kind": kind, "quantity": quantity})
        return self.resources()

    def resources(self):
        """The declared resources with the plans that need them. A part shows what the active plans leave of the stock."""
        with self._open() as db:
            rows, busy = [dict(row) for row in db.execute("SELECT * FROM resources ORDER BY kind, key")], self._busy(db)
        for row in rows:
            row["needed_by"] = sorted(({"with": key, "start": plan["start"], "hours": plan["hours"]} for key, plan in busy
                                       if row["key"] in planning._names(plan)), key=lambda item: item["start"] or "9")
            row["left"] = row["quantity"] - len(row["needed_by"]) if row["kind"] == "PART" else None
            del row["key"]
        return rows

    # Views
    def latest_report(self, prediction_id):
        with self._open() as db:
            row = db.execute("SELECT id, created FROM reports WHERE prediction_id=? ORDER BY id DESC LIMIT 1", (prediction_id,)).fetchone()
        return dict(row) if row else None

    def latest_evaluation(self, vehicle, step=None):
        """The number of the saved analysis of a vehicle: of this readout, or the newest one."""
        with self._open() as db:
            row = db.execute("SELECT id FROM predictions WHERE vehicle=?1 AND (?2 IS NULL OR step=?2) ORDER BY step DESC, id DESC LIMIT 1", (vehicle, step)).fetchone()
        return row["id"] if row else None

    def evaluations(self, vehicle, limit=20):
        """The saved analyses of a vehicle, the newest first."""
        with self._open() as db:
            return [dict(row) for row in db.execute(
                "SELECT id, step, created, json_extract(payload,'$.risk.score') AS score, json_extract(payload,'$.risk.level') AS level "
                "FROM predictions WHERE vehicle=? ORDER BY step DESC, id DESC LIMIT ?", (vehicle, limit))]

    def active_on(self, equipment, context):
        """The proposals and interventions still open on one equipment, so that nobody asks for the same work twice."""
        with self._open() as db:
            return [dict(row) for row in db.execute(
                "SELECT p.id, p.prediction_id, p.status, p.action, w.id AS work_order_id, w.status AS work_order_status FROM proposals p "
                "LEFT JOIN work_orders w ON w.proposal_id=p.id WHERE p.equipment=? COLLATE NOCASE AND p.context=? "
                "AND (p.status='PENDING' OR w.status IN ('OPEN','IN_PROGRESS','ON_HOLD')) ORDER BY p.id", (equipment, context))]

    def unassessed(self, limit=200):
        """The latest diagnoses that announce a failure and whose impact nobody assessed."""
        with self._open() as db:
            rows = db.execute("SELECT id, json_extract(payload,'$.prediction.detected') AS detected FROM predictions WHERE context='MANUFACTURING' "
                              "AND json_extract(payload,'$.prediction.status') IN ('FAILURE_DETECTED','UNCERTAIN') "
                              "AND json_extract(payload,'$.assessment.equipment_id') IS NULL ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": row["id"], "detected": json.loads(row["detected"] or "[]")} for row in rows]

    def diagnoses(self, limit=2000):
        """The latest saved diagnoses, for the follow-up of the readings and of the scores."""
        with self._open() as db:
            return [json.loads(row[0]) for row in db.execute(
                "SELECT payload FROM predictions WHERE context='MANUFACTURING' ORDER BY id DESC LIMIT ?", (limit,))]

    def decision_center(self, prediction=None):
        """The latest proposals with their decision and work order, or those of one analysis.

        Everything that still waits for somebody comes first and is never cut by the limit.
        """
        live = "(p.status='PENDING' OR COALESCE(w.status,'') IN ('OPEN','IN_PROGRESS','ON_HOLD'))"
        with self._open() as db:
            proposals = db.execute(
                "SELECT p.*, json_extract(r.payload,'$.risk.score') AS score, json_extract(r.payload,'$.risk.threshold') AS threshold, "
                "json_extract(r.payload,'$.prediction.detected') AS detected, json_extract(r.payload,'$.assessment.routing.label') AS route, "
                "json_extract(r.payload,'$.assessment.routing.impact_range') AS impact, "
                "(SELECT json_group_array(json_object('mode', json_extract(m.value,'$.mode'), 'status', json_extract(m.value,'$.status'), 'score', json_extract(m.value,'$.score'), "
                "'threshold', json_extract(m.value,'$.threshold'), 'reliability', json_extract(m.value,'$.reliability'))) FROM json_each(r.payload,'$.prediction.modes') m "
                "WHERE json_extract(m.value,'$.status') IN ('DETECTED','UNCERTAIN')) AS signals, "
                "json_extract(r.payload,'$.fusion.state') AS evidence_state, json_extract(r.payload,'$.survival.extrapolated') AS extrapolated, "
                "CASE WHEN json_extract(r.payload,'$.assessment.currency') IS NOT NULL THEN json_object('context', json_extract(r.payload,'$.assessment.context'), "
                "'currency', json_extract(r.payload,'$.assessment.currency'), 'cost', json(json_extract(r.payload,'$.assessment.impact.additional_failure_consequence')), "
                "'missing', json_array_length(r.payload,'$.assessment.missing')) END AS estimate, "
                "d.decision, d.username AS decided_by, d.reason AS decision_reason, d.created AS decided, "
                "w.id AS work_order_id, w.status AS work_order_status, w.created AS work_order_created, "
                "w.version AS work_order_version, w.plan AS work_order_plan, w.closing FROM proposals p "
                "JOIN predictions r ON r.id=p.prediction_id LEFT JOIN decisions d ON d.proposal_id=p.id "
                "LEFT JOIN work_orders w ON w.proposal_id=p.id WHERE ?1 IS NULL OR p.prediction_id=?1 "
                f"ORDER BY p.status<>'PENDING', NOT {live}, p.id DESC LIMIT 100 + (SELECT COUNT(*) FROM proposals WHERE status='PENDING') "
                "+ (SELECT COUNT(*) FROM work_orders WHERE status IN ('OPEN','IN_PROGRESS','ON_HOLD'))", (prediction,)).fetchall()
            busy, stock = self._busy(db), self._stock(db)
            parts = {row["id"]: [part["name"] for part in self._parts(db, json.loads(row["work_order_plan"])).values()]
                     for row in proposals if row["work_order_plan"]}
        overlaps, short = planning.conflicts(busy, stock), planning.shortages(busy, stock)
        rows = []
        for row in map(dict, proposals):
            for key in ("plan", "work_order_plan", "closing", "detected", "impact", "signals", "estimate"):
                row[key] = json.loads(row[key]) if row[key] else None
            subject = f"work_order:{row['work_order_id']}" if row["work_order_id"] else f"proposal:{row['id']}"
            rows.append(row | {"planned_parts": parts.get(row["id"], []), "next_statuses": list(TRANSITIONS.get(row["work_order_status"], ())),
                               "conflicts": overlaps.get(subject, []), "shortages": short.get(subject, [])})
        return rows

    def records(self, limit=200):
        """The latest diagnoses and fleet evaluations, each with its newest saved report."""
        with self._open() as db:
            rows = [dict(row) for row in db.execute(
                "SELECT p.id, p.context, p.created, p.actor, p.vehicle, p.step, "
                "json_extract(p.payload,'$.prediction.status') AS status, json_extract(p.payload,'$.prediction.detected') AS detected, "
                "json_extract(p.payload,'$.visual.status') AS visual, json_extract(p.payload,'$.risk.level') AS level, "
                "json_extract(p.payload,'$.assessment.equipment_id') AS equipment, json_extract(p.payload,'$.assessment.routing.label') AS route, "
                "json_extract(p.payload,'$.risk.score') AS score, r.id AS report_id, r.created AS report_created "
                "FROM predictions p LEFT JOIN reports r ON r.id=(SELECT MAX(id) FROM reports WHERE prediction_id=p.id) "
                "ORDER BY p.id DESC LIMIT ?", (limit,))]
            total = db.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
        return {"total": total, "records": [row | {"detected": json.loads(row["detected"] or "[]")} for row in rows]}

    def history(self, vehicle=None, *, prediction=None):
        """Audit events of a vehicle, or of one analysis when `prediction` is given."""
        column, value = ("p.vehicle", vehicle) if prediction is None else ("p.id", prediction)
        with self._open() as db:
            objects = [f"prediction:{r[0]}" for r in db.execute(f"SELECT p.id FROM predictions p WHERE {column}=?", (value,))]
            proposals = f"SELECT q.id FROM proposals q JOIN predictions p ON p.id=q.prediction_id WHERE {column}=?"
            objects += [f"proposal:{r[0]}" for r in db.execute(proposals, (value,))]
            objects += [f"work_order:{r[0]}" for r in db.execute(f"SELECT id FROM work_orders WHERE proposal_id IN ({proposals})", (value,))]
            objects += [f"report:{r[0]}" for r in db.execute(f"SELECT r.id FROM reports r JOIN predictions p ON p.id=r.prediction_id WHERE {column}=?", (value,))]
            marks = ",".join("?" * len(objects))
            rows = db.execute(f"SELECT created,actor,action,object,detail FROM audit WHERE object IN ({marks}) ORDER BY seq",
                              objects).fetchall()
        return [dict(row) | {"detail": json.loads(row["detail"])} for row in rows]

    def monitoring(self):
        with self._open() as db:
            def grouped(sql):
                return {row[0]: row[1] for row in db.execute(sql)}
            return {
                "predictions": grouped("SELECT context,COUNT(*) FROM predictions GROUP BY context"),
                "manufacturing_outcomes": grouped("SELECT json_extract(payload,'$.prediction.status'),COUNT(*) "
                                                  "FROM predictions WHERE context='MANUFACTURING' GROUP BY 1"),
                "fleet_levels": grouped("SELECT json_extract(payload,'$.risk.level'),COUNT(*) "
                                        "FROM predictions WHERE context='SCANIA' GROUP BY 1"),
                "proposals": grouped("SELECT status,COUNT(*) FROM proposals GROUP BY status"),
                "routes": grouped("SELECT json_extract(payload,'$.assessment.routing.route'),COUNT(*) FROM predictions "
                                  "WHERE json_extract(payload,'$.assessment.routing.route') IS NOT NULL GROUP BY 1"),
                "work_orders": grouped("SELECT status,COUNT(*) FROM work_orders GROUP BY status"),
                "agent_runs": grouped("SELECT status,COUNT(*) FROM agent_runs GROUP BY status"),
                "agent_modes": grouped("SELECT mode,COUNT(*) FROM agent_runs GROUP BY mode"),
                "decisions": grouped("SELECT decision,COUNT(*) FROM decisions GROUP BY decision"),
                "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            }

    def audit(self, limit=50):
        with self._open() as db:
            rows = [dict(row) for row in db.execute("SELECT * FROM audit ORDER BY seq")]
        previous, intact = "0" * 64, True
        for row in rows:
            text = "|".join((previous, row["created"], row["actor"], row["action"], row["object"], row["detail"]))
            intact &= row["previous"] == previous and row["hash"] == hashlib.sha256(text.encode()).hexdigest()
            previous = row["hash"]
        return {"events": len(rows), "chain_intact": bool(intact), "latest": rows[:-limit - 1:-1]}

    # Agent runs
    def record_agent_run(self, run, actor):
        """Keep the whole run. The audit log holds its outcome and tools, not the question."""
        with self._write() as db:
            identifier = db.execute("INSERT INTO agent_runs(context,status,mode,payload,created,actor) VALUES(?,?,?,?,?,?)",
                                    (run["context"], run["status"], run["mode"], json.dumps(run), now(), actor)).lastrowid
            context = {"parent_run": run["parent_run"], "reused": run["reused"]} if run.get("parent_run") is not None else {}
            self._audit(db, actor, "AGENT_REFUSED" if run["status"] == "REFUSED" else "AGENT_ANSWERED", f"agent_run:{identifier}",
                        {"status": run["status"], "mode": run["mode"], "tools": [[row["tool"], row["status"]] for row in run["results"]]} | context)
        return identifier

    def agent_run(self, identifier, reader):
        """An authenticated author can reopen their own conversation, including existing records."""
        with self._open() as db:
            row = (db.execute("SELECT * FROM agent_runs WHERE id=? AND actor=?", (identifier, reader)).fetchone()
                   if self._role(db, reader) else None)
        if row is None:
            raise PermissionError("Cette demande à l'agent n'est pas accessible pour ce compte.")
        return json.loads(row["payload"]) | {"id": row["id"], "created": row["created"], "actor": row["actor"]}

    def recent_agent_runs(self, reader):
        """Bounded history of an account, including records made before continuations existed."""
        with self._open() as db:
            if not self._role(db, reader):
                raise PermissionError("Connectez-vous pour relire vos demandes.")
            rows = db.execute("SELECT id, context, status, created, json_extract(payload, '$.question') AS question "
                              "FROM agent_runs WHERE actor=? ORDER BY id DESC LIMIT 20", (reader,)).fetchall()
        return [dict(row) for row in rows]

    # Software monitoring
    def add_requests(self, rows):
        with self._write() as db:
            for (day, route, status), row in rows.items():
                kept = db.execute("SELECT * FROM requests WHERE day=? AND route=? AND status=?", (day, route, status)).fetchone()
                buckets = [a + b for a, b in zip(json.loads(kept["buckets"]), row["buckets"], strict=True)] if kept else row["buckets"]
                db.execute("INSERT OR REPLACE INTO requests VALUES(?,?,?,?,?,?,?)", (
                    day, route, status, row["count"] + (kept["count"] if kept else 0), row["total_ms"] + (kept["total_ms"] if kept else 0),
                    max(row["max_ms"], kept["max_ms"] if kept else 0), json.dumps(buckets)))

    def requests(self):
        with self._open() as db:
            return [dict(row) | {"buckets": json.loads(row["buckets"])} for row in db.execute("SELECT * FROM requests")]

    # Reports
    def save_report(self, kind, prediction_id, payload, actor):
        with self._write() as db:
            identifier = db.execute("INSERT INTO reports(kind,prediction_id,payload,created) VALUES(?,?,?,?)",
                                    (kind, prediction_id, json.dumps(payload), now())).lastrowid
            self._audit(db, actor, "REPORT_CREATED", f"report:{identifier}", {"kind": kind, "prediction": prediction_id})
        return identifier

    def report(self, identifier):
        with self._open() as db:
            row = db.execute("SELECT * FROM reports WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("Ce rapport n'existe pas.")
        return {"id": row["id"], "kind": row["kind"], "created": row["created"], **json.loads(row["payload"])}


def main():
    import argparse
    from getpass import getpass

    parser = argparse.ArgumentParser(description="Create a local account. The password is typed, never passed as an argument.")
    parser.add_argument("username")
    parser.add_argument("--role", choices=ROLES, required=True)
    parser.add_argument("--database", type=Path, default=DEFAULT)
    args = parser.parse_args()
    password = getpass("Password (at least 10 characters): ")
    if password != getpass("Repeat password: "):
        raise SystemExit("Les mots de passe diffèrent.")
    try:
        Store(args.database).add_user(args.username, password, args.role)
    except (ValueError, Conflict) as exc:
        raise SystemExit(str(exc)) from None
    print(f"Created {args.role} {args.username}.")


if __name__ == "__main__":
    main()
