"""Trusted main-side router. Request data never becomes code or a command line."""
import base64
import datetime as dt
import json
import os
import pathlib
import subprocess
from command_gate import TARGETS, SIGNAL, validate_signal, request, reserve

def api(repo,path):
    return json.loads(subprocess.check_output(["gh","api","repos/"+repo+"/"+path],text=True,timeout=30))

def route(event,repo,owner,state,now,fetch,save,dispatch):
    run=event["workflow_run"]
    workflow=fetch("actions/workflows/demoncore-command-signal.yml")
    sha=validate_signal(run,repo,owner,workflow["id"])
    # Inspect the single changed request file and reject mixed commits.
    commit=fetch("commits/"+sha)
    if commit["sha"]!=sha or len(commit["parents"])!=1 or [f["filename"] for f in commit["files"]]!=["dispatcher-command.json"]:
        raise ValueError("Signal commit must only change the request")
    info=fetch("contents/dispatcher-command.json?ref="+sha)
    if info["type"]!="file" or info["size"]>1024 or info["encoding"]!="base64":
        raise ValueError("Invalid request file")
    d=request(base64.b64decode(info["content"],validate=False),now)
    d["signal_sha"]=sha
    if not reserve(state,d,now):
        print("Command already consumed or daily cap reached")
        return False
    # Persist before dispatch; ambiguous API outcomes never get retried.
    save()
    dispatch(TARGETS[d["kind"]],d["id"])
    print("Dispatched bounded command",d["kind"],d["id"])
    return True

if __name__=="__main__":
    repo=os.environ["GITHUB_REPOSITORY"];owner=repo.split("/")[0]
    state=pathlib.Path(os.environ["STATE_DIR"])
    event=json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    def git(*args):
        subprocess.run(["git","-C",str(state),*args],check=True,timeout=45)
    def save():
        git("config","user.name","DemonCore dispatcher")
        git("config","user.email","41898282+github-actions[bot]@users.noreply.github.com")
        git("add","--","dispatcher/command-attempts")
        git("commit","-m","Consume bounded dispatcher request")
        git("push","origin","HEAD:dispatcher-state")
    def dispatch(workflow,nonce):
        subprocess.run(["gh","workflow","run",workflow,"--repo",repo,"--ref","main","-f","request_id="+nonce],check=True,timeout=30)
    route(event,repo,owner,state,dt.datetime.now(dt.timezone.utc),lambda p:api(repo,p),save,dispatch)
