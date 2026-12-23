"""Backup of what people recorded: the database and the imported documents, in one checked ZIP file.

The database is copied with the SQLite backup function, so the application may keep running. A restore never overwrites: it writes
to a new folder, and the person then starts the application on it. The ZIP holds accounts and private documents: keep it private.
"""
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from src.store import DEFAULT, Store

SCHEMA = "maintenance-backup-v1"
DATABASE, DOCUMENTS = "maintenance.sqlite3", "documents/"
FOLDER = Path(__file__).resolve().parents[1] / "data/backups"


def _counts(path):
    with closing(sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)) as db:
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
