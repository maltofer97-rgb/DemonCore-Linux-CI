"""Publish reviewed candidate data only; recover interrupted publication without inference."""
import json, os, pathlib, re, subprocess, tempfile
from planner import catalog
from develop import validate
import contract_factory as factory
import triage
ROOT=pathlib.Path(__file__).resolve().parent.parent
REPO=os.environ["GITHUB_REPOSITORY"]
def run(*args,check=True):
    return subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=90,check=check)
def api(path):
    return json.loads(run("gh","api",f"repos/{REPO}/{path}").stdout)
def git(*args):return run("git",*args).stdout.strip()
def contract(t):
    return {k:t.get(k) for k in ("agent","model","file","spec","test","admission","reports","depends")}
def load_historical(sha,tid):
    for p in ("dispatcher/dev-tasks.json","dispatcher/dev-recipes.json"):
        result=run("git","show",sha+":"+p,check=False)
        if result.returncode==0:
            for t in json.loads(result.stdout):
                if t["id"]==tid.removesuffix("R1"):return t
    raise RuntimeError("Historical task not found")
POLICY_FILES=("dispatcher/public_leads.py","dispatcher/adaptive_discovery.py","dispatcher/adaptive_budget.py","dispatcher/contract_factory.py","dispatcher/spec_review.py","dispatcher/evidence.json","dispatcher/discovery.py","dispatcher/audit.py","dispatcher/triage.py","dispatcher/planner.py","dispatcher/develop.py","dispatcher/publish_candidate.py","dispatcher/sentinel_protocol.py","dispatcher/sentinel_go.py",".github/workflows/demoncore-development.yml")

def check_contract(sha,tid,t,origin=None):
    if t.get("generated"):
        if not origin or not re.fullmatch(r"[0-9a-f]{40}",origin):raise ValueError("Missing origin policy")
        for p in POLICY_FILES:
            if git("rev-parse",sha+":"+p)!=git("rev-parse",origin+":"+p):raise ValueError("Generated policy changed; quarantine candidate")
    elif contract(load_historical(sha,tid))!=contract(t):raise ValueError("Historical contract changed")

def gated_merge(pr_url, head, base, origin):
    """Only a fresh publication from the trusted successful test/review job chain.
    Recovery, manual invocations, changed bases and uncertain results remain draft.
    No extra inference and no execution of candidate code in this privileged job.
    """
    try:
        policy=json.loads((ROOT/"dispatcher/policy.json").read_text())
    except (OSError,ValueError):
        return False
    if not (policy.get("auto_merge_fresh_reviewed_headers") is True
            and os.environ.get("GITHUB_ACTIONS")=="true"
            and os.environ.get("GITHUB_REF")=="refs/heads/main"
            and os.environ.get("GITHUB_RUN_ATTEMPT")=="1"
            and os.environ.get("GITHUB_WORKFLOW_REF")==REPO+"/.github/workflows/demoncore-development.yml@refs/heads/main"
            and origin==base==os.environ.get("GITHUB_SHA")
            and re.fullmatch(r"[0-9a-f]{40}",head)
            and re.fullmatch(r"[0-9a-f]{40}",base)):
        return False
    m=re.fullmatch(r"https://github\.com/"+re.escape(REPO)+r"/pull/([1-9][0-9]*)",pr_url)
    if not m:return False
    n=m.group(1)
    def matches(p, draft):
        return (p.get("state")=="open" and p.get("draft") is draft
                and p.get("user",{}).get("id")==41898282
                and p.get("head",{}).get("sha")==head
                and p.get("head",{}).get("repo",{}).get("full_name")==REPO
                and p.get("base",{}).get("sha")==base
                and p.get("base",{}).get("ref")=="main"
                and p.get("commits")==1 and p.get("changed_files")==1)
    def inspect():
        p=api("pulls/"+n)
        for _ in range(3):
            if p.get("mergeable") is not None:break
            import time
            time.sleep(2)
            p=api("pulls/"+n)
        return p
    ready=False
    try:
        p=inspect()
        if not matches(p,True) or p.get("mergeable") is not True:return False
        ready=True
        run("gh","pr","ready",n,"--repo",REPO)
        p=inspect()
        if not matches(p,False) or p.get("mergeable") is not True:raise RuntimeError("PR changed")
        git("fetch","--no-tags","origin","main")
        if git("rev-parse","FETCH_HEAD")!=base:raise RuntimeError("Base changed")
        result=json.loads(run("gh","api","--method","PUT","repos/"+REPO+"/pulls/"+n+"/merge",
                              "-f","sha="+head,"-f","merge_method=merge").stdout)
        if result.get("merged") is not True:raise RuntimeError("Merge not confirmed")
        print("Gated merge confirmed",n,flush=True)
        return True
    except Exception as e:
        print("Gated merge stopped:",type(e).__name__,flush=True)
        if ready:
            try:
                p=api("pulls/"+n)
                if p.get("merged") is True and p.get("head",{}).get("sha")==head:return True
                if matches(p,False):run("gh","pr","ready",n,"--undo","--repo",REPO)
            except Exception:
                print("Check PR state manually; no merge retry",flush=True)
        return False

def publish(tid,raw,state=None,origin=None,allow_merge=False):
    assert re.fullmatch(r"A[0-9]{3}(?:R1)?",tid)
    is_generated=factory.GENERATED.fullmatch(tid)
    if is_generated:
        if state is None:raise ValueError("Missing approved state")
        t=catalog(state)[tid]
        if tid not in triage.approved_contracts(state,catalog(state)):raise ValueError("Missing independent approval")
        a=json.loads(factory.read_bounded(state/"dispatcher/dev-attempts"/(tid+".json")))
        if a.get("id")!=tid or a.get("contract_sha256")!=triage.contract_digest(t) or a.get("state") not in ("reserved","stopped"):raise ValueError("Invalid generated publication reservation")
    else:t=catalog()[tid.removesuffix("R1")]
    path=t["file"]
    assert re.fullmatch(r"ports/(playerbots|living-world|economy|classes|core)/[A-Za-z]+\.h",path)
    raw=validate(raw)
    branch="agents/"+tid
    prs=json.loads(run("gh","pr","list","--head",branch,"--state","all","--json","number,state,isDraft,isCrossRepository").stdout)
    if prs:
        if any(not p["isCrossRepository"] and (p["state"]=="MERGED" or p["state"]=="OPEN" and p["isDraft"]) for p in prs):
            print("Draft already recorded",tid);return
        raise RuntimeError("Existing non-draft or closed PR")
    git("fetch","--no-tags","origin","main")
    base=git("rev-parse","FETCH_HEAD")
    check_contract(base,tid,t,origin)
    fresh=False
    existing=run("git","ls-remote","--exit-code","--heads","origin","refs/heads/"+branch,check=False)
    if existing.returncode==0:
        git("fetch","--no-tags","origin","refs/heads/"+branch)
        head=git("rev-parse","FETCH_HEAD")
        # The recovered branch must contain exactly one candidate commit over a trusted main ancestor.
        parent=git("rev-parse",head+"^")
        assert len(git("rev-list","--parents","-n","1",head).split())==2
        run("git","merge-base","--is-ancestor",parent,base)
        check_contract(parent,tid,t,origin)
        assert git("diff","--name-status",parent,head)=="A\t"+path
        assert run("git","show",head+":"+path).stdout==raw
    elif existing.returncode==2:
        # Work on the current main; never push an old workflow tree.
        # The exact tested task contract must still match the latest base.
        git("switch","--detach",base)
        dest=ROOT/path
        if dest.exists():raise RuntimeError("Refuse overwrite")
        dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(raw)
        git("config","user.name","DemonCore dispatcher")
        git("config","user.email","41898282+github-actions[bot]@users.noreply.github.com")
        git("add","--",path)
        git("diff","--cached","--check")
        assert git("diff","--cached","--name-status")=="A\t"+path
        git("commit","-m","Agent candidate "+tid)
        head=git("rev-parse","HEAD")
        git("push","origin","HEAD:refs/heads/"+branch)
        fresh=True
    else:raise RuntimeError("Cannot inspect candidate branch")
    r=run("gh","pr","create","--draft","--base","main","--head",branch,"--title","DemonCore agent "+tid,"--body","Bounded candidate; isolated fixed tests and independent Sentinel review passed. Not integrated with live worldserver. Owner review and merge required.")
    print(r.stdout.strip())
    if allow_merge and fresh:
        gated_merge(r.stdout.strip(),head,base,origin)
def recover():
    state=pathlib.Path(os.environ["STATE_DIR"])
    for p in sorted((state/"dispatcher/dev-attempts").glob("*.json")):
        if not re.fullmatch(r"A[0-9]{3}(?:R1)?",p.stem):continue
        a=json.loads(p.read_text());tid=p.stem
        if a.get("publish")!="failure" or any(a.get(k)!="success" for k in ("propose","test","review")):continue
        assert a["id"]==tid
        # A manually recovered, already published candidate needs no artifact.
        prs=json.loads(run("gh","pr","list","--head","agents/"+tid,"--state","all","--json","number,state,isDraft,isCrossRepository").stdout)
        if any(not x["isCrossRepository"] and (x["state"]=="MERGED" or x["state"]=="OPEN" and x["isDraft"]) for x in prs):continue
        rid=str(a["run"]);assert re.fullmatch(r"[0-9]{1,20}",rid)
        meta=api("actions/runs/"+rid)
        assert meta["head_branch"]=="main" and meta["workflow_id"]==447462707 and meta["run_attempt"]==1 and meta["status"]=="completed"
        assert meta["repository"]["full_name"]==REPO and meta["head_repository"]["full_name"]==REPO
        jobs=api("actions/runs/"+rid+"/jobs?per_page=100")["jobs"]
        for name in ("reserve","propose","test","review"):
            assert len([j for j in jobs if j["name"]==name and j["conclusion"]=="success"])==1
        assert len([j for j in jobs if j["name"]=="publish" and j["conclusion"]=="failure"])==1
        sha=meta["head_sha"];assert re.fullmatch(r"[0-9a-f]{40}",sha)
        git("fetch","--no-tags","origin",sha)
        t=catalog(state)[tid] if factory.GENERATED.fullmatch(tid) else catalog()[tid.removesuffix("R1")]
        check_contract(sha,tid,t,os.environ.get("GITHUB_SHA"))
        artifacts=api("actions/runs/"+rid+"/artifacts")["artifacts"]
        assert len([x for x in artifacts if x["name"]=="candidate" and not x["expired"]])==1
        with tempfile.TemporaryDirectory() as d:
            run("gh","run","download",rid,"--name","candidate","--dir",d)
            files=list(pathlib.Path(d).iterdir())
            assert len(files)==1 and files[0].name=="candidate.h" and files[0].is_file() and not files[0].is_symlink() and files[0].stat().st_size<=12000
            publish(tid,files[0].read_text(),state=state,origin=sha)
        print("Recovered reviewed candidate",tid,flush=True)
        return
    print("No approved unpublished candidate")
if __name__=="__main__":
    import sys
    try:
        if sys.argv[1]=="recover":recover()
        elif sys.argv[1]=="publish":
            from develop import OUT,task
            t=task()
            state=pathlib.Path(os.environ["STATE_DIR"]) if t.get("generated") else None
            publish(os.environ["DEV_TASK"],(OUT/"candidate.h").read_text(),state=state,origin=os.environ.get("GITHUB_SHA"),allow_merge=True)
        else:raise RuntimeError("Unknown operation")
    except subprocess.CalledProcessError as e:
        # No credentials, raw provider responses or candidate contents in logs.
        print("Publication command failed:",e.cmd[0],e.returncode,flush=True);sys.exit(1)
    except Exception as e:
        print("Publication stopped:",type(e).__name__,flush=True);sys.exit(1)
