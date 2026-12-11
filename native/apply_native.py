"""Apply reviewed, exact-anchor changes to disposable native checkouts. No model or credentials."""
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def transform(raw, row):
    if blob(raw) != row["blob"]:
        raise ValueError("Original native blob mismatch: " + row["id"])
    for edit in row["edits"]:
        old, new = edit["old"].encode(), edit["new"].encode()
        if not old or old == new or raw.count(old) != 1:
            raise ValueError("Native anchor mismatch: " + row["id"])
        raw = raw.replace(old, new, 1)
    if "after_blob" in row or "after_sha256" in row:
        if blob(raw) != row.get("after_blob") or hashlib.sha256(raw).hexdigest() != row.get("after_sha256"):
            raise ValueError("Resulting native identity mismatch: " + row["id"])
    return raw

def apply(core):
    core = pathlib.Path(core).resolve(strict=True)
    roots = {"core": core, "bots": core / "modules/mod-playerbots"}
    m = json.loads((ROOT / "native/patches.json").read_text())
    for name, root in roots.items():
        if root.resolve(strict=True) != root:
            raise ValueError("Unexpected repository path")
        rev = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        if rev != m[name]:
            raise ValueError("Wrong pinned revision: " + name)
    changes = {}
    for row in m["patches"]:
        root = roots[row["repo"]]
        path = root / row["path"]
        if path.resolve(strict=True) != path or not path.is_file() or path in changes:
            raise ValueError("Unexpected native path")
        changes[path] = transform(path.read_bytes(), row)
    header = (ROOT / "ports/classes/EffectIndexFence.h").read_bytes()
    if blob(header) != m["header_blob"]:
        raise ValueError("A201 header changed")
    target = core / "src/server/game/Spells/DemonCoreEffectIndexFence.h"
    if target.exists() or target.is_symlink() or target.parent.resolve() != target.parent:
        raise ValueError("Refuse to replace native header")
    # All source revisions, blobs and anchors validated before any mutation.
    for path, data in changes.items():
        path.write_bytes(data)
        print("Patched native file:", path.relative_to(core))
    with target.open("xb") as f:
        f.write(header)
    print("Installed reviewed A201 at its native call site")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: apply_native.py <disposable pinned core checkout>")
    apply(sys.argv[1])
