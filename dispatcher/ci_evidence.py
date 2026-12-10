"""Read bounded same-repository CI evidence. Only closed diagnostic patterns leave GitHub."""
import hashlib
import json
import os
import pathlib
import re
import resource
import subprocess
import tempfile
import artifact_evidence

MAX_LOG=2*1024*1024
MAX_JOBS=4
RUN=re.compile(r"[1-9][0-9]{0,19}")
SHA=re.compile(r"[0-9a-f]{40}")
WORKFLOWS={
    "DemonCore autonomous development":(".github/workflows/demoncore-development.yml","main"),
    "DemonCore autonomous audit dispatcher":(".github/workflows/demoncore-dispatcher.yml","main"),
    "Legion Living World integration build":(".github/workflows/living-world-linux.yml","integration/living-world-signals"),
    "Living World SQL transaction tests":(".github/workflows/living-world-sql.yml","integration/living-world-signals"),
    "Living World portable component tests":(".github/workflows/living-world-port.yml","integration/living-world-signals"),
}
NAMES={"admission","quota","reserve","audit","record","recover","propose","test","review","publish","triage_review","triage_record","build","sql","portable","inventory"}
STEPS={"Record immutable batch result without executing report content","Execute bounded read-only queue",
       "Independent Sentinel review of typed evidence","Generate candidate data only","Independent Sentinel review"}
PATTERNS=tuple(re.compile(p) for p in (
    r"Stopped DC-D[0-9]{2} (?:source|inference) (?:TimeoutError|HTTPError|URLError|ValueError|RuntimeError|KeyError|JSONDecodeError)",
    r"Audit stopped; state retained; inspect before retry",r"Go quota gate passed",r"GO billing verified: go-plus cost=0",
    r"Quota gate closed",r"Process completed with exit code [0-9]{1,3}\.?",
    r"Ran [0-9]{1,5} tests? in [0-9]{1,5}(?:\.[0-9]{1,6})?s",
    r"(?:IndentationError|SyntaxError|AssertionError|TimeoutError|RuntimeError|ValueError|KeyError|JSONDecodeError|compiler_error)"))
def diagnostic(line):
    s=re.sub(r"\x1b\[[0-9;]*m","",line).strip()
    m=re.search(r"\b\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z\s+",s)
    if m:s=s[m.end():].strip()
    if s.startswith("##[error]"):s=s[9:].strip()
    if any(p.fullmatch(s) for p in PATTERNS):return s
    m=re.match(r"^(IndentationError|SyntaxError|AssertionError|TimeoutError|RuntimeError|ValueError|KeyError|JSONDecodeError):",s)
    if m:return m[1]
    if re.match(r"^(?:[^\n]{1,300}:)?\s*(?:fatal )?error:",s):return "compiler_error"
    return None

def summarize(raw):
    found=[]
    for i,line in enumerate(raw.decode("utf-8","replace").splitlines(),1):
        d=diagnostic(line)
        if d and len(found)<32:found.append({"line":i,"event":d})
    return found

def validate(data,evidence):
    if isinstance(data,dict) and data.get("version")==3:
        if evidence.get("version")!=3 or data.get("workflow")!="DemonCore autonomous audit dispatcher" or "artifact" not in data:raise ValueError("Invalid artifact CI evidence")
        artifact_evidence.validate(data["artifact"])
        validate({**{k:v for k,v in data.items() if k!="artifact"},"version":2},{**evidence,"version":2})
        return data
    if evidence.get("version")==3:raise ValueError("Missing artifact evidence")
    if not isinstance(data,dict) or set(data)!={"version","run","sha","workflow","branch","attempt","jobs"}:
        raise ValueError("Invalid CI evidence")
    if data["version"]!=2 or data["run"]!=evidence["run"] or data["sha"]!=evidence["sha"]:
        raise ValueError("CI identity mismatch")
    if data["workflow"] not in WORKFLOWS or data["branch"]!=WORKFLOWS[data["workflow"]][1] or type(data["attempt"]) is not int or data["attempt"]<1:
        raise ValueError("Unknown workflow")
    jobs=data["jobs"]
    if not isinstance(jobs,list) or not 1<=len(jobs)<=MAX_JOBS or not any(j.get("conclusion") in ("failure","timed_out") for j in jobs):
        raise ValueError("Missing failed jobs")
    for j in jobs:
        if set(j)!={"id","name","conclusion","steps","log_sha256","diagnostics"} or not RUN.fullmatch(j["id"]) or j["name"] not in NAMES|{"other"} or j["conclusion"] not in ("failure","timed_out","success"):
            raise ValueError("Invalid job")
        if not isinstance(j["steps"],list) or len(j["steps"])>32:raise ValueError("Invalid steps")
        for s in j["steps"]:
            if set(s)!={"number","name","conclusion"} or type(s["number"]) is not int or not 0<=s["number"]<=1000 or s["name"] not in STEPS|{"other"} or s["conclusion"] not in ("failure","timed_out","success"):
                raise ValueError("Invalid step")
        if not isinstance(j["diagnostics"],list) or len(j["diagnostics"])>32:raise ValueError("Invalid diagnostics")
        if j["log_sha256"] is None:
            if j["diagnostics"]:raise ValueError("Log unavailable")
        elif not isinstance(j["log_sha256"],str) or not re.fullmatch(r"[0-9a-f]{64}",j["log_sha256"]):raise ValueError("Invalid digest")
        for d in j["diagnostics"]:
            if set(d)!={"line","event"} or type(d["line"]) is not int or not 1<=d["line"]<=MAX_LOG or not isinstance(d["event"],str) or not any(p.fullmatch(d["event"]) for p in PATTERNS):
                raise ValueError("Invalid diagnostic")
    if len(json.dumps(data))>18000:raise ValueError("Oversized evidence")
    return data

def collect(repo,evidence,api,logs):
    run=evidence["run"];sha=evidence["sha"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo) or not RUN.fullmatch(run) or not SHA.fullmatch(sha):raise ValueError("Invalid locator")
    meta=api("actions/runs/"+run);workflow=meta.get("name")
    if workflow not in WORKFLOWS:raise ValueError("Unknown workflow")
    path,branch=WORKFLOWS[workflow]
    if (str(meta.get("id"))!=run or meta.get("head_sha")!=sha or meta.get("path")!=path
        or meta.get("head_branch")!=branch or meta.get("status")!="completed" or meta.get("conclusion")!="failure"
        or any(meta.get(k,{}).get("full_name")!=repo for k in ("repository","head_repository"))):
        raise ValueError("Run identity mismatch")
    rows=api("actions/runs/"+run+"/jobs?filter=latest&per_page=100")["jobs"]
    # Audit catches exceptions and emits a stopped manifest, so its successful job is diagnostic too.
    selected=[j for j in rows if j.get("conclusion") in ("failure","timed_out")]
    if workflow=="DemonCore autonomous audit dispatcher":
        selected += [j for j in rows if j.get("name")=="audit" and j.get("conclusion")=="success"]
    jobs=[]
    for j in selected[:MAX_JOBS]:
        jid=str(j["id"])
        if not RUN.fullmatch(jid) or str(j.get("run_id"))!=run or j.get("head_sha",sha)!=sha or j.get("run_attempt",meta["run_attempt"])!=meta["run_attempt"]:
            raise ValueError("Job identity mismatch")
        row={"id":jid,"name":j["name"] if j["name"] in NAMES else "other","conclusion":j["conclusion"],
             "steps":[{"number":s["number"],"name":s["name"] if s["name"] in STEPS else "other","conclusion":s["conclusion"]}
                      for s in j.get("steps",[]) if s.get("conclusion") in ("failure","timed_out") or s.get("name") in STEPS][:32],
             "log_sha256":None,"diagnostics":[]}
        try:
            raw=logs(jid)
            if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_LOG:raise ValueError("Log unavailable")
            row.update(log_sha256=hashlib.sha256(raw).hexdigest(),diagnostics=summarize(raw))
        except (OSError,ValueError,subprocess.SubprocessError):pass
        jobs.append(row)
    return validate({"version":2,"run":run,"sha":sha,"workflow":workflow,"branch":branch,"attempt":meta["run_attempt"],"jobs":jobs},evidence)

def read_json(path,evidence):
    if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=18000:raise ValueError("Missing CI evidence")
    return validate(json.loads(path.read_text()),evidence)

def gh_collector(repo,evidence,state=None):
    if os.environ.get("OPENCODE_API_KEY"):raise RuntimeError("Collect without Go credential")
    def capture(args):
        with tempfile.TemporaryFile() as f:
            def bound():resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_LOG,MAX_LOG))
            subprocess.run(["gh",*args],stdout=f,stderr=subprocess.DEVNULL,timeout=40,check=True,preexec_fn=bound)
            f.seek(0);raw=f.read(MAX_LOG)
            if len(raw)>=MAX_LOG:raise ValueError("Output bound reached")
            return raw
    def api(path):return json.loads(capture(["api","repos/"+repo+"/"+path]))
    data=collect(repo,{**evidence,"version":2},api,lambda jid:capture(["run","view","--repo",repo,"--job",jid,"--log"]))
    if evidence.get("version")==3:
        if state is None:raise ValueError("Missing dispatcher state")
        run=evidence["run"]
        meta=api("actions/runs/"+run)
        if meta.get("run_attempt")!=1 or meta.get("workflow_id")!=447409641:raise ValueError("Untrusted artifact producer")
        data["artifact"]=artifact_evidence.verify(state,run,evidence["sha"],api("actions/runs/"+run+"/artifacts")["artifacts"],lambda ident:capture(["api","repos/"+repo+"/actions/artifacts/"+ident+"/zip"]),meta["repository"]["id"])
        data["version"]=3
    return validate(data,evidence)
