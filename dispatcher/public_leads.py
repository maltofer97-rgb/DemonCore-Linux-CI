"""Read-only public community metadata. No post text, identities, or model calls."""
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import unicodedata
import urllib.parse
import urllib.error
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import adaptive_discovery as ad

REPOS={
    "Titans-Project/LegionCore-Reforged":883414951,
    "The-Legion-Preservation-Project/LegionCore-7.3.5":858205681,
    "LegionEmulationProject/AshamaneCore":281553376,
    "psychochaingang/LrdPsychoChains-WOW-HUB":1367880724,
}
# No direct forum feed has been approved. The parser is ready for an explicitly
# reviewed public endpoint; it is not a scraper or a way around site restrictions.
RSS_FEEDS={}
SIGNALS={
    "db2":("Titan","DC-D90",r"\b(?:db2|wdc[123]|casc|extract(?:or|ion)|mmaps?|vmaps?)\b"),
    "bots":("Phantom","DC-D91",r"\b(?:playerbots?|partybot|legionbotai|lfg|bot sessions?|bots?)\b"),
    "invasion":("Atlas","DC-D92",r"\b(?:invasions?|assaults?|world quests?|world states?)\b"),
    "rights":("Sentinel","DC-D93",r"\b(?:licen[cs]e|provenance|copyright)\b"),
    "spells":("Arcanist","DC-D94",r"\b(?:spellinfo|spell effects?|effects? index|spell|hunter|mage|warlock|rogue|druid|shaman|paladin|priest|monk|death knight|demon hunter|warrior|pets?)\b"),
    "scenario":("Atlas","DC-D11",r"\b(?:broken shore|scenario|artifact quests?|progression)\b"),
    "economy":("Atlas","DC-D09",r"\b(?:auction|economy|gold|money|trade)\b"),
    "core":("Titan","DC-D03",r"\b(?:crash(?:es)?|segfault|health|overkill|phasing|terrain|instance|shutdown|startup|clang|database errors?)\b"),
}
NUM=re.compile(r"[1-9][0-9]{0,19}")
HEX=re.compile(r"[0-9a-f]{64}")
UTC=dt.timezone.utc
INTERVAL=21600
MAX_LEADS=512
MAX_NEW=12
def sha(data):return hashlib.sha256(data).hexdigest()
def instant(v):
    if not isinstance(v,str) or len(v)>40:raise ValueError("Invalid date")
    t=dt.datetime.fromisoformat(v.replace("Z","+00:00"))
    if t.tzinfo is None:raise ValueError("Missing timezone")
    return t.astimezone(UTC)
def iso(t):return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
def classify(title,legion=False):
    if not isinstance(title,str) or not 1<=len(title)<=500:return None
    t=" ".join(unicodedata.normalize("NFKC",title).casefold().split())
    if legion and not re.search(r"\b(?:legion|26972|7\.3\.5)\b",t):return None
    if re.search(r"\b(?:torrent|download|vip|patreon|repack)\b",t):return None
    for key,(_,_,pat) in SIGNALS.items():
        if re.search(pat,t):return key,sha(t.encode())
    return None
def descriptor(source,number,signal,title_hash,updated):
    if not isinstance(number,str) or not NUM.fullmatch(number) or signal not in SIGNALS or not isinstance(title_hash,str) or not HEX.fullmatch(title_hash):raise ValueError("Invalid lead")
    if source in REPOS:url="https://github.com/"+source+"/issues/"+number
    elif source in RSS_FEEDS:url="https://"+RSS_FEEDS[source]["host"]+"/t/"+number
    else:raise ValueError("Unknown source")
    agent,report,_=SIGNALS[signal]
    return {"version":1,"id":sha((source+":"+number).encode()),"source":source,"number":number,"url":url,"signal":signal,"agent":agent,"report":report,"title_sha256":title_hash,"updated_at":iso(instant(updated))}
def validate(row):
    if not isinstance(row,dict) or row!=descriptor(row["source"],row["number"],row["signal"],row["title_sha256"],row["updated_at"]):raise ValueError("Lead mismatch")
    return row
def issue_rows(repo,items,now):
    if repo not in REPOS or not isinstance(items,list) or len(items)>20:raise ValueError("Issue response")
    base="https://api.github.com/repos/"+repo
    rows=[]
    for x in items:
        if not isinstance(x,dict) or "pull_request" in x:continue
        n=x.get("number")
        if type(n) is not int or n<=0:continue
        number=str(n)
        if x.get("repository_url")!=base or x.get("url")!=base+"/issues/"+number or x.get("html_url")!="https://github.com/"+repo+"/issues/"+number:continue
        try:
            t=instant(x["updated_at"]);c=classify(x.get("title"))
            if c and now-dt.timedelta(days=90)<=t<=now+dt.timedelta(minutes=5):
                rows.append(descriptor(repo,number,*c,iso(t)))
        except (ValueError,TypeError,KeyError):continue
    return rows
def rss_rows(source,raw,now):
    """Pure RSS/Atom parser; no network. Only reviewed registry sources, exact host."""
    f=RSS_FEEDS[source]
    if not isinstance(raw,bytes) or not 0<len(raw)<=512*1024:raise ValueError("Feed size")
    raw.decode("utf-8-sig")
    if b"\x00" in raw or re.search(br"<!\s*(?:DOCTYPE|ENTITY)",raw,re.I):raise ValueError("Unsafe XML")
    root=ET.fromstring(raw);ns="{http://www.w3.org/2005/Atom}"
    if root.tag=="rss":nodes=root.findall("./channel/item")
    elif root.tag==ns+"feed":nodes=root.findall(ns+"entry")
    else:raise ValueError("Unsupported feed")
    rows=[]
    for n in nodes[:100]:
        atom=n.tag==ns+"entry"
        title=n.findtext(ns+"title" if atom else "title")
        if atom:
            link=next((x.get("href","") for x in n.findall(ns+"link") if x.get("rel","alternate")=="alternate"),"")
        else:link=n.findtext("link") or ""
        try:
            u=urllib.parse.urlsplit(link)
            if u.scheme!="https" or u.netloc!=f["host"] or u.query or u.fragment:continue
            m=re.fullmatch(f["topic_path"],u.path)
            if not m or not NUM.fullmatch(m[1]):continue
            if atom:t=instant(n.findtext(ns+"updated") or n.findtext(ns+"published"))
            else:
                t=parsedate_to_datetime(n.findtext("pubDate"))
                if t.tzinfo is None:continue
                t=t.astimezone(UTC)
            c=classify(title,True)
            if c and now-dt.timedelta(days=90)<=t<=now+dt.timedelta(minutes=5):rows.append(descriptor(source,m[1],*c,iso(t)))
        except (ValueError,TypeError,IndexError,AttributeError):continue
    return rows
def folder(state):return state/"dispatcher/public-leads"
def read(path,limit=100000):
    if not path.is_file() or path.is_symlink() or not 0<path.stat().st_size<=limit:raise ValueError("Invalid lead file")
    return json.loads(path.read_bytes())
def load(state):
    rows={}
    for path in sorted(folder(state).glob("lead-*.json")):
        row=validate(read(path,4096))
        if path.stem!="lead-"+row["id"]:raise ValueError("Lead path mismatch")
        rows[row["id"]]=row
    if len(rows)>MAX_LEADS:raise ValueError("Lead capacity")
    return rows
def save(state,rows,found):
    p=folder(state);p.mkdir(parents=True,exist_ok=True)
    titles={(r["signal"],r["title_sha256"]) for r in rows.values()}
    added=[]
    for r in sorted(found,key=lambda r:(r["updated_at"],r["id"]),reverse=True):
        if len(added)>=MAX_NEW or len(rows)>=MAX_LEADS:break
        row=validate(r);lid=row["id"];key=(row["signal"],row["title_sha256"])
        if lid in rows or key in titles:continue
        with (p/("lead-"+lid+".json")).open("x") as f:json.dump(row,f,sort_keys=True)
        rows[lid]=row;titles.add(key);added.append(lid)
    return added
def monitor_state(state):
    p=folder(state)/"monitor.json"
    if not p.exists():return {}
    m=read(p)
    if m.get("version")!=1 or not NUM.fullmatch(m.get("run","")) or type(m.get("next_at")) is not int or type(m.get("github_pause_until",0)) is not int or type(m.get("failures",0)) is not int or not 0<=m.get("failures",0)<=20:raise ValueError("Monitor state")
    return m
def github_pause(state,now):return monitor_state(state).get("github_pause_until",0)>int(now.timestamp())
def rss_fetch(config,previous,request=None):
    """Registry entries require independently reviewed permission and exact URLs.
    No automatic registration. Robots failures deny access; no redirects or proxy."""
    for k in ("url","robots_url","permission_url"):
        u=urllib.parse.urlsplit(config[k])
        if u.scheme!="https" or u.netloc!=config["host"] or u.username or u.password or u.fragment:raise ValueError("Invalid RSS endpoint")
    if urllib.parse.urlsplit(config["robots_url"]).path!="/robots.txt":raise ValueError("Invalid robots endpoint")
    ua="DemonCore-PublicFeedMonitor/1"
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    def get(url,headers,limit):
        req=urllib.request.Request(url,headers={"User-Agent":ua,**headers})
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=10) as res:
            data=res.read(limit+1);h=res.headers
        if len(data)>limit:raise ValueError("Oversized response")
        return data,h
    get=request or get
    # Compare currently published permission text to the independently reviewed
    # content hash; any change requires re-review, not automatic interpretation.
    permission,_=get(config["permission_url"],{},512*1024)
    if sha(permission)!=config["permission_sha256"]:raise PermissionError("Reviewed access policy changed")
    raw,_=get(config["robots_url"],{},65536)
    rules=raw.decode("utf-8").splitlines()
    if not any(re.match(r"^\s*user-agent\s*:",line,re.I) for line in rules):raise PermissionError("Unverified robots policy")
    # The standard parser does not implement every wildcard/end-anchor rule.
    # Reject these rather than risk interpreting a restriction too narrowly.
    for line in rules:
        m=re.match(r"^\s*(?:allow|disallow)\s*:\s*([^#]*)",line,re.I)
        if m and any(c in m[1] for c in "*$"):raise PermissionError("Complex robots rule requires separate review")
    rp=urllib.robotparser.RobotFileParser();rp.parse(rules)
    if not rp.can_fetch(ua,config["url"]):raise PermissionError("Feed excluded by robots")
    headers={"Accept":"application/rss+xml, application/atom+xml, application/xml, text/xml"}
    for k,h in (("etag","If-None-Match"),("last_modified","If-Modified-Since")):
        v=previous.get(k)
        if isinstance(v,str) and 0<len(v)<=256 and all(32<=ord(c)<=126 for c in v):headers[h]=v
    try:body,h=get(config["url"],headers,512*1024)
    except urllib.error.HTTPError as e:
        if e.code==304:return None,{k:previous[k] for k in ("etag","last_modified") if k in previous}
        raise
    ct=h.get("Content-Type","").split(";",1)[0].strip().lower()
    if ct not in ("application/rss+xml","application/atom+xml","application/xml","text/xml"):raise ValueError("Not a public XML feed")
    def clean(name):
        v=h.get(name,"")
        return v if isinstance(v,str) and len(v)<=256 and all(32<=ord(c)<=126 for c in v) else ""
    return body,{"etag":clean("ETag"),"last_modified":clean("Last-Modified")}

def retry_after(exc,now):
    v=(exc.headers or {}).get("Retry-After","")
    try:
        if re.fullmatch(r"[0-9]{1,10}",str(v)):return int(now.timestamp())+int(v)
        return int(parsedate_to_datetime(v).timestamp())
    except (ValueError,TypeError,OverflowError):return 0

def poll_rss(state,now,previous,found):
    # At most one reviewed feed each cycle; current registry is empty.
    start=int(now.timestamp());result=dict(previous)
    for name in sorted(RSS_FEEDS,key=lambda n:(result.get(n,{}).get("checked_at",0),n)):
        prior=result.get(name,{})
        config_hash=sha(json.dumps(RSS_FEEDS[name],sort_keys=True,separators=(",",":")).encode())
        if prior.get("policy_sha256")==config_hash and prior.get("blocked") is True:continue
        if prior.get("next_at",0)>start:continue
        try:
            raw,meta=rss_fetch(RSS_FEEDS[name],prior)
            if raw is not None:found.extend(rss_rows(name,raw,now))
            result[name]={**meta,"next_at":start+INTERVAL,"status":"ok"}
        except urllib.error.HTTPError as e:
            # Authorization failure stops until a reviewed configuration changes.
            delay=max(start+INTERVAL,retry_after(e,now))
            result[name]={"next_at":delay,"status":"http_"+str(e.code),"blocked":e.code in (401,403)}
        except PermissionError as e:
            result[name]={"next_at":start+INTERVAL,"status":type(e).__name__,"blocked":True}
        except (OSError,ValueError,TypeError,KeyError,ET.ParseError) as e:
            result[name]={"next_at":start+86400,"status":type(e).__name__}
        result[name].update(checked_at=start,policy_sha256=config_hash)
        break
    return result

def poll(state,run,now=None,session=None):
    if os.environ.get("OPENCODE_API_KEY"):raise RuntimeError("No Go credential permitted")
    now=now or dt.datetime.now(UTC);run=str(run)
    if not NUM.fullmatch(run):raise ValueError("Invalid run")
    start=int(now.timestamp());p=folder(state);p.mkdir(parents=True,exist_ok=True)
    old=monitor_state(state)
    if old.get("run")==run or old.get("next_at",0)>start:return []
    rows=load(state)
    if len(rows)>=MAX_LEADS:return []
    prior=ad.history(state,now)
    last=prior[-1] if prior else {}
    if last.get("reason") in ("http_403","http_429","primary_headroom") and last.get("next_at",0)>start:return []
    s=session or ad.Session(old.get("failures",0))
    reason="complete";next_at=start+INTERVAL;pause=0;failures=0;found=[]
    try:
        s.probe()
        for repo,repo_id in REPOS.items():
            meta=s.api("repos/"+repo)
            if meta.get("id")!=repo_id or meta.get("full_name")!=repo or meta.get("private") is not False or meta.get("has_issues") is not True:continue
            items=s.api("repos/"+repo+"/issues?state=all&sort=updated&direction=desc&per_page=20")
            found.extend(issue_rows(repo,items,now))
    except ad.Pause as e:
        reason=e.reason;next_at=max(next_at,e.until)
        if reason in ("http_403","http_429","primary_headroom"):
            pause=e.until;failures=min(20,old.get("failures",0)+1)
    except (OSError,ValueError,TypeError,KeyError,IndexError) as e:
        reason=type(e).__name__
    # No alternate requests after an API refusal or limit.
    rss=old.get("rss",{})
    if reason=="complete" and RSS_FEEDS:rss=poll_rss(state,now,rss,found)
    added=save(state,rows,found)
    m={"version":1,"run":run,"observed_at":iso(now),"next_at":next_at,"github_pause_until":pause,"status":reason,"failures":failures,"added":len(added),"total":len(rows),"api_meters":s.meters,"rss":rss}
    tmp=p/"monitor.tmp";tmp.write_text(json.dumps(m,sort_keys=True)+"\n");tmp.replace(p/"monitor.json")
    print("Community monitor:",reason,"new",len(added),"total",len(rows),flush=True)
    return added
def research_priority(state):
    return {r["report"] for r in load(state).values()}
def evidence(state,lid,fingerprint):
    if not HEX.fullmatch(lid) or not HEX.fullmatch(fingerprint):raise ValueError("Invalid lead proof")
    from triage import report_evidence
    row=load(state).get(lid)
    if not row:raise ValueError("Missing lead")
    report=report_evidence(state,row["report"])
    if not report or report[1]!=fingerprint:raise ValueError("Missing related research")
    context=json.dumps(row,sort_keys=True)+"\nRelated research only, NOT corroboration of the public issue:\n"+report[0]
    return context,sha(context.encode())
def queue(state,attempts):
    from triage import report_evidence
    rows=[];items=[];signals=set()
    leads=load(state)
    used={};reviewed_groups=set()
    for a in attempts.values():
        task=a.get("task",{})
        if task.get("kind")!="community_lead":continue
        e=task["evidence"];lid=e.get("lead")
        used[lid]=a
        if lid in leads:reviewed_groups.add((leads[lid]["signal"],e.get("fingerprint")))
    for lid,row in sorted(leads.items(),key=lambda kv:(kv[1]["updated_at"],kv[0]),reverse=True):
        report=report_evidence(state,row["report"])
        status="waiting_native_research"
        if lid in used:status="reviewed_or_reserved"
        elif report and (row["signal"],report[1]) in reviewed_groups:status="covered_by_related_review"
        elif report:
            status="advisory_ready"
            if row["signal"] not in signals and len(items)<6:
                items.append({"key":"community:"+lid+":"+report[1],"priority":3,"reason":"review public lead with related research; advisory only"})
                signals.add(row["signal"])
        rows.append({"id":lid,"url":row["url"],"signal":row["signal"],"agent":row["agent"],"report":row["report"],"state":status})
    return rows,items
if __name__=="__main__":poll(pathlib.Path(os.environ["STATE_DIR"]),os.environ["GITHUB_RUN_ID"])
