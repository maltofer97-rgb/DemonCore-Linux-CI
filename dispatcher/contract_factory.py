"""Deterministic, typed engineering contracts from verified research.

Model text can suggest a category, never an ID, path, command, test, formula or dependency.
All generated candidates are original standalone C++ predicates, not native runtime fixes.
"""
import hashlib
import json
import pathlib
import re
import datetime as dt

CORE="4cf91b4806e285ab14d3053de13282783addf01f"
BOTS="ab4f4b182a27a2720d23e7ae89fae5ede53a9296"
DOMAIN={
    "core":(1,"Titan","glm-5.3"),
    "classes":(2,"Arcanist","mimo-v2.6-flash"),
    "playerbots":(3,"Phantom","deepseek-v4.1-flash"),
    "living-world":(4,"Titan","glm-5.3"),
    "economy":(5,"Atlas","mimo-v2.6-flash"),
}
# Trusted primitives compose a closed contract grammar. No user/model-selected thresholds.
# The same domain/invariant always has the same ID and filename across all reports.
RULES={
    "index":(1,"EffectIndexFence","indexAllowed",
             "std::uint32_t index,std::uint32_t count,bool loaded",
             "loaded && index<count",
             [("0,0,true",False),("0,1,true",True),("1,1,true",False),("0,1,false",False),("4294967294u,4294967295u,true",True),("4294967295u,4294967295u,true",False)],
             r"effect.index|spellinfo|out.of.bounds|index bounds|array bounds|null deref"),
    "debit":(2,"ResourceDebitFence","debitAllowed",
             "std::uint64_t available,std::uint64_t requested,std::uint64_t retained",
             "retained<=available && requested<=available-retained",
             [("0,0,0",True),("0,1,0",False),("8,5,3",True),("8,6,3",False),("1,0,2",False),("18446744073709551615ULL,18446744073709551615ULL,1",False)],
             r"resource cost|charge consumption|absorb budget|mana cost|insufficient (?:power|money)|resource debit|underflow"),
    "cast":(3,"OutcomeCommitFence","commitAllowed",
             "bool successful,bool resolved,bool alreadyCommitted",
             "successful && resolved && !alreadyCommitted",
             [("true,true,false",True),("false,true,false",False),("true,false,false",False),("true,true,true",False),("false,false,true",False)],
             r"failed.cast|aftercast|failed cast|triggered cast|cast cancellation|exactly.once|repeated cast"),
    "count":(4,"ResolvedCountFence","countAllowed",
             "std::uint32_t selected,std::uint32_t resolved,bool requireAll",
             "resolved>0 && resolved<=selected && (!requireAll || resolved==selected)",
             [("0,0,false",False),("1,0,false",False),("3,2,false",True),("3,2,true",False),("3,3,true",True),("2,3,false",False)],
             r"target.count|target resolution|divisor|resolved target|targetcount|unresolved target"),
    "cleanup":(5,"OwnedCleanupFence","cleanupAllowed",
             "std::uint64_t expectedOwner,std::uint64_t actualOwner,bool active,bool removalPending",
             "expectedOwner!=0 && expectedOwner==actualOwner && active && !removalPending",
             [("1,1,true,false",True),("0,0,true,false",False),("1,2,true,false",False),("1,1,false,false",False),("1,1,true,true",False)],
             r"aura (?:removal|leak)|onremove|clone cleanup|summon ownership|despawn|stale summon|map unload"),
    "credit":(6,"CheckedCreditFence","creditAllowed",
             "std::uint64_t balance,std::uint64_t credit,std::uint64_t ceiling",
             "balance<=ceiling && credit<=ceiling-balance",
             [("0,0,0",True),("0,1,0",False),("8,2,10",True),("8,3,10",False),("11,0,10",False),("18446744073709551615ULL,1,18446744073709551615ULL",False)],
             r"overflow|gold conservation|money conservation|credit overflow|arithmetic overflow"),
}
# Restrict applicable domain/invariant combinations; avoid replicating existing A001-A013 guards.
ALLOWED={
    "core":{"index","count","credit"},
    "classes":{"index","debit","cast","count","cleanup","credit"},
    "playerbots":{"index","debit","cast","count"},
    "living-world":{"index","cast","count","cleanup"},
    "economy":{"debit","cast","credit"},
}
LIMIT=32
NEW_PER_RUN=2
DAILY_DEVELOPMENT=1
GENERATED=re.compile(r"A[1-5]0[1-6]")
RID=re.compile(r"DC-D[0-9]{2}")
SHA=re.compile(r"[0-9a-f]{64}")
BATCH=re.compile(r"[0-9a-f]{24}")

def digest(raw):return hashlib.sha256(raw).hexdigest()

def read_bounded(p,limit=100000):
    if not p.is_file() or p.is_symlink() or not 0<p.stat().st_size<=limit:raise ValueError("Invalid generated evidence file")
    return p.read_bytes()

def evidence(state,batch,rid):
    """Bind the exact native-source report, reservation, actor and zero-cost manifest."""
    if not BATCH.fullmatch(batch) or not RID.fullmatch(rid):raise ValueError("Invalid research identity")
    from triage import verified_report
    p=state/"dispatcher/results"/batch
    mraw=read_bounded(p/"manifest.json");m=json.loads(mraw)
    if m.get("batch")!=batch or m.get("core")!=CORE or m.get("bots")!=BOTS or m.get("complete") is not True or len(m.get("results",[]))!=1:raise ValueError("Invalid research manifest")
    row=m["results"][0];raw=read_bounded(p/(rid+".md"))
    if row.get("id")!=rid or row.get("agent") not in {"Titan","Phantom","Atlas","Arcanist"} or not verified_report(row,raw):raise ValueError("Unverified research")
    a=json.loads(read_bounded(state/"dispatcher/audit-attempts"/(batch+".json")))
    if a.get("batch")!=batch or a.get("task",{}).get("id")!=rid or a["task"].get("agent")!=row["agent"] or a.get("entries")!=row.get("sources") or not isinstance(row.get("sources"),list) or not row["sources"]:raise ValueError("Research reservation mismatch")
    sources=row["sources"]
    import discovery
    if discovery.ID.fullmatch(rid):
        d=discovery.load(state).get(rid)
        if not d or discovery.entries(d)!=sources or discovery.task(d)!=a["task"]:raise ValueError("Discovered source reservation mismatch")
    else:
        root=pathlib.Path(__file__).resolve().parent
        pins={(p["repo"],p["path"],p["sha"]) for p in json.loads((root/"evidence.json").read_text())}
        if any(tuple(s) not in pins for s in sources):raise ValueError("Source not in trusted pin inventory")
    if any(not isinstance(s,list) or len(s)!=3 or not all(isinstance(v,str) for v in s) or not re.fullmatch(r"[0-9a-f]{40}",s[2]) for s in sources):raise ValueError("Invalid source list")
    return raw.decode("utf-8"),digest(mraw+b"\0"+raw),sources,row["agent"]

def domains(sources):
    found=set()
    for repo,path,_ in sources:
        if repo=="DemonCore-Legion/DemonCore-Playerbots" and path.startswith("src/"):found.add("playerbots")
        if repo!="DemonCore-Legion/DemonCore":continue
        if path.startswith("src/server/scripts/Spells/"):found.add("classes")
        elif "/AuctionHouse/" in path or path.endswith("/AuctionHouseHandler.cpp"):found.add("economy")
        elif "/Events/" in path or path.endswith("/QuestData.cpp"):found.add("living-world")
        elif path.startswith("src/server/game/"):found.add("core")
    return found

def options(text,sources):
    # Text is only a trigger to ask the independent reviewer; not a defect assertion.
    return [(domain,rule) for domain in sorted(domains(sources))
            for rule in sorted(ALLOWED[domain]) if re.search(RULES[rule][-1],text,re.I)]

def identity(domain,rule):
    return "A"+str(DOMAIN[domain][0]*100+RULES[rule][0])

def descriptor(domain,rule,batch,rid,fingerprint):
    if domain not in DOMAIN or rule not in ALLOWED[domain] or not BATCH.fullmatch(batch) or not RID.fullmatch(rid) or not SHA.fullmatch(fingerprint):raise ValueError("Invalid contract descriptor")
    return {"version":1,"id":identity(domain,rule),"domain":domain,"rule":rule,"batch":batch,"report":rid,"evidence_sha256":fingerprint}

def contract(d):
    domain,rule=d["domain"],d["rule"]
    if d!=descriptor(domain,rule,d["batch"],d["report"],d["evidence_sha256"]):raise ValueError("Descriptor mismatch")
    _,agent,model=DOMAIN[domain];_,name,fn,args,condition,cases,_=RULES[rule]
    namespace=domain.replace("-","_")
    test='#include "'+name+'.h"\n#include <cassert>\nusing namespace demoncore::generated::'+namespace+';\nint main(){'+''.join('assert('+('' if yes else '!')+fn+'('+values+'));' for values,yes in cases)+'}\n'
    spec=("Original isolated C++17 predicate in namespace demoncore::generated::"+namespace+
          "; inline bool "+fn+"("+args+"). Return exactly ("+condition+
          "). No I/O, game pointers, donor code, native IDs, gameplay behavior changes or runtime proof. "+
          "Source evidence motivates a testable safety invariant only.")
    return {"id":d["id"],"agent":agent,"model":model,"file":"ports/"+domain+"/"+name+".h","priority":0 if domain=="classes" else 1,
            "depends":[],"reports":[d["report"]],"admission":"generated-sentinel","generated":d,"spec":spec,"test":test}

def load(state):
    rows={}
    for p in sorted((state/"dispatcher/generated-contracts").glob("*.json")):
        if not GENERATED.fullmatch(p.stem):raise ValueError("Unknown generated contract file")
        d=json.loads(read_bounded(p));t=contract(d)
        if p.stem!=t["id"]:raise ValueError("Generated ID mismatch")
        text,fingerprint,sources,_=evidence(state,d["batch"],d["report"])
        if fingerprint!=d["evidence_sha256"] or (d["domain"],d["rule"]) not in options(text,sources):raise ValueError("Generated research changed")
        rows[p.stem]=t
    if len(rows)>LIMIT:raise ValueError("Generated contract capacity")
    return rows

def replenish(state,static):
    existing=load(state)
    folder=state/"dispatcher/generated-contracts"
    candidates=[]
    for p in sorted((state/"dispatcher/results").glob("*/manifest.json")):
        try:
            m=json.loads(read_bounded(p))
            if len(m.get("results",[]))!=1:continue
            rid=m["results"][0].get("id","")
            text,fingerprint,sources,_=evidence(state,p.parent.name,rid)
        except (ValueError,TypeError,KeyError,OSError):continue
        for domain,rule in options(text,sources):
            d=descriptor(domain,rule,p.parent.name,rid,fingerprint)
            candidates.append(d)
    candidates.sort(key=lambda d:(0 if d["domain"]=="classes" else 1,d["id"],d["batch"]))
    added=0
    used_paths={t["file"] for t in [*static.values(),*existing.values()]}
    for d in candidates:
        if added>=NEW_PER_RUN or len(existing)>=LIMIT:break
        t=contract(d)
        if t["id"] in static or t["id"] in existing or t["file"] in used_paths:continue
        folder.mkdir(parents=True,exist_ok=True)
        with (folder/(t["id"]+".json")).open("x") as f:json.dump(d,f,sort_keys=True)
        existing[t["id"]]=t;used_paths.add(t["file"]);added+=1
    print("Generated contracts:",added,"new,",len(existing),"total",flush=True)
    return existing

def context(state,t):
    d=t["generated"]
    text,fingerprint,_,_=evidence(state,d["batch"],d["report"])
    if fingerprint!=d["evidence_sha256"]:raise ValueError("Generated source changed")
    return text[:12000],fingerprint

def source_digest(state,t):
    d=t["generated"]
    context(state,t)
    row=json.loads(read_bounded(state/"dispatcher/results"/d["batch"]/"manifest.json"))["results"][0]
    return row["source_context_sha256"]

def check_source_context(state,t,text):
    if not isinstance(text,str) or not 0<len(text)<=12000 or digest(text.encode())!=source_digest(state,t):raise ValueError("Pinned source context mismatch")
    return text

def collect_source_context(state,t):
    import audit,discovery
    d=t["generated"];rid=d["report"]
    _,_,sources,_=evidence(state,d["batch"],rid)
    pins=discovery.load(state)[rid]["sources"] if discovery.ID.fullmatch(rid) else []
    return check_source_context(state,t,audit.sources(sources,pins))

def daily_allowed(state,now=None):
    day=(now or dt.datetime.now(dt.timezone.utc)).date().isoformat()
    count=0
    for p in (state/"dispatcher/dev-attempts").glob("*.json"):
        if GENERATED.fullmatch(p.stem.removesuffix("R1")):
            a=json.loads(read_bounded(p))
            if a.get("day")==day:count+=1
    return count<DAILY_DEVELOPMENT
