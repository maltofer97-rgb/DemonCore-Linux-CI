"""Adaptive, public, read-only discovery. No model calls, credentials or calendar-day caps."""
import datetime as dt
import json
import math
import os
import pathlib
import re
import time
import urllib.error
import urllib.request
import discovery as d
import adaptive_budget as budget

MAX_CALLS=12
MAX_SECONDS=85
MARGIN={"core":5,"search":1}
MAX_PENDING=16
MAX_NEW=4

class Pause(Exception):
    def __init__(self,reason,until):
        super().__init__(reason)
        self.reason=reason;self.until=int(until)

def integer(v):
    if type(v) is int and v>=0:return v
    if isinstance(v,str) and re.fullmatch(r"[0-9]{1,15}",v):return int(v)
    return None

def fetch(url,limit,timeout):
    if not url.startswith(("https://api.github.com/","https://raw.githubusercontent.com/")):raise ValueError("Invalid host")
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    req=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"DemonCore-public-discovery/3"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=timeout) as res:
        raw=res.read(limit+1);headers=res.headers
    if len(raw)>limit:raise ValueError("Oversized public response")
    return raw,headers

class Session:
    def __init__(self,failures=0,request=fetch,clock=time.time,monotonic=time.monotonic):
        self.failures=failures;self.request=request;self.clock=clock;self.monotonic=monotonic
        self.started=monotonic();self.calls=0;self.meters={}
    def observe(self,headers,resource):
        if resource not in MARGIN:return
        left=integer(headers.get("x-ratelimit-remaining"));reset=integer(headers.get("x-ratelimit-reset"))
        if headers.get("x-ratelimit-resource")==resource and left is not None and reset is not None:
            self.meters[resource]={"remaining":left,"reset":reset}
        else:
            self.meters[resource]["remaining"]=max(0,self.meters[resource]["remaining"]-1)
    def get(self,url,limit,resource=None):
        now=self.clock()
        if self.calls>=MAX_CALLS or self.monotonic()-self.started>=MAX_SECONDS:raise Pause("cycle_bound",now+60)
        if resource:
            m=self.meters.get(resource)
            if not m:raise Pause("missing_meter",now+300)
            if m["remaining"]<=MARGIN[resource]:raise Pause("primary_headroom",max(now+60,m["reset"]))
        self.calls+=1
        timeout=min(8,max(1,int(MAX_SECONDS-(self.monotonic()-self.started))))
        try:raw,h=self.request(url,limit,timeout)
        except urllib.error.HTTPError as e:
            h=e.headers or {}
            if e.code in (403,429):
                delay=max(60,min(86400,60*2**min(self.failures,10)),integer(h.get("retry-after")) or 0)
                until=now+delay
                if integer(h.get("x-ratelimit-remaining"))==0:until=max(until,integer(h.get("x-ratelimit-reset")) or 0)
                raise Pause("http_"+str(e.code),until) from None
            self.observe(h,resource)
            raise
        self.observe(h,resource)
        return raw
    def probe(self):
        data=json.loads(self.get("https://api.github.com/rate_limit",100000))
        for resource in MARGIN:
            r=data["resources"][resource]
            left=integer(r["remaining"]);reset=integer(r["reset"]);limit=integer(r["limit"])
            if left is None or reset is None or limit is None or not 0<=left<=limit or not limit:raise ValueError("Invalid API meter")
            self.meters[resource]={"remaining":left,"reset":reset}
    def api(self,path):
        if not isinstance(path,str) or not path.startswith(("search/repositories?","repos/")) or any(c in path for c in "\r\n#"):raise ValueError("Invalid API path")
        return json.loads(self.get("https://api.github.com/"+path,3000000,"search" if path.startswith("search/") else "core"))
    def raw(self,repo,path,ref,sha):
        if not d.safe_repo(repo) or not d.safe_path(path) or not d.HEX.fullmatch(ref) or not d.HEX.fullmatch(sha):raise ValueError("Invalid raw pin")
        import base64
        raw=self.get("https://raw.githubusercontent.com/"+repo+"/"+ref+"/"+path,d.MAX_BYTES)
        data={"path":path,"size":len(raw),"sha":sha,"encoding":"base64","content":base64.b64encode(raw).decode()}
        d.decode(data)
        return data

def read(p):
    if not p.is_file() or p.is_symlink() or not 0<p.stat().st_size<=100000:raise ValueError("Invalid discovery state")
    return json.loads(p.read_bytes())

def history(state,now):
    rows=[]
    for p in (state/"dispatcher/discovered-research").glob("scan-*.json"):
        a=read(p)
        if not re.fullmatch(r"[1-9][0-9]{0,19}",p.stem[5:]) or a.get("run")!=p.stem[5:] or a.get("version")!=3 or type(a.get("started")) is not int or a["started"]>int(now.timestamp()):raise ValueError("Invalid scan identity")
        rows.append(a)
    return sorted(rows,key=lambda a:(a["started"],int(a["run"])))

def metrics(state,rows,now):
    from triage import verified_report
    terminal=set();reserved=set();success=set()
    cutoff=now-dt.timedelta(hours=72)
    for p in (state/"dispatcher/audit-attempts").glob("*.json"):
        if not re.fullmatch(r"[0-9a-f]{24}",p.stem):continue
        a=read(p);rid=a.get("task",{}).get("id","")
        if not re.fullmatch(r"DC-D[0-9]{2}",rid):continue
        reserved.add(rid)
        mf=state/"dispatcher/results"/p.stem/"manifest.json"
        if not mf.exists():continue
        m=read(mf)
        if m.get("batch")!=p.stem:raise ValueError("Manifest identity mismatch")
        if len(m.get("results",[]))!=1 or m["results"][0].get("id")!=rid:continue
        row=m["results"][0]
        if row.get("status") in ("stopped","review_required"):terminal.add(rid)
        try:
            t=dt.datetime.fromisoformat(a["reserved_at"]) if "reserved_at" in a else dt.datetime.combine(dt.date.fromisoformat(a["day"]),dt.time(),dt.timezone.utc)
            if not cutoff<=t<=now or m.get("complete") is not True:continue
            if row.get("agent")!=a["task"].get("agent") or row.get("sources")!=a.get("entries"):continue
            report=mf.parent/(rid+".md")
            if not report.is_file() or report.is_symlink() or not 0<report.stat().st_size<=100000:continue
            if verified_report(row,report.read_bytes()):success.add(rid)
        except (ValueError,TypeError,KeyError,OSError):continue
    return len(success),[row for rid,row in rows.items() if rid not in terminal],reserved

def admission(successes,pending,static_pending,allocation):
    target=min(MAX_PENDING,max(2,2+math.ceil(successes*2/3)-min(6,static_pending)))
    available=allocation["remaining_units"]
    if allocation["peak_percent"]>=8 or available<=1:return target,0
    return target,min(MAX_NEW,max(0,target-pending),max(0,available-1))

def replenish(state,excluded,allocation,static_pending,run,now=None,session=None):
    if os.environ.get("OPENCODE_API_KEY"):raise RuntimeError("Discovery must not receive Go credential")
    now=budget.utc(now);run=str(run)
    if not re.fullmatch(r"[1-9][0-9]{0,19}",run):raise ValueError("Invalid run")
    import public_leads
    if public_leads.github_pause(state,now):
        print("Discovery waiting for community monitor GitHub backoff",flush=True);return []
    folder=state/"dispatcher/discovered-research";folder.mkdir(parents=True,exist_ok=True)
    marker=folder/("scan-"+run+".json")
    if marker.exists():return []
    prior=history(state,now)
    if prior and (prior[-1].get("state")=="reserved" or prior[-1].get("next_at",0)>now.timestamp()):
        # Ambiguous interrupted scan cools down, never repeats same identity.
        if prior[-1].get("state")!="reserved" or now.timestamp()-prior[-1]["started"]<900:return []
    rows=d.load(state)
    successes,pending,_=metrics(state,rows,now)
    target,allowance=admission(successes,len(pending),static_pending,allocation)
    slots=[f"DC-D{i:02d}" for i in range(20,100) if d.ID.fullmatch(f"DC-D{i:02d}") and f"DC-D{i:02d}" not in rows]
    if not allowance or not slots:
        print("Discovery paused: queue/Go capacity",len(pending),target,flush=True)
        return []
    last=prior[-1] if prior else {}
    failures=last.get("failures",0)
    if type(failures) is not int or not 0<=failures<=20:raise ValueError("Invalid failure count")
    session=session or Session(failures)
    start=int(now.timestamp())
    seq=len(prior)
    record={"version":3,"run":run,"started":start,"state":"reserved","target":target,"pending":len(pending),"verified_72h":successes,"static_pending":static_pending,"allowance":allowance}
    with marker.open("x") as f:json.dump(record,f,sort_keys=True)
    added=[];reason="complete";next_at=start+60
    topics=list(d.TOPICS)
    def add(topic,kind,sources,hint):
        desc=d.validate({"version":1,"id":slots.pop(0),"topic":topic,"kind":kind,"sources":sources,"license_hint":hint})
        if any(d.key(desc)==d.key(old) for old in rows.values()):raise ValueError("Duplicate descriptor")
        with (folder/(desc["id"]+".json")).open("x") as f:json.dump(desc,f,sort_keys=True)
        rows[desc["id"]]=desc;added.append(desc["id"])
    try:
        session.probe()
        # Prefer least-loaded topic; rotate ties and file slots across scans.
        for topic in sorted(topics,key=lambda t:(sum(x["topic"]==t for x in pending),(topics.index(t)-seq)%len(topics))):
            if len(added)>=allowance or not slots:break
            n=d.native_window(topic,seq//len(topics)+seq,rows,session.api,excluded,session.raw)
            if n is None:continue
            add(topic,"native",[n],"NOASSERTION")
            if len(added)>=allowance or not slots:break
            donor=d.donor_window(topic,rows,session.api,session.raw)
            if donor:
                s,hint=donor
                add(topic,"donor",[n,s],hint)
        failures=0
        if not added:next_at=start+900;reason="no_new_sources"
    except Pause as e:
        reason=e.reason;next_at=e.until
        if reason in ("http_403","http_429"):failures=min(20,failures+1)
    except (OSError,ValueError,TypeError,KeyError,IndexError) as e:
        reason=type(e).__name__;next_at=start+900;failures=min(20,failures+1)
    record.update(state="recorded",added=added,reason=reason,next_at=next_at,failures=failures,calls=session.calls,api_meters=session.meters)
    marker.write_text(json.dumps(record,sort_keys=True)+"\n")
    print("Adaptive discovery:",reason,"added",len(added),"target",target,"calls",session.calls,flush=True)
    return added
