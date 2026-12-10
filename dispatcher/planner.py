"""Deterministic admission planner. Reports and CI metadata are data, never instructions."""
import json, pathlib, re, subprocess, hashlib
import triage as dynamic
import contract_factory as factory
import spec_review
import adaptive_budget as budget
ROOT=pathlib.Path(__file__).resolve().parent.parent
def read(p):return json.loads(p.read_text())
def catalog(state=None):
    base=read(ROOT/"dispatcher/dev-tasks.json")
    extra=read(ROOT/"dispatcher/dev-recipes.json")
    tasks=base+extra
    if state is not None:tasks+=list(factory.load(state).values())
    cat={t["id"]:t for t in tasks}
    if len(cat)!=len(tasks) or len({t["file"] for t in tasks})!=len(tasks): raise ValueError("Duplicate contract ID or path")
    def visit(tid,stack):
        if tid in stack or tid not in cat: raise ValueError("Invalid dependency graph")
        for dep in cat[tid].get("depends",[]): visit(dep,stack|{tid})
    for tid in cat: visit(tid,set())
    return cat
def gh(args):
    r=subprocess.run(["gh",*args],capture_output=True,text=True,timeout=30,check=True)
    return json.loads(r.stdout)
def inputs(state):
    reports=set()
    for p in sorted((state/"dispatcher/results").glob("*/manifest.json")):
        m=read(p)
        for r in m["results"]:
            if r.get("status")=="review_required" and re.fullmatch(r"DC-D[0-9]{2}",r.get("id","")) and dynamic.report_evidence(state,r["id"]):reports.add(r["id"])
    attempts={p.stem:read(p) for p in (state/"dispatcher/dev-attempts").glob("*.json") if re.fullmatch(r"A[0-9]{3}(?:R1)?",p.stem)}
    prs=gh(["pr","list","--state","all","--limit","100","--json","headRefName,isDraft,state,number,mergedAt,headRepositoryOwner,isCrossRepository"])
    published={p["headRefName"].split("/")[-1] for p in prs if not p["isCrossRepository"] and re.fullmatch(r"agents/A[0-9]{3}(?:R1)?",p["headRefName"]) and (p["state"]=="MERGED" or p["state"]=="OPEN" and p["isDraft"])}
    ci=gh(["run","list","--limit","50","--json","databaseId,workflowName,headBranch,headSha,conclusion,status"])
    return reports,attempts,published,ci
def plan(reports,attempts,published,ci,approved=(),cat=None):
    cat=catalog() if cat is None else cat; rows=[]; triage=[]
    complete={i.removesuffix("R1") for i in published}
    for tid,t in cat.items():
        sources=t.get("reports",[])
        deps=t.get("depends",[])
        assert all(d in cat and d!=tid for d in deps)
        row={"id":tid,"priority":t.get("priority",0),"depends":deps,"reports":sources,"file":t["file"],"state":"ready"}
        if tid in complete:row["state"]="draft_or_merged"
        elif not set(sources)<=reports:row["state"]="waiting_evidence"
        elif t.get("admission") in ("sentinel","generated-sentinel") and tid not in approved:row["state"]="waiting_sentinel"
        elif not set(deps)<=complete:row["state"]="waiting_dependency"
        elif tid in attempts:
            a=attempts[tid]
            # One explicitly authorized historical recovery: run 48432905003 logged ValueError.
            # Its precise source is unknown; do not generalize to other failed inference.
            if tid=="A007" and a.get("run")=="48432905003" and a.get("state")=="stopped" and a.get("propose")=="failure" and all(a.get(k)=="skipped" for k in ("test","review","publish")) and "failure_kind" not in a:
                a={**a,"failure_kind":"historical_value_error"}
            # No automatic retry for other ambiguous inference, publication or infra errors.
            if not t.get("generated") and a.get("state")=="stopped" and (a.get("propose")=="failure" and a.get("failure_kind") in ("invalid_candidate","historical_value_error") or a.get("propose")=="success" and (a.get("test")=="failure" and a.get("failure_kind")=="test_failure" or a.get("review")=="failure" and a.get("failure_kind")=="sentinel_reject")):
                rid=tid+"R1"
                row["state"]="retry_pending" if rid not in attempts else "retry_exhausted"
                if rid not in attempts:
                    rows.append({**row,"id":rid,"state":"ready","retry_of":tid,"feedback":a["failure_kind"],"priority":-1})
            else:row["state"]="reserved_or_blocked"
            if a.get("publish")=="failure" and a.get("review")=="success":triage.append({"key":"publish:"+tid,"priority":0,"reason":"approved candidate publication failed; recover branch without inference"})
        rows.append(row)
    known={"DemonCore autonomous development","DemonCore autonomous audit dispatcher","Legion Living World integration build","Living World SQL transaction tests","Living World portable component tests"}
    for r in ci:
        if r.get("workflowName") in known and r.get("headBranch") in ("main","integration/living-world-signals") and r.get("status")=="completed" and r.get("conclusion")=="failure":
            item={"key":"ci:"+str(r["databaseId"]),"priority":0,"reason":"inspect failed trusted CI; no automatic infrastructure patch","sha":r["headSha"]}
            if r["workflowName"]=="DemonCore autonomous audit dispatcher":item["ci_version"]=3
            triage.append(item)
    for tid,t in cat.items():
        if t.get("generated") and tid not in approved and tid not in complete and set(t["reports"])<=reports:
            triage.append({"key":"generated:"+tid+":"+t["generated"]["evidence_sha256"],"review_version":2,"priority":1,"reason":"independent specification admission before candidate generation"})
    # Unmapped completed audit findings become explicit research backlog, not arbitrary executable tests.
    mapped={s for t in cat.values() if not t.get("generated") for s in t.get("reports",[])}
    gated={s for t in cat.values() if t.get("admission")=="sentinel" and t["id"] not in approved for s in t.get("reports",[])}
    for rid in sorted((reports-mapped)|(reports&gated)):
        triage.append({"key":"report:"+rid,"priority":1,"reason":"review findings and establish a fixed acceptance contract"})
    rows.sort(key=lambda r:(r["priority"],r["id"]))
    # Deduplicate by component path among ready tasks.
    seen=set()
    for r in rows:
        if r["state"]=="ready":
            if r["file"] in seen:r["state"]="duplicate"
            seen.add(r["file"])
    for tid,a in attempts.items():
        if re.fullmatch(r"A[0-9]{3}(?:R1)?",tid) and tid not in published and tid.removesuffix("R1") not in complete and a.get("publish")=="failure" and a.get("review")=="success":
            triage.append({"key":"publish:"+tid,"priority":0,"reason":"approved candidate publication failed; recover branch without inference"})
        if re.fullmatch(r"A[0-9]{3}(?:R1)?",tid) and a.get("failure_kind")=="sentinel_reject" and a.get("state")=="stopped" and a.get("review")=="failure":
            triage.append({"key":"reject:"+tid,"priority":0,"reason":"independent review of rejected candidate contract"})
    triage={r["key"]:r for r in triage}
    # Preserve approved code and stop further generation if publication is blocked.
    blocked=any(r["key"].startswith("publish:") for r in triage.values())
    if blocked:
        for r in rows:
            if r["state"]=="ready":r["state"]="waiting_publication"
    return {"version":1,"tasks":rows,"triage":sorted(triage.values(),key=lambda r:(r["priority"],r["key"])),"publication_blocked":blocked}
def replenish(state,values=None):
    if values is None:values=budget.from_env()
    factory.replenish(state,catalog())
    cat=catalog(state)
    result=plan(*inputs(state),approved=dynamic.approved_contracts(state,cat),cat=cat)
    allocation=budget.allocation(state,values,cat)
    result["adaptive_budget"]=allocation
    if not budget.permits(allocation,"development"):
        for row in result["tasks"]:
            if row["state"]=="ready":row["state"]="waiting_go_budget"
    attempts=dynamic.load_attempts(state)
    import public_leads
    result["community_leads"],community_items=public_leads.queue(state,attempts)
    result["triage"]+=community_items
    eligible=[]
    blocked_specs=set()
    for item in result["triage"]:
        if item["key"].startswith("generated:"):
            legacy=dynamic.dynamic_tasks([{**item,"review_version":1}],{})[0]["id"]
            fresh=dynamic.dynamic_tasks([item],{})[0]["id"]
            tid=item["key"].split(":")[1]
            if legacy in attempts and not spec_review.allow_migration(state,attempts[legacy]):
                blocked_specs.add(tid);continue
            if fresh in attempts:
                blocked_specs.add(tid);continue
        eligible.append(item)
    for row in result["tasks"]:
        if row["id"] in blocked_specs and row["state"]=="waiting_sentinel":row["state"]="waiting_new_evidence"
    result["dynamic_tasks"]=dynamic.dynamic_tasks(eligible,attempts)
    if not budget.permits(allocation,"triage"):
        for row in result["tasks"]:
            if row["state"]=="waiting_sentinel" and factory.GENERATED.fullmatch(row["id"]):row["state"]="waiting_review_budget"
    p=state/"dispatcher/dev-queue.json";p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print("Queue:",sum(r["state"]=="ready" for r in result["tasks"]),"ready;",len(result["triage"]),"triage records",flush=True)
    return result
