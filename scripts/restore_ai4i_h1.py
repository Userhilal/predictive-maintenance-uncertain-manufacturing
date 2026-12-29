"""Authenticate the original H1 ZIP and extract its pinned files without deserializing."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SIZE = 1_105_426
ARCHIVE = "80538907dc02fdfd0d4d4c32947ccff12f09b74ce8a3355a656fc1f1b4a31e8e"
INTEGRITY = "994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585"
MODEL = "d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified_files(archive):
    with archive.open("rb") as stream:
        data = stream.read(SIZE + 1)
    if len(data) != SIZE or digest(data) != ARCHIVE:
        raise ValueError("The ZIP does not match the exact original H1 archive.")
    with ZipFile(io.BytesIO(data)) as package:
        original_manifest = package.read("integrity.json")
        if digest(original_manifest) != INTEGRITY:
            raise ValueError("H1 integrity fingerprint mismatch.")
        files = json.loads(original_manifest)["files"]
        names = package.namelist()
        if len(names) != len(set(names)) or set(names) != {"integrity.json", *files} or files.get("candidate.joblib") != MODEL:
            raise ValueError("Unexpected original H1 archive members.")
        decoded = {"integrity.json": original_manifest}
        for name, expected in files.items():
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or ":" in name or "\\" in name:
                raise ValueError("Unsafe H1 member path.")
            member = package.read(name)
            if digest(member) != expected:
                raise ValueError("H1 file fingerprint mismatch.")
            decoded[name] = member
    return decoded


def restore(archive, output):
    decoded = verified_files(archive)
    if output.exists():
        raise FileExistsError("Choose a new H1 extraction directory.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        staged = Path(temporary) / "verified-h1"
        staged.mkdir()
        for name, data in decoded.items():
            destination = staged / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        staged.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--check", action="store_true", help="verify the archive without extracting any file")
    args = parser.parse_args()
    if args.check == (args.output is not None):
        parser.error("specify either --check or an output directory")
    try:
        if args.check:
            verified_files(args.archive)
        else:
            restore(args.archive, args.output)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print("Verified original H1 archive and files. Integrity SHA-256:", INTEGRITY)
