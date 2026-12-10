"""Recover missing research records from retained Actions artifacts, never rerun a model."""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import tempfile
import audit
import triage

WORKFLOWS={"audit":(447409641,"audit","demoncore-audit-reports"),
           "triage":(447462707,"triage_review","triage-report")}

def read_file(p,limit=100000):
    if not p.is_file() or p.is_symlink() or not 0<p.stat().st_size<=limit:
        raise ValueError("Invalid artifact file")
    return p.read_bytes()

def immutable(dest,raw):
    if dest.exists():
        if read_file(dest)!=raw: raise ValueError("Immutable artifact conflict")
    else:
        with dest.open("xb") as f: f.write(raw)

def record_audit(state,batch,run,out):
    if not re.fullmatch(r"[0-9a-f]{24}",batch): raise ValueError("Invalid batch")
    a=json.loads(read_file(state/"dispatcher/audit-attempts"/(batch+".json")))
    if a["batch"]!=batch or a["run"]!=str(run): raise ValueError("Reservation mismatch")
    raw=read_file(out/"manifest.json")
    m=json.loads(raw)
    if m["batch"]!=batch or m["core"]!=audit.CORE or m["bots"]!=audit.BOTS or len(m["results"])!=1:
        raise ValueError("Manifest mismatch")
    row=m["results"][0];rid=row["id"]
    if rid!=a["task"]["id"] or not re.fullmatch(r"DC-D[0-9]{2}",rid):
        raise ValueError("Report mismatch")
    files={"manifest.json":raw}
    if m["complete"] is True:
        report=read_file(out/(rid+".md"))
        if row["status"]!="review_required" or row["sources"]!=a["entries"] or hashlib.sha256(report).hexdigest()!=row["report_sha256"]:
            raise ValueError("Research digest mismatch")
        if not re.fullmatch(r"[0-9a-f]{64}",row["source_context_sha256"]): raise ValueError("Context digest missing")
        files[rid+".md"]=report
    elif m["complete"] is not False or row["status"]!="stopped":
        raise ValueError("Invalid outcome")
    if {p.name for p in out.iterdir()}!=set(files): raise ValueError("Unexpected artifact files")
    dest=state/"dispatcher/results"/batch
    if dest.is_symlink(): raise ValueError("Invalid destination")
    dest.mkdir(parents=True,exist_ok=True)
    if set(p.name for p in dest.iterdir())-set(files): raise ValueError("Unexpected stored files")
    # Verify all existing bytes before writing. Manifest is the final commit marker.
    for name,content in files.items():
        p=dest/name
        if p.exists() and read_file(p)!=content: raise ValueError("Immutable artifact conflict")
    for name in sorted(files,key=lambda n:n=="manifest.json"):
        immutable(dest/name,files[name])
    return m["complete"]

def trusted_run(meta,jobs,artifacts,repo,run,kind):
    wid,job,artifact=WORKFLOWS[kind]
    if str(meta.get("id"))!=str(run) or meta.get("workflow_id")!=wid or meta.get("head_branch")!="main" or meta.get("run_attempt")!=1 or meta.get("status")!="completed":
        return False
    if any(meta.get(k,{}).get("full_name")!=repo for k in ("repository","head_repository")): return False
    if not re.fullmatch(r"[0-9a-f]{40}",meta.get("head_sha","")): return False
    if len([j for j in jobs if j.get("name")==job and j.get("conclusion")=="success"])!=1: return False
    if len([j for j in jobs if j.get("name")=="reserve" and j.get("conclusion")=="success"])!=1: return False
    return len([a for a in artifacts if a.get("name")==artifact and a.get("expired") is False and 0<a.get("size_in_bytes",0)<=200000])==1

def pending(state):
    for kind,folder,pattern in (("audit","audit-attempts",r"[0-9a-f]{24}"),("triage","triage-attempts",r"T[0-9a-f]{24}")):
        for p in sorted((state/"dispatcher"/folder).glob("*.json")):
            if not re.fullmatch(pattern,p.stem): continue
            a=json.loads(read_file(p))
            if kind=="audit" and (state/"dispatcher/results"/p.stem/"manifest.json").exists(): continue
            if kind=="triage" and a.get("state")!="reserved": continue
            run=str(a["run"])
            if not re.fullmatch(r"[1-9][0-9]{0,19}",run): raise ValueError("Invalid run")
            yield kind,p.stem,run

def recover(state,repo,api,download):
    # At most one successful recovery per run. Expired artifacts remain reserved.
    for kind,ident,run in pending(state):
        meta=api("actions/runs/"+run)
        if meta.get("status")!="completed": continue
        jobs=api("actions/runs/"+run+"/jobs?per_page=100")["jobs"]
        artifacts=api("actions/runs/"+run+"/artifacts")["artifacts"]
        if not trusted_run(meta,jobs,artifacts,repo,run,kind):
            print("Recovery unavailable:",kind,ident,flush=True)
            continue
        with tempfile.TemporaryDirectory() as d:
            out=pathlib.Path(d)
            download(run,WORKFLOWS[kind][2],out)
            if kind=="audit": record_audit(state,ident,run,out)
            else: triage.record(state,ident,run,out,True)
        print("Recovered retained artifact:",kind,ident,flush=True)
        return True
    return False

if __name__=="__main__":
    repo=os.environ["GITHUB_REPOSITORY"]
    def api(path):
        return json.loads(subprocess.check_output(["gh","api","repos/"+repo+"/"+path],text=True,timeout=30))
    def download(run,name,out):
        subprocess.run(["gh","run","download",run,"--repo",repo,"--name",name,"--dir",str(out)],check=True,timeout=60)
    recover(pathlib.Path(os.environ["STATE_DIR"]),repo,api,download)
