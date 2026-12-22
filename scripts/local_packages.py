"""Check, export or restore the Git-ignored model packages.

    python -m scripts.local_packages inventory [--output docs/progress/artifact_inventory.json]
    python -m scripts.local_packages export C:/transfer/maintenance-lab-packages.zip
    python -m scripts.local_packages check C:/transfer/maintenance-lab-packages.zip
    python -m scripts.local_packages restore C:/transfer/maintenance-lab-packages.zip

Export runs on the computer that trained the models. The ZIP holds private packages: send it
through a trusted private channel, never through Git or a public link. Check reads the transfer and
installs nothing. On Windows, scripts/restore_models.ps1 does the whole sequence.
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from src import artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("inventory").add_argument("--output", type=Path)
    for name in ("export", "check", "restore"):
        commands.add_parser(name).add_argument("path", type=Path)
    args = parser.parse_args()
    if args.command == "inventory":
        rows = artifacts.inventory()
        for row in rows:
            print(f"{row['status']:19} {row['kind']:18} {row['name']:26} {row['detail']}")
        if args.output:
            args.output.write_text(json.dumps({
                "schema": "artifact-inventory-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "command": "python -m scripts.local_packages inventory", "artifacts": rows}, indent=1, ensure_ascii=False) + "\n",
                encoding="utf-8", newline="\n")
        return
    try:
        result = artifacts.export(args.path) if args.command == "export" else artifacts.restore(args.path, install=args.command == "restore")
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f"Stopped, no existing package was replaced: {exc}") from None
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
