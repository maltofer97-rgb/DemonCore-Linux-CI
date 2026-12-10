"""Verify the exact stopped-audit artifact without extracting or trusting free text."""
import hashlib
import io
import json
import re
import zipfile

BATCH=re.compile(r"[0-9a-f]{24}")
RUN=re.compile(r"[1-9][0-9]{0,19}")
SHA=re.compile(r"[0-9a-f]{64}")
ROLES={"Titan","Phantom","Atlas","Sentinel","Arcanist"}
REASONS={"TimeoutError","HTTPError","URLError","ValueError","RuntimeError","KeyError","JSONDecodeError","TimeoutExpired"}
CORE="4cf91b4806e285ab14d3053de13282783addf01f"
BOTS="ab4f4b182a27a2720d23e7ae89fae5ede53a9296"
MAX_ZIP=200000
MAX_MANIFEST=32000

def bounded_file(path):
    if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=MAX_MANIFEST:
        raise ValueError("Invalid retained state")
    return path.read_bytes()

def validate(summary):
    if not isinstance(summary,dict) or set(summary)!={"artifact_id","archive_sha256","manifest_sha256","batch","task","agent","stage","reason","complete","billing","retained_state_matches"}:
        raise ValueError("Invalid artifact summary")
    if not RUN.fullmatch(summary["artifact_id"]) or not SHA.fullmatch(summary["archive_sha256"]) or not SHA.fullmatch(summary["manifest_sha256"]) or not BATCH.fullmatch(summary["batch"]):
        raise ValueError("Invalid artifact identity")
    if not re.fullmatch(r"DC-D[0-9]{2}",summary["task"]) or summary["agent"] not in ROLES or summary["stage"] not in {"source","inference"} or summary["reason"] not in REASONS or summary["complete"] is not False or summary["billing"]!="unknown" or summary["retained_state_matches"] is not True:
        raise ValueError("Invalid stopped outcome")
    return summary

def verify(state,run,sha,metadata,download,repository_id):
    if not RUN.fullmatch(run) or not re.fullmatch(r"[0-9a-f]{40}",sha):raise ValueError("Invalid run")
    matches=[a for a in metadata if a.get("name")=="demoncore-audit-reports"]
    if len(matches)!=1:raise ValueError("Missing or duplicate artifact")
    a=matches[0]; ident=str(a["id"]); link=a["workflow_run"]
    if not RUN.fullmatch(ident) or a.get("expired") is not False or type(a.get("size_in_bytes")) is not int or not 0<a["size_in_bytes"]<=MAX_ZIP or str(link.get("id"))!=run or link.get("head_sha")!=sha or link.get("head_branch")!="main" or type(repository_id) is not int or repository_id<=0 or link.get("repository_id")!=repository_id or link.get("head_repository_id")!=repository_id:
        raise ValueError("Artifact provenance mismatch")
    digest=a.get("digest","")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}",digest):raise ValueError("Missing archive digest")
    raw=download(ident)
    if not isinstance(raw,bytes) or len(raw)!=a["size_in_bytes"] or hashlib.sha256(raw).hexdigest()!=digest[7:]:raise ValueError("Archive digest mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=z.infolist()
        if len(entries)!=1 or entries[0].filename!="manifest.json" or not 0<entries[0].file_size<=MAX_MANIFEST or entries[0].flag_bits&1:
            raise ValueError("Unexpected ZIP members")
        manifest=z.read(entries[0])
    m=json.loads(manifest)
    if set(m)!={"batch","core","bots","results","complete"} or not BATCH.fullmatch(m["batch"]) or m["core"]!=CORE or m["bots"]!=BOTS or m["complete"] is not False or not isinstance(m["results"],list) or len(m["results"])!=1:
        raise ValueError("Invalid stopped manifest")
    batch=m["batch"];row=m["results"][0]
    if set(row)!={"id","agent","status","stage","reason"} or row["status"]!="stopped":raise ValueError("Unexpected outcome")
    reservation=json.loads(bounded_file(state/"dispatcher/audit-attempts"/(batch+".json")))
    if reservation["batch"]!=batch or str(reservation["run"])!=run or reservation["task"]["id"]!=row["id"] or reservation["task"]["agent"]!=row["agent"]:
        raise ValueError("Reservation mismatch")
    stored=state/"dispatcher/results"/batch/"manifest.json"
    if bounded_file(stored)!=manifest:raise ValueError("Stored manifest mismatch")
    return validate({"artifact_id":ident,"archive_sha256":digest[7:],"manifest_sha256":hashlib.sha256(manifest).hexdigest(),
                     "batch":batch,"task":row["id"],"agent":row["agent"],"stage":row["stage"],"reason":row["reason"],
                     "complete":False,"billing":"unknown","retained_state_matches":True})
