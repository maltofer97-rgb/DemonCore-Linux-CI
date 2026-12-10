"""Control-plane request admission. Never execute code from the control branch."""
import datetime as dt
import json
import pathlib
import re

TARGETS={"develop":"demoncore-development.yml","audit":"demoncore-dispatcher.yml","sentinel":"sentinel-protocol-smoke.yml"}
NONCE=re.compile(r"[0-9a-f]{32}")
SHA=re.compile(r"[0-9a-f]{40}")
DAILY_LIMIT=3
MAX_AGE=dt.timedelta(hours=1)
BRANCH="dispatcher-control"
SIGNAL=".github/workflows/demoncore-command-signal.yml"

def decode(raw):
    if len(raw)>1024: raise ValueError("Oversized request")
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d: raise ValueError("Duplicate field")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=unique)

def request(raw,now):
    d=decode(raw)
    if not isinstance(d,dict) or set(d)!={"version","id","kind","created_at"} or type(d["version"]) is not int or d["version"]!=1:
        raise ValueError("Invalid request schema")
    if not isinstance(d["id"],str) or not NONCE.fullmatch(d["id"]) or not isinstance(d["kind"],str) or d["kind"] not in TARGETS:
        raise ValueError("Unknown request")
    if not isinstance(d["created_at"],str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",d["created_at"]):
        raise ValueError("Invalid timestamp")
    created=dt.datetime.strptime(d["created_at"],"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    if not dt.timedelta(0)<=now-created<=MAX_AGE: raise ValueError("Expired or future request")
    return d

def validate_signal(run,repo,owner,workflow_id):
    if run.get("workflow_id")!=workflow_id or run.get("path")!=SIGNAL or run.get("head_branch")!=BRANCH or run.get("event")!="push" or run.get("run_attempt")!=1 or run.get("status")!="completed" or run.get("conclusion")!="success":
        raise ValueError("Untrusted signal")
    if any(run.get(k,{}).get("full_name")!=repo for k in ("repository","head_repository")):
        raise ValueError("Untrusted repository")
    if run.get("actor",{}).get("login")!=owner or run.get("triggering_actor",{}).get("login")!=owner:
        raise ValueError("Untrusted actor")
    if not SHA.fullmatch(run.get("head_sha","")): raise ValueError("Invalid signal revision")
    return run["head_sha"]

def reserve(state,d,now):
    p=state/"dispatcher/command-attempts";p.mkdir(parents=True,exist_ok=True)
    if not NONCE.fullmatch(d["id"]): raise ValueError("Invalid nonce")
    target=p/(d["id"]+".json")
    if target.exists(): return False
    day=now.date().isoformat()
    attempts=[json.loads(f.read_text()) for f in p.glob("*.json") if NONCE.fullmatch(f.stem)]
    if sum(a.get("day")==day for a in attempts)>=DAILY_LIMIT: return False
    with target.open("x") as f: json.dump({"id":d["id"],"kind":d["kind"],"day":day,"state":"consumed","signal_sha":d["signal_sha"],"created_at":d["created_at"]},f)
    return True

def claim(state,nonce,kind,run,now):
    if not NONCE.fullmatch(nonce) or kind not in TARGETS: raise ValueError("Invalid claim")
    p=state/"dispatcher/command-attempts"/(nonce+".json")
    if not p.is_file() or p.is_symlink(): raise ValueError("Unknown request")
    a=json.loads(p.read_text())
    if a.get("id")!=nonce or a.get("kind")!=kind or a.get("state")!="consumed" or a.get("day")!=now.date().isoformat():
        raise ValueError("Request unavailable or already claimed")
    request(json.dumps({"version":1,"id":nonce,"kind":kind,"created_at":a["created_at"]}),now)
    a.update(state="claimed",run=str(run))
    tmp=p.with_suffix(".tmp")
    with tmp.open("x") as f: json.dump(a,f)
    tmp.replace(p)

if __name__=="__main__":
    import os
    claim(pathlib.Path(os.environ["STATE_DIR"]),os.environ["REQUEST_ID"],os.environ["COMMAND_KIND"],os.environ["GITHUB_RUN_ID"],dt.datetime.now(dt.timezone.utc))
