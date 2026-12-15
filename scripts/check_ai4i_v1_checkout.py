"""Verify actual Git and worktree bytes for AI4I v1 without private resources."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OFFICIAL = "freezes/ai4i/ai4i-rf-sigmoid-v1.0.0.json"
FREEZE = "8bc4976f4a7daf32de30c560304e3d79571dd2982dc04d2de2ae831026b3dd46"
INVENTORY = "docs/modeling/ai4i_v1_checkout.json"
INDEX_SHA = "5aa7b3540834798a1f8347ad40667dd97c2a800e744419bcdaf49362881fb5b6"


def require(condition, label):
    if not condition:
        raise ValueError(f"AI4I v1 integrity mismatch: {label}")


def authenticated(path, digest):
    require(not path.is_symlink(), path)
    payload = path.read_bytes()
    require(sha256(payload).hexdigest() == digest, path)
    return payload


def inventory(root=ROOT):
    manifest = json.loads(authenticated(root / OFFICIAL, FREEZE))
    rows = json.loads(authenticated(root / INVENTORY, INDEX_SHA))["files"]
    frozen = dict(manifest["file_sha256"], **{"uv.lock": manifest["environment"]["lock_sha256"]})
    require({k: v["expected_sha256"] for k, v in rows.items() if v["scope"] == "F"} == frozen,
            "frozen inventory")
    for key, digest in manifest["sources"]["configs"].items():
        require(rows["configs/"+key]["expected_sha256"] == digest, key)
    for key, row in rows.items():
        require(row["expected_sha256"] == row["local_sha256"], key)
        authenticated(root / key, row["expected_sha256"])
    return rows


def check(root=ROOT):
    rows = inventory(root)

    def git(*args, data=None):
        return subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data,
                              stdout=subprocess.PIPE, check=True).stdout

    attrs = git("check-attr", "-z", "text", "eol", "--", *rows).decode().split("\0")
    raw = BytesIO(git("cat-file", "--batch", data="".join(f"HEAD:{k}\n" for k in rows).encode()))
    for i, (key, row) in enumerate(rows.items()):
        require(attrs[6*i:6*i+6] == [key, "text", "set", key, "eol", row["checkout_eol"]],
                "Git attributes "+key)
        oid, kind, size = raw.readline().split()
        blob = raw.read(int(size))
        require(raw.read(1) == b"\n" and kind == b"blob" and oid.decode() == row["git_blob_oid"]
                and sha256(blob).hexdigest() == row["blob_sha256"], "Git blob "+key)
    return len(rows)


if __name__ == "__main__":
    print(f"Verified {check()} files (SHA-256, Git blobs and effective checkout attributes)")
