"""Backup of what people recorded: the database and the imported documents, in one checked ZIP file.

The database is copied with the SQLite backup function, so the application may keep running. A restore never overwrites: it writes
to a new folder, and the person then starts the application on it. The ZIP holds accounts and private documents: keep it private.

    python -m src.backup create [--database FILE] [--folder FOLDER]
    python -m src.backup verify BACKUP.zip
    python -m src.backup restore BACKUP.zip NEW_FOLDER
"""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from src.store import DEFAULT, Store

SCHEMA = "maintenance-backup-v1"
DATABASE, DOCUMENTS = "maintenance.sqlite3", "documents/"
FOLDER = Path(__file__).resolve().parents[1] / "data/backups"


def _counts(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("La base de données est abîmée.")
        names = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {name: db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in names}


def create(database=DEFAULT, folder=FOLDER):
    """Write a new backup and return its path. It is read again before it is announced."""
    database, folder = Path(database), Path(folder)
    if not database.exists():
        raise ValueError(f"Aucune base à sauvegarder : {database}")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"maintenance-{datetime.now():%Y%m%d-%H%M%S-%f}.zip"
    with TemporaryDirectory(dir=folder) as work:
        copy = Path(work) / DATABASE
        with closing(sqlite3.connect(database)) as source, closing(sqlite3.connect(copy)) as destination:
            source.backup(destination)
            destination.execute("DELETE FROM sessions")  # Everybody signs in again after a restore.
            destination.commit()
        files = {DATABASE: copy} | {DOCUMENTS + path.name: path for path in sorted((database.parent / "documents").glob("*")) if path.is_file()}
        digests = {}
        with ZipFile(target, "x", ZIP_DEFLATED) as archive:
            for name, path in files.items():
                data = path.read_bytes()
                digests[name] = sha256(data).hexdigest()
                archive.writestr(name, data)
            archive.writestr("manifest.json", json.dumps({"schema": SCHEMA, "created": datetime.now().astimezone().isoformat(timespec="seconds"),
                                                          "sha256": digests, "rows": _counts(copy)}, indent=1))
    verify(target)
    return target


def _read(archive):
    manifest = json.loads(archive.read("manifest.json"))
    if manifest.get("schema") != SCHEMA or DATABASE not in manifest["sha256"]:
        raise ValueError("Ce fichier n'est pas une sauvegarde de l'application.")
    expected = {"manifest.json", *manifest["sha256"]}
    # Only plain names, so that nothing can be written outside the chosen folder.
    if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected) or any(
            name != DATABASE and (not name.startswith(DOCUMENTS) or Path(name).name != name.removeprefix(DOCUMENTS)) for name in manifest["sha256"]):
        raise ValueError("Le contenu de la sauvegarde ne correspond pas à sa liste.")
    for name, digest in manifest["sha256"].items():
        data = archive.read(name)
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Fichier modifié dans la sauvegarde : {name}")
        yield name, data, manifest


def restore(source, folder):
    """Check a backup, then write it to a new folder. Return its rows by table and the state of the audit chain."""
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()):
        raise ValueError("Choisissez un dossier vide ou nouveau. Une restauration n'écrase jamais des données.")
    with ZipFile(source) as archive:
        files = list(_read(archive))
    for name, data, _ in files:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    rows = _counts(folder / DATABASE)
    if rows != files[0][2]["rows"]:
        raise ValueError("La base restaurée n'a pas le même nombre d'enregistrements.")
    audit = Store(folder / DATABASE).audit()
    if not audit["chain_intact"]:
        raise ValueError("Le journal d'audit restauré est rompu.")
    return {"database": str(folder / DATABASE), "documents": len(files) - 1, "rows": rows, "audit_chain_intact": True}


def verify(source):
    """A full trial: the backup is restored to a temporary folder, then removed."""
    with TemporaryDirectory() as folder:
        return restore(source, Path(folder) / "trial") | {"database": None}


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Save, check or restore the recorded data.")
    actions = parser.add_subparsers(dest="action", required=True)
    save = actions.add_parser("create")
    save.add_argument("--database", default=DEFAULT)
    save.add_argument("--folder", default=FOLDER)
    actions.add_parser("verify").add_argument("source")
    again = actions.add_parser("restore")
    again.add_argument("source")
    again.add_argument("folder")
    args = parser.parse_args()
    try:
        if args.action == "create":
            print("Sauvegarde vérifiée :", create(args.database, args.folder))
        else:
            print(json.dumps(verify(args.source) if args.action == "verify" else restore(args.source, args.folder), ensure_ascii=False, indent=1))
    except (BadZipFile, sqlite3.DatabaseError):
        sys.exit("Échec : ce fichier est abîmé ou n'est pas une sauvegarde. Rien n'a été remplacé.")
    except (ValueError, OSError, KeyError) as exc:
        sys.exit(f"Échec : {exc}")
