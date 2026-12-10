"""Secretless CI only: read exact PR objects, materialize bounded files, fixed tests."""
import json
import pathlib
import re
import subprocess
import sys
from planner import catalog
from develop import validate

ROOT=pathlib.Path(__file__).resolve().parent.parent
LIVING=("ASYNC-STAGE-REVIEW.md","AsyncEventStore.h","DONOR-LICENSE-REVIEW.md","DURABLE-EVENTS.md","EventScheduler.h","EventStatements.h","LICENSE.LivingWorld","LivingWorldLifecycle.h","RuntimeSignals.h","emit_event_statements.cpp","install_overlay.py","living_world.conf.dist","mod_living_world.cpp","sql/001_schedule_outbox.sql","test_event_scheduler.cpp","test_lifecycle.cpp","test_runtime_signals.cpp","test_sql.py")

def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT,timeout=90)

def prepare(dest):
    if dest.exists(): raise ValueError("Refuse existing integration tree")
    dest.mkdir()
    locks=json.loads((ROOT/"dispatcher/integration-lock.json").read_text())
    if [x["pr"] for x in locks]!=list(range(1,8)): raise ValueError("Incomplete PR lock")
    cat=catalog(); headers=[]
    for row in locks:
        n,sha=row["pr"],row["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}",sha): raise ValueError("Invalid pinned SHA")
        git("fetch","--no-tags","--depth=1","origin",f"refs/pull/{n}/head")
        if git("rev-parse","FETCH_HEAD").decode().strip()!=sha: raise ValueError("PR head changed; refresh lock after review")
        if n==1:
            if row.get("tree")!="ports/living-world": raise ValueError("Invalid tree")
            paths=["ports/living-world/"+p for p in LIVING]
        else:
            tid=row["task"]
            if tid!=f"A{n-1:03d}": raise ValueError("Invalid task mapping")
            task=cat[tid];paths=[task["file"]];headers+=paths
        for path in paths:
            listing=git("ls-tree",sha,"--",path).decode().strip()
            if not re.fullmatch(r"100644 blob [0-9a-f]{40}\t"+re.escape(path),listing): raise ValueError("Invalid blob mode")
            data=git("show",sha+":"+path)
            if not 0<len(data)<=250000: raise ValueError("Invalid source size")
            if n!=1: validate(data.decode())
            p=dest/path;p.parent.mkdir(parents=True,exist_ok=True)
            with p.open("xb") as f:f.write(data)
        if n!=1:
            p=dest/"contract-tests"/(tid+".cpp");p.parent.mkdir(exist_ok=True)
            p.write_text(task["test"])
        print("Pinned PR",n,sha,flush=True)
    # One translation unit includes every standalone candidate to catch conflicts.
    (dest/"contract-tests/all.cpp").write_text("".join('#include "'+p+'"\n' for p in headers)+"int main(){return 0;}\n")

if __name__=="__main__": prepare(pathlib.Path(sys.argv[1]))
