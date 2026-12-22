"""Local SQLite record of predictions, proposals, human decisions, work orders and audit events."""
import hashlib
import hmac
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "data/processed/app/maintenance.sqlite3"
ROLES = ("operator", "approver")
DONE = {"APPROVED": "approuvée", "REJECTED": "refusée", "SUPERSEDED": "remplacée"}
TRANSITIONS = {"OPEN": ("IN_PROGRESS", "CANCELLED"), "IN_PROGRESS": ("DONE", "CANCELLED"), "DONE": (), "CANCELLED": ()}
SESSION_HOURS = 8
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, salt BLOB NOT NULL, hash BLOB NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('operator','approver')), created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_failures(username TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS predictions(id INTEGER PRIMARY KEY, context TEXT NOT NULL, key TEXT UNIQUE,
  vehicle INTEGER, step REAL, payload TEXT NOT NULL, created TEXT NOT NULL, actor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS proposals(id INTEGER PRIMARY KEY, prediction_id INTEGER NOT NULL UNIQUE REFERENCES predictions,
  vehicle INTEGER NOT NULL, step REAL NOT NULL, action TEXT NOT NULL, reason TEXT NOT NULL, package_sha256 TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('PENDING','APPROVED','REJECTED','SUPERSEDED')), version INTEGER NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY, proposal_id INTEGER NOT NULL UNIQUE REFERENCES proposals,
  decision TEXT NOT NULL CHECK(decision IN ('APPROVED','REJECTED')), username TEXT NOT NULL REFERENCES users,
  reason TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS work_orders(id INTEGER PRIMARY KEY, proposal_id INTEGER NOT NULL UNIQUE REFERENCES proposals,
  vehicle INTEGER NOT NULL, action TEXT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users);
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, prediction_id INTEGER NOT NULL REFERENCES predictions,
  payload TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, created TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
  object TEXT NOT NULL, detail TEXT NOT NULL, previous TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS agent_runs(id INTEGER PRIMARY KEY, context TEXT, status TEXT NOT NULL, mode TEXT NOT NULL,
  payload TEXT NOT NULL, created TEXT NOT NULL, actor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS requests(day TEXT NOT NULL, route TEXT NOT NULL, status INTEGER NOT NULL, count INTEGER NOT NULL,
  total_ms REAL NOT NULL, max_ms REAL NOT NULL, buckets TEXT NOT NULL, PRIMARY KEY(day, route, status));
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'append only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT, 'append only'); END;
"""


class Conflict(Exception):
    """The record changed or the action was already taken."""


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
            db.executescript(SCHEMA)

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

    def update_diagnosis(self, identifier, payload, actor):
        with self._write() as db:
            changed = db.execute("UPDATE predictions SET payload=? WHERE id=? AND context='MANUFACTURING'",
                                 (json.dumps(payload), identifier)).rowcount
            if not changed:
                raise ValueError("Lancez d'abord une prédiction.")
            visual = payload["visual"]
            self._audit(db, actor, "IMAGE_EVIDENCE_ADDED" if visual else "IMAGE_EVIDENCE_REMOVED", f"prediction:{identifier}",
                        {"visual_status": visual["status"], "image_sha256": visual["image_sha256"]} if visual else {})

    def prediction(self, identifier, context):
        with self._open() as db:
            row = db.execute("SELECT * FROM predictions WHERE id=? AND context=?", (identifier, context)).fetchone()
        if row is None:
            raise ValueError("Cette prédiction n'existe pas.")
        return json.loads(row["payload"]) | {"id": row["id"], "created": row["created"], "actor": row["actor"]}

    def record_evaluation(self, result, actor):
        """Store a fleet evaluation once. Create a proposal only at the vehicle's newest evaluated step."""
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
                for row in stale:
                    db.execute("UPDATE proposals SET status='SUPERSEDED', version=version+1 WHERE id=?", (row["id"],))
                    self._audit(db, actor, "PROPOSAL_SUPERSEDED", f"proposal:{row['id']}", {"by_prediction": identifier})
                if result["proposal"] and not existing:
                    proposal = db.execute(
                        "INSERT INTO proposals(prediction_id,vehicle,step,action,reason,package_sha256,status,version,created) "
                        "VALUES(?,?,?,?,?,?,'PENDING',1,?)",
                        (identifier, vehicle, step, result["proposal"]["action"], result["proposal"]["reason"],
                         package, now())).lastrowid
                    self._audit(db, actor, "PROPOSAL_CREATED", f"proposal:{proposal}", {"prediction": identifier})
            row = db.execute("SELECT id,status,version FROM proposals WHERE prediction_id=?", (identifier,)).fetchone()
        return identifier, dict(row) if row else None, newest is not None and step < newest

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
                raise Conflict("Un autre modèle a produit cette proposition. Évaluez de nouveau le véhicule.")
            db.execute("UPDATE proposals SET status=?, version=version+1 WHERE id=?", (decision, proposal_id))
            db.execute("INSERT INTO decisions(proposal_id,decision,username,reason,created) VALUES(?,?,?,?,?)",
                       (proposal_id, decision, user["username"], reason, now()))
            self._audit(db, user["username"], f"PROPOSAL_{decision}", f"proposal:{proposal_id}", {"reason": reason})
            order = None
            if decision == "APPROVED":
                order = db.execute("INSERT INTO work_orders(proposal_id,vehicle,action,status,created,created_by) "
                                   "VALUES(?,?,?,'OPEN',?,?)",
                                   (proposal_id, row["vehicle"], row["action"], now(), user["username"])).lastrowid
                self._audit(db, user["username"], "WORK_ORDER_CREATED", f"work_order:{order}", {"proposal": proposal_id})
        return {"proposal_id": proposal_id, "decision": decision, "work_order_id": order}

    def advance(self, order_id, status, user):
        if not user:
            raise PermissionError("Connectez-vous pour modifier un ordre de travail.")
        with self._write() as db:
            row = db.execute("SELECT status FROM work_orders WHERE id=?", (order_id,)).fetchone()
            if row is None:
                raise ValueError("Cet ordre de travail n'existe pas.")
            if status not in TRANSITIONS[row["status"]]:
                raise Conflict(f"Un ordre de travail ne peut pas passer de {row['status']} à {status}.")
            db.execute("UPDATE work_orders SET status=? WHERE id=?", (status, order_id))
            self._audit(db, user["username"], "WORK_ORDER_UPDATED", f"work_order:{order_id}",
                        {"from": row["status"], "to": status})
        return {"work_order_id": order_id, "status": status}

    # Views
    def decision_center(self):
        with self._open() as db:
            proposals = db.execute(
                "SELECT p.*, json_extract(r.payload,'$.risk.score') AS score, json_extract(r.payload,'$.risk.threshold') AS threshold, "
                "d.decision, d.username AS decided_by, d.reason AS decision_reason, d.created AS decided, "
                "w.id AS work_order_id, w.status AS work_order_status, w.created AS work_order_created FROM proposals p "
                "JOIN predictions r ON r.id=p.prediction_id LEFT JOIN decisions d ON d.proposal_id=p.id "
                "LEFT JOIN work_orders w ON w.proposal_id=p.id ORDER BY p.status<>'PENDING', p.id DESC LIMIT 100").fetchall()
        return [dict(row) | {"next_statuses": list(TRANSITIONS.get(row["work_order_status"], ()))} for row in proposals]

    def records(self, limit=200):
        """The latest diagnoses and fleet evaluations, each with its newest saved report."""
        with self._open() as db:
            rows = [dict(row) for row in db.execute(
                "SELECT p.id, p.context, p.created, p.actor, p.vehicle, p.step, "
                "json_extract(p.payload,'$.prediction.status') AS status, json_extract(p.payload,'$.prediction.detected') AS detected, "
                "json_extract(p.payload,'$.visual.status') AS visual, json_extract(p.payload,'$.risk.level') AS level, "
                "json_extract(p.payload,'$.risk.score') AS score, r.id AS report_id, r.created AS report_created "
                "FROM predictions p LEFT JOIN reports r ON r.id=(SELECT MAX(id) FROM reports WHERE prediction_id=p.id) "
                "ORDER BY p.id DESC LIMIT ?", (limit,))]
            total = db.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
        return {"total": total, "records": [row | {"detected": json.loads(row["detected"] or "[]")} for row in rows]}

    def history(self, vehicle):
        with self._open() as db:
            objects = [f"prediction:{r[0]}" for r in db.execute("SELECT id FROM predictions WHERE vehicle=?", (vehicle,))]
            objects += [f"proposal:{r[0]}" for r in db.execute("SELECT id FROM proposals WHERE vehicle=?", (vehicle,))]
            objects += [f"work_order:{r[0]}" for r in db.execute("SELECT id FROM work_orders WHERE vehicle=?", (vehicle,))]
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
            self._audit(db, actor, "AGENT_REFUSED" if run["status"] == "REFUSED" else "AGENT_ANSWERED", f"agent_run:{identifier}",
                        {"status": run["status"], "mode": run["mode"], "tools": [[row["tool"], row["status"]] for row in run["results"]]})
        return identifier

    def agent_run(self, identifier):
        with self._open() as db:
            row = db.execute("SELECT * FROM agent_runs WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("Cette demande à l'agent n'existe pas.")
        return json.loads(row["payload"]) | {"id": row["id"], "created": row["created"], "actor": row["actor"]}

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
    args = parser.parse_args()
    password = getpass("Password (at least 10 characters): ")
    if password != getpass("Repeat password: "):
        raise SystemExit("Les mots de passe diffèrent.")
    try:
        Store().add_user(args.username, password, args.role)
    except (ValueError, Conflict) as exc:
        raise SystemExit(str(exc)) from None
    print(f"Created {args.role} {args.username}.")


if __name__ == "__main__":
    main()
