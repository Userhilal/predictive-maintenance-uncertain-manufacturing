"""Inventory, export and restore the local packages named by the model registry.

Nothing here trains, repairs or replaces a model. A package is restored only when every file
matches the SHA-256 recorded in the committed registry, and an existing folder is never overwritten.
"""
import json
import shutil
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from src import registry
from src.rag.ingest import sha256_file

ROOT = registry.ROOT
# The file whose SHA-256 the registry pins. It names every other file of its package.
HEADS = {"scania_survival": "survival_report.json"}
H1 = "data/external/ai4i_h1_dashboard"
H1_INTEGRITY_SHA256 = "994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585"
VISION_RUN = "data/processed/vision/20261215T173847Z"
SCANIA_S5 = "data/processed/scania_s5_v1/20261215T163803566426Z/package_20261215T164710756804Z"
SOURCES = {
    "AI4I 2020": ("data/raw/ai4i2020.csv", "dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e"),
    "Kaggle pictures": ("data/raw/industrial_fault_images.zip", "d30ffdcdcda1258ac95d89dd90539fe7ffd7b398e693ada652b4f63c073c9b28"),
    "SCANIA training readouts": ("data/raw/scania/train_operational_readouts.csv", "e01cb0bd87dfab4c9dbad215d51d81282fc0d413be96d6f819ea872fb7a3c715"),
    "SCANIA training repairs": ("data/raw/scania/train_tte.csv", "d8c2379ed7c95a575dd869730b2b3b96d660317f49e57de300518ff3b08d53a5"),
}
PROTECTED = ("data/raw/scania/test_labels.csv", "data/raw/scania/test_operational_readouts.csv",
             "data/raw/scania/test_specifications.csv", "data/processed/stage6_ai4i_features/ai4i_test_features.csv")


def head(name):
    return HEADS.get(name, "package.json")


def members(name, folder):
    """Every file the authenticated head file vouches for, with its SHA-256."""
    package = json.loads((Path(folder) / head(name)).read_text(encoding="utf-8"))
    if name == "ai4i_modes":
        return {"models.joblib": package["models_sha256"]}
    if name == "scania_survival":
        return {"survival_parameters.npz": package["artifacts"]["survival_parameters.npz"]}
    return dict(package["files"])


def verify(name, folder, digest):
    """Return the checked file names, or raise on the first difference."""
    folder = Path(folder)
    if sha256_file(folder / head(name)) != digest:
        raise ValueError(f"{name}: {head(name)} differs from the registry.")
    files = members(name, folder)
    for file, expected in files.items():
        if PurePosixPath(file).is_absolute() or ".." in PurePosixPath(file).parts:
            raise ValueError(f"{name}: unsafe file name.")
        if not (folder / file).is_file():
            raise ValueError(f"{name}: {file} is missing.")
        if sha256_file(folder / file) != expected:
            raise ValueError(f"{name}: {file} differs from its package.")
    return [head(name), *files]


def _state(check):
    try:
        return {"status": "VERIFIED", "detail": check()}
    except FileNotFoundError as exc:
        return {"status": "MISSING", "detail": f"Missing: {Path(exc.filename).name if exc.filename else exc}"}
    except (ValueError, KeyError, OSError) as exc:
        return {"status": "MISMATCH", "detail": str(exc)}


def _listed(folder, manifest, digest=None):
    """Check a historical package against its own integrity file."""
    path = ROOT / folder / manifest
    if digest and sha256_file(path) != digest:
        raise ValueError(f"{manifest} differs from the documented SHA-256.")
    data = json.loads(path.read_text(encoding="utf-8"))
    files = data.get("sha256") if isinstance(data.get("sha256"), dict) else data["files"]
    base = ROOT / folder / ("scania_internal" if folder == SCANIA_S5 else "")
    for name, expected in files.items():
        if sha256_file(base / name) != expected:
            raise ValueError(f"{name} differs from {manifest}.")
    return f"{len(files)} files match {manifest}"


def inventory(*, vision_archive=None, scania_train_dir=None):
    """Every artifact the project knows, checked on this computer. Protected Test files are never opened."""
    from src.prediction.vision.numpy_clip import DEFAULT_WEIGHTS, WEIGHTS_SHA256
    from src.rag.manufacturing import DEFAULT_INDEX as MANUALS, ManufacturingDocuments
    from src.rag.scania import DEFAULT_INDEX as PAPERS, ScaniaDocuments

    def pinned(path, digest):
        if sha256_file(path) != digest:
            raise ValueError(f"{Path(path).name} differs from the pinned SHA-256.")
        return "SHA-256 matches"

    def index(folder, service):
        if not folder.exists():
            raise FileNotFoundError(f"{folder.parent.name}/{folder.name}")
        status = service().status()
        return f"{status['document_count']} documents, {status['page_count']} pages"

    rows = []
    for name, row in registry.models().items():
        folder = ROOT / row["path"]
        rows.append({"name": name, "kind": "registered model", "path": row["path"], "expected_sha256": row["sha256"],
                     "expected_file": head(name), "restore": row["train"],
                     **_state(lambda n=name, f=folder, d=row["sha256"]: f"{len(verify(n, f, d))} files match")})
    rows += [
        {"name": "ai4i_h1", "kind": "historical model", "path": H1, "expected_sha256": H1_INTEGRITY_SHA256,
         "expected_file": "integrity.json", **_state(lambda: _listed(H1, "integrity.json", H1_INTEGRITY_SHA256))},
        {"name": "scania_s5_hgb", "kind": "historical model", "path": SCANIA_S5, "expected_sha256": None,
         "expected_file": "package.json", **_state(lambda: _listed(SCANIA_S5, "package.json"))},
        {"name": "openclip_v0", "kind": "historical model", "path": VISION_RUN, "expected_sha256": None,
         "expected_file": "provenance.json", **_state(lambda: _listed(VISION_RUN, "provenance.json"))},
        {"name": "clip_vit_b32", "kind": "pretrained weights", "path": "Hugging Face cache", "expected_sha256": WEIGHTS_SHA256,
         "expected_file": DEFAULT_WEIGHTS.name, **_state(lambda: pinned(DEFAULT_WEIGHTS, WEIGHTS_SHA256))},
        {"name": "scania_documents", "kind": "document index", "path": PAPERS.relative_to(ROOT).as_posix(), "expected_sha256": None,
         "expected_file": "index_manifest.json", "restore": "python -m scripts.build_scania_rag",
         **_state(lambda: index(PAPERS, ScaniaDocuments))},
        {"name": "manufacturing_documents", "kind": "document index", "path": MANUALS.relative_to(ROOT).as_posix(),
         "expected_sha256": None, "expected_file": "index_manifest.json",
         "restore": "python -m scripts.build_manufacturing_rag --download", **_state(lambda: index(MANUALS, ManufacturingDocuments))},
    ]
    for name, (path, digest) in SOURCES.items():
        source = ROOT / path
        location = path
        if name == "Kaggle pictures" and vision_archive is not None:
            source, location = Path(vision_archive), "--vision-archive"
        elif name.startswith("SCANIA training") and scania_train_dir is not None:
            source = Path(scania_train_dir) / source.name
            location = f"--scania-train-dir/{source.name}"
        rows.append({"name": name, "kind": "source data", "path": location, "expected_sha256": digest,
                     "expected_file": Path(path).name, **_state(lambda: pinned(source, digest))})
    rows += [{"name": Path(path).name, "kind": "protected Test", "path": path, "expected_sha256": None, "expected_file": None,
              "status": "PRESENT_NOT_OPENED" if (ROOT / path).exists() else "ABSENT", "detail": "Never opened by this command"}
             for path in PROTECTED]
    return rows


def export(archive):
    """Write every registered package that is present and authentic to one ZIP, for a private transfer."""
    written = []
    with ZipFile(archive, "x", ZIP_DEFLATED) as output:
        for name, row in registry.models().items():
            folder = ROOT / row["path"]
            if folder.exists():
                for file in verify(name, folder, row["sha256"]):
                    output.write(folder / file, f"{name}/{file}")
                written.append(name)
    return written


def restore(source, root=ROOT, *, install=True):
    """Install packages from a transfer ZIP or folder. Return what happened to each registered model.

    Every package is checked before the first one is installed. With install=False, nothing is written.
    """
    source, root, result, ready = Path(source), Path(root), {}, {}
    if not source.exists():
        raise ValueError(f"{source} does not exist.")
    with TemporaryDirectory() as folder:
        if source.is_file():
            with ZipFile(source) as archive:
                # Either layout: <model name>/ from `export`, or the original data/processed folders.
                known = tuple(f"{prefix}/" for name, row in registry.models().items() for prefix in (name, row["path"]))
                for info in archive.infolist():
                    parts = PurePosixPath(info.filename).parts
                    if info.is_dir() or not info.filename.startswith(known):
                        continue
                    if ".." in parts or PurePosixPath(info.filename).is_absolute() or ":" in info.filename or "\\" in info.filename:
                        raise ValueError("Unsafe path in the transfer archive.")
                    target = Path(folder, *parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(info) as stream, target.open("wb") as output:
                        shutil.copyfileobj(stream, output)
            source = Path(folder)
        for name, row in registry.models().items():
            target = root / row["path"]
            found = next((path for path in (source / name, source / row["path"]) if (path / head(name)).is_file()), None)
            if target.exists():
                result[name] = "ALREADY_PRESENT"
            elif found is None:
                result[name] = "NOT_IN_TRANSFER"
            else:
                ready[name] = found, target, verify(name, found, row["sha256"]), row["sha256"]
                result[name] = "AUTHENTIC"
        for name, (found, target, files, digest) in (ready.items() if install else ()):
            target.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=target.parent, prefix=".partial-") as partial:
                staging = Path(partial) / "package"
                for file in files:
                    (staging / file).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(found / file, staging / file)
                verify(name, staging, digest)
                staging.rename(target)
            result[name] = "RESTORED"
    return result
