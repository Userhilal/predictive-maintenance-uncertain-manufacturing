"""Save, check or restore the recorded data (accounts, analyses, decisions, documents).

    python -m scripts.backup create [--database FILE] [--folder FOLDER]
    python -m scripts.backup verify BACKUP.zip
    python -m scripts.backup restore BACKUP.zip NEW_FOLDER

Then start the application on the restored copy with --database NEW_FOLDER/maintenance.sqlite3.
"""
import argparse
import json
import sys

from src import backup

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action", required=True)
    create = actions.add_parser("create")
    create.add_argument("--database", default=backup.DEFAULT)
    create.add_argument("--folder", default=backup.FOLDER)
    actions.add_parser("verify").add_argument("source")
    restore = actions.add_parser("restore")
    restore.add_argument("source")
    restore.add_argument("folder")
    args = parser.parse_args()
    try:
        if args.action == "create":
            print("Sauvegarde vérifiée :", backup.create(args.database, args.folder))
        else:
            print(json.dumps(backup.verify(args.source) if args.action == "verify" else backup.restore(args.source, args.folder), ensure_ascii=False, indent=1))
    except (ValueError, OSError, KeyError) as exc:
        sys.exit(f"Échec : {exc}")
