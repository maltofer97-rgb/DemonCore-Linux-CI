# SPDX-License-Identifier: GPL-3.0-or-later
"""Narrow, opt-in candidate: reject absent xp rows before dereferencing.

Source: DemonCore 4cf91b4806e285ab14d3053de13282783addf01f, Formulas.h blob 7b32f375e241569b15c21f320296c6057b309130.
Donor reference: Chronicles commit 24d34bf93259968fb2343e2315210aab5f9e048f.
Both source Formulas.h headers specify GPL-2.0-or-later; root LICENSE GPLv3.
Preserves original copyright notices. Not automatically installed.
"""
import hashlib
import pathlib
import subprocess
import sys

REV = "4cf91b4806e285ab14d3053de13282783addf01f"
BLOB = "7b32f375e241569b15c21f320296c6057b309130"
PATH = pathlib.Path("src/server/game/Miscellaneous/Formulas.h")
ANCHOR = "            GtXpEntry const* xpMob = sXpGameTable.GetRow(mob_level);\n\n            if (mob_level >= pl_level)".encode()
REPLACEMENT = ANCHOR.replace(b"\n\n            if (mob_level", b"\n\n            if (xpPlayer == nullptr || xpMob == nullptr)\n                return 0;\n\n            if (mob_level")

def blob_sha(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def transform(raw):
    if raw.count(ANCHOR) != 1:
        raise ValueError("XP guard anchor missing, changed or repeated")
    return raw.replace(ANCHOR, REPLACEMENT, 1)

def apply(core):
    core = pathlib.Path(core).resolve(strict=True)
    revision = subprocess.check_output(["git", "-C", str(core), "rev-parse", "HEAD"], text=True).strip()
    if revision != REV:
        raise ValueError("Wrong pinned core revision")
    target = core / PATH
    if target.resolve(strict=True) != target or not target.is_file():
        raise ValueError("Unexpected path")
    raw = target.read_bytes()
    if blob_sha(raw) != BLOB:
        raise ValueError("Pinned Formulas.h differs; stop instead of overwriting")
    target.write_bytes(transform(raw))

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: chronicles_xp_guard.py <isolated pinned DemonCore checkout>")
    apply(sys.argv[1])
