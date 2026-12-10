"""Bounded public GitHub discovery. Only immutable source data becomes read-only research."""
import base64
import datetime as dt
import hashlib
import json
import pathlib
import re
import urllib.parse
import urllib.request
import urllib.error

CORE="4cf91b4806e285ab14d3053de13282783addf01f"
BOTS="ab4f4b182a27a2720d23e7ae89fae5ede53a9296"
CORE_REPO="DemonCore-Legion/DemonCore"
BOTS_REPO="DemonCore-Legion/DemonCore-Playerbots"
TOPICS={
    "classes":("Arcanist","legion wow spells language:C++"),
    "core":("Titan","wow legion server language:C++"),
    "playerbots":("Phantom","wow playerbots language:C++"),
    "living-world":("Atlas","wow world events language:C++"),
    "economy":("Atlas","wow auction house bot language:C++"),
}
NATIVE={
    "classes":[(CORE_REPO,"src/server/scripts/Spells/spell_"+name+".cpp",CORE) for name in
               ("dk","dh","druid","hunter","mage","monk","paladin","priest","rogue","shaman","warlock","warrior")],
    "core":[(CORE_REPO,"src/server/game/World/World.cpp",CORE),(CORE_REPO,"src/server/game/Entities/Creature/Creature.cpp",CORE),
            (CORE_REPO,"src/server/game/Globals/ObjectAccessor.cpp",CORE)],
    "playerbots":[(BOTS_REPO,"src/PlayerbotAI.cpp",BOTS),(BOTS_REPO,"src/PlayerbotMgr.cpp",BOTS)],
    "living-world":[(CORE_REPO,"src/server/game/Events/GameEventMgr.cpp",CORE),(CORE_REPO,"src/server/game/Globals/QuestData.cpp",CORE)],
    "economy":[(CORE_REPO,"src/server/game/Handlers/AuctionHouseHandler.cpp",CORE)],
}
PATTERN=re.compile(r"\b(?:AfterCast|OnEffectRemove|GetSpellInfo|GetTargetCount|GetUnit|AddDelayedEvent|RemoveFromWorld|BeginTransaction|CommitTransaction|ModifyMoney|AddToMapWait|ShutdownServ)\b")
HEX=re.compile(r"[0-9a-f]{40}")
ID=re.compile(r"DC-D(?:[2-8][0-9]|95)")
STATIC_FORUM_IDS=frozenset(f"DC-D{i:02d}" for i in range(90,95))
STATIC_CHRONICLES_IDS=frozenset(f"DC-D{i:02d}" for i in range(96,100))
REPO=re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
LICENSES={"MIT","GPL-2.0","GPL-2.0-only","GPL-2.0-or-later","GPL-3.0","GPL-3.0-only","GPL-3.0-or-later","AGPL-3.0","AGPL-3.0-only","AGPL-3.0-or-later","Apache-2.0","BSD-2-Clause","BSD-3-Clause","MPL-2.0","NOASSERTION"}
MAX_PENDING=8
MAX_BYTES=2_000_000
# Public immutable fallback, checked at the pinned revision, never an invented search result.
DONOR_FALLBACK={
    "classes":[("wowdev/WoWDBDefs","README.md","dcc52f39eb07829a277f34922e1aaa218acea9aa","d2fc60751c19221c0eb90342c5d8d57952984e46")],
    "core":[("slash0x/DestinyCore","README.md","2d631f4e79b1d1dd0bcc674f97436ae4785700e0","1c568a907ad160025676cda43ee7a6faab98d374")],
    "playerbots":[("mod-playerbots/mod-playerbots","README.md","b239315262c40ddb968ed6f14878aded345e908a","1b5205168da62e3f2c1a4235ec61a1db44cc8b5b")],
    "living-world":[("Hisha/mod-living-world","README.md","116926ef9ce42ee0bba223c1e406cf62cedd9904","a415b2fcc752b524913668d2903fd2858aa2047f")],
    "economy":[("electrobutterfly/mod-playerbots-auctioneer","README.md","52db93f1884e1f37785553d51df22e9de951f8ff","43ef3c045c69ce70b594324421a97f73ab4b3c92")],
}

def http_status(stage,exc):
    print("Discovery HTTP",stage,"status",exc.code,flush=True)

def raw_blob(repo,path,ref,sha):
    if not safe_repo(repo) or not safe_path(path) or not HEX.fullmatch(ref) or not HEX.fullmatch(sha):raise ValueError("Invalid raw pin")
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    req=urllib.request.Request("https://raw.githubusercontent.com/"+repo+"/"+ref+"/"+path,headers={"User-Agent":"DemonCore-readonly-discovery/2"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=12) as res:raw=res.read(MAX_BYTES+1)
    data={"path":path,"size":len(raw),"sha":sha,"encoding":"base64","content":base64.b64encode(raw).decode()}
    decode(data) # verify Git object hash, not merely HTTP status
    return data

def native_pin(repo,path,ref):
    pins=json.loads((pathlib.Path(__file__).resolve().parent/"evidence.json").read_text())
    return next((p["sha"] for p in pins if (p["repo"],p["path"],p["ref"])==(repo,path,ref)),None)

def safe_repo(repo):
    return isinstance(repo,str) and REPO.fullmatch(repo) is not None and all(part not in (".","..") for part in repo.split("/"))

def safe_path(p):
    return isinstance(p,str) and 0<len(p)<=240 and all(re.fullmatch(r"[A-Za-z0-9_.-]+",part) and part not in (".","..") for part in p.split("/"))

def source(s):
    if not isinstance(s,dict) or set(s)!={"repo","path","ref","sha","first","last"}:
        raise ValueError("Invalid source descriptor")
    if not safe_repo(s["repo"]) or not safe_path(s["path"]) or not HEX.fullmatch(s["ref"]) or not HEX.fullmatch(s["sha"]):
        raise ValueError("Invalid source pin")
    if type(s["first"]) is not int or type(s["last"]) is not int or not 1<=s["first"]<=s["last"]<=200000 or s["last"]-s["first"]>=100:
        raise ValueError("Invalid source range")
    return s

def validate(d):
    if not isinstance(d,dict) or set(d)!={"version","id","topic","kind","sources","license_hint"} or d["version"]!=1 or not ID.fullmatch(d["id"]) or d["topic"] not in TOPICS or d["kind"] not in {"native","donor"} or d["license_hint"] not in LICENSES:
        raise ValueError("Invalid discovery descriptor")
    rows=d["sources"]
    if not isinstance(rows,list) or len(rows)!=(1 if d["kind"]=="native" else 2):raise ValueError("Invalid discovery sources")
    for s in rows:source(s)
    n=rows[0]
    if (n["repo"],n["path"],n["ref"]) not in NATIVE[d["topic"]]:raise ValueError("Unapproved native source")
    if d["kind"]=="native" and d["license_hint"]!="NOASSERTION":raise ValueError("Unverified license")
    if d["kind"]=="donor":
        s=rows[1]
        if s["repo"] in (CORE_REPO,BOTS_REPO) or not re.fullmatch(r"README(?:\.[A-Za-z0-9]+)?",s["path"].split("/")[-1],re.I) or s["first"]!=1:
            raise ValueError("Donor scope must be README only")
    return d

def key(d):
    # A native range and a donor source are different research questions.
    return (d["topic"],d["kind"],tuple((s["repo"].lower(),s["sha"],s["first"],s["last"]) for s in d["sources"]))

def load(state):
    rows={}
    seen=set()
    for p in sorted((state/"dispatcher/discovered-research").glob("DC-D*.json")):
        if not p.is_file() or p.is_symlink() or p.stat().st_size>10000:raise ValueError("Invalid discovery file")
        d=validate(json.loads(p.read_text()))
        if p.stem!=d["id"] or key(d) in seen:raise ValueError("Duplicate discovery")
        seen.add(key(d));rows[d["id"]]=d
    return rows

def task(d):
    d=validate(d);agent=TOPICS[d["topic"]][0]
    # The task includes exact range identity; no free-form donor text or model-produced commands.
    pins="; ".join(s["repo"]+"/"+s["path"]+" @ "+s["sha"]+" lines "+str(s["first"])+"-"+str(s["last"]) for s in d["sources"])
    return {"id":d["id"],"agent":agent,"priority":"P2","donors":pins,
            "task":"Read-only "+d["topic"]+" audit of these exact pinned source windows. Identify a specific reproducible safety hypothesis, compare donor README only as context where present. Do not copy code or infer retail behavior. License metadata is not clearance. "+pins,
            "acceptance":"Cite native file/line evidence, propose isolated boundary tests, distinguish unverified hypotheses from actual defects; no native gameplay changes without full integration evidence.",
            "status":"pending","requires_source_and_license_clearance":True}

def entries(d):
    return [[s["repo"],s["path"],s["sha"]] for s in validate(d)["sources"]]

def decode(data):
    if data.get("encoding")!="base64" or type(data.get("size")) is not int or not 0<data["size"]<=MAX_BYTES or not HEX.fullmatch(data.get("sha","")):raise ValueError("Unverified GitHub source")
    raw=base64.b64decode(data["content"],validate=False)
    if len(raw)!=data["size"] or hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=data["sha"]:raise ValueError("Blob mismatch")
    return raw.decode("utf-8").splitlines()

def public_api(path):
    if not isinstance(path,str) or not path.startswith(("search/repositories?","repos/")) or "\r" in path or "\n" in path:raise ValueError("Invalid public API path")
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    req=urllib.request.Request("https://api.github.com/"+path,headers={"Accept":"application/vnd.github+json","User-Agent":"DemonCore-readonly-discovery/1"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=12) as res:raw=res.read(3_000_001)
    if len(raw)>3_000_000:raise ValueError("Oversized public metadata")
    return json.loads(raw)

def native_window(topic,slot,rows,api,excluded,raw=None):
    native=NATIVE[topic]
    repo,path,ref=native[slot%len(native)]
    pin=native_pin(repo,path,ref) if raw is not None else None
    # Pinned source reads do not need the rate-limited GitHub REST API.
    if pin:
        try:data=raw(repo,path,ref,pin)
        except urllib.error.HTTPError as exc:
            http_status("native-raw",exc)
            data=api("repos/"+repo+"/contents/"+path+"?ref="+ref)
        if data.get("sha")!=pin:raise ValueError("Native inventory digest changed")
    else:
        data=api("repos/"+repo+"/contents/"+path+"?ref="+ref)
    if data.get("path")!=path:raise ValueError("Native path mismatch")
    lines=decode(data);sha=data["sha"]
    occupied=[(s["first"],s["last"]) for d in rows.values() for s in d["sources"] if s["repo"]==repo and s["sha"]==sha]
    if sha in excluded:occupied.append(tuple(excluded[sha]))
    for i,line in enumerate(lines,1):
        if not PATTERN.search(line):continue
        lo=max(1,i-12);hi=min(len(lines),i+32)
        if any(lo<=end and hi>=start for start,end in occupied):continue
        return source({"repo":repo,"path":path,"ref":ref,"sha":sha,"first":lo,"last":hi})
    return None

def donor_window(topic,rows,api,raw=None):
    q=urllib.parse.urlencode({"q":TOPICS[topic][1]+" fork:false archived:false","sort":"updated","order":"desc","per_page":5})
    try:results=api("search/repositories?"+q)["items"][:5]
    except urllib.error.HTTPError as exc:
        http_status("donor-search",exc)
        results=[]
    except (urllib.error.URLError,TimeoutError) as exc:
        print("Discovery donor search stopped:",type(exc).__name__,flush=True)
        results=[]
    seen={s["repo"].lower() for d in rows.values() for s in d["sources"] if s["repo"] not in (CORE_REPO,BOTS_REPO)}
    for item in results:
        repo=item.get("full_name","")
        if not safe_repo(repo) or repo.lower() in seen or repo.lower() in (CORE_REPO.lower(),BOTS_REPO.lower()) or item.get("private") is not False or item.get("archived") is True or item.get("fork") is True:continue
        hint=(item.get("license") or {}).get("spdx_id","NOASSERTION")
        if hint not in LICENSES:hint="NOASSERTION"
        try:
            rev=api("repos/"+repo+"/commits?per_page=1")[0]["sha"]
            if not HEX.fullmatch(rev):continue
            data=api("repos/"+repo+"/readme?ref="+rev)
            path=data["path"]
            if not safe_path(path) or not re.fullmatch(r"README(?:\.[A-Za-z0-9]+)?",path.split("/")[-1],re.I):continue
            lines=decode(data)
            if not lines:continue
            return source({"repo":repo,"path":path,"ref":rev,"sha":data["sha"],"first":1,"last":min(80,len(lines))}),hint
        except urllib.error.HTTPError as exc:
            http_status("donor-metadata",exc);continue
        except (OSError,ValueError,TypeError,KeyError,IndexError):continue
    if raw is not None:
        for repo,path,ref,sha in DONOR_FALLBACK.get(topic,()):
            if repo.lower() in seen:continue
            try:
                lines=decode(raw(repo,path,ref,sha))
                if lines:
                    print("Discovery using verified pinned fallback",repo,flush=True)
                    return source({"repo":repo,"path":path,"ref":ref,"sha":sha,"first":1,"last":min(80,len(lines))}),"NOASSERTION"
            except urllib.error.HTTPError as exc:http_status("donor-raw",exc)
            except (OSError,ValueError,TypeError,KeyError):continue
    return None

def available_slots(rows):
    reserved={t["id"] for t in json.loads((pathlib.Path(__file__).resolve().parent/"donor-backlog.json").read_text())["tasks"]}
    if reserved.intersection(rows):raise ValueError("Static/discovered task ID collision")
    return [f"DC-D{i:02d}" for i in range(20,100) if ID.fullmatch(f"DC-D{i:02d}") and f"DC-D{i:02d}" not in rows and f"DC-D{i:02d}" not in reserved]

def replenish(state,excluded=None,api=public_api,now=None,raw=None):
    """At most one native and one donor question/day. No Go call here."""
    import os
    if os.environ.get("OPENCODE_API_KEY"):raise RuntimeError("Discovery must not receive Go credential")
    now=now or dt.datetime.now(dt.timezone.utc)
    day=now.date().isoformat()
    folder=state/"dispatcher/discovered-research";folder.mkdir(parents=True,exist_ok=True)
    legacy=folder/("day-"+day+".json")
    marker=folder/("day-v2-"+day+".json")
    if marker.exists():return []
    if legacy.exists():
        # Exactly one repair of the confirmed 2026-12-10 HTTPError with zero additions.
        if day!="2026-12-10" or legacy.is_symlink() or json.loads(legacy.read_text())!={"version":1,"day":day,"state":"recorded","added":[]}:return []
    if raw is None and api is public_api:raw=raw_blob
    rows=load(state)
    attempted=set()
    for p in (state/"dispatcher/audit-attempts").glob("*.json"):
        if p.is_file() and not p.is_symlink():attempted.add(json.loads(p.read_text()).get("task",{}).get("id"))
    if sum(rid not in attempted for rid in rows)>=MAX_PENDING:return []
    slots=available_slots(rows)
    if not slots:return []
    # Reservation before network; no repeated query on a partially completed day.
    with marker.open("x") as f:json.dump({"version":1,"day":day,"state":"reserved"},f)
    ordered=tuple(TOPICS);ordinal=now.date().toordinal();topic=ordered[ordinal%len(ordered)]
    added=[]
    try:
        n=native_window(topic,ordinal//len(ordered),rows,api,excluded or {},raw)
        if n is not None:
            d=validate({"version":1,"id":slots.pop(0),"topic":topic,"kind":"native","sources":[n],"license_hint":"NOASSERTION"})
            with (folder/(d["id"]+".json")).open("x") as f:json.dump(d,f,sort_keys=True)
            rows[d["id"]]=d;added.append(d["id"])
            if slots and sum(rid not in attempted for rid in rows)<MAX_PENDING:
                donor=donor_window(topic,rows,api,raw)
                if donor:
                    s,hint=donor
                    d=validate({"version":1,"id":slots.pop(0),"topic":topic,"kind":"donor","sources":[n,s],"license_hint":hint})
                    with (folder/(d["id"]+".json")).open("x") as f:json.dump(d,f,sort_keys=True)
                    added.append(d["id"])
    except urllib.error.HTTPError as exc:http_status("native-or-discovery",exc)
    except (OSError,ValueError,TypeError,KeyError,IndexError) as exc:
        print("Discovery stopped:",type(exc).__name__,flush=True)
    marker.write_text(json.dumps({"version":1,"day":day,"state":"recorded","added":added},sort_keys=True))
    print("Discovered research:",len(added),flush=True)
    return added
