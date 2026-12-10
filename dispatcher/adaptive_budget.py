"""Shared adaptive Go Plus admission; reservations count attempts, not billed tokens.

Provider percent meters are authoritative for the existing hard gate, not precise token
balances. The local six-hour capacity is conservative pacing, not a provider quota.
All callers share one serialized workflow group and recheck live meters before/after
each request. Development reserves two local units (author + independent reviewer).
"""
import datetime as dt
import json
import math
import os
import re
from fractions import Fraction

WINDOWS=("rolling","weekly","monthly")
WEIGHTS={"Titan":25,"Phantom":25,"Atlas":20,"Sentinel":15,"Arcanist":15}
HOURS=6
MAX_AGE=900
# No calendar-day per-agent cap. At higher pressure pace down across the team.
BANDS=((2,16),(5,12),(8,8),(9,4),(10,2))

def utc(now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:raise ValueError("Naive budget time")
    return now.astimezone(dt.timezone.utc)

def meters(values):
    if not isinstance(values,dict) or set(values)!=set(WINDOWS):raise ValueError("Missing quota meters")
    if any(type(p) not in (int,float) or not math.isfinite(p) or not 0<=p<10 for p in values.values()):
        raise RuntimeError("Quota gate closed")
    return {w:float(values[w]) for w in WINDOWS}

def snapshot(values,run,now=None):
    if not re.fullmatch(r"[1-9][0-9]{0,19}",str(run)):raise ValueError("Invalid run")
    return {"version":1,"run":str(run),"observed_at":utc(now).isoformat(),"meters":meters(values)}

def parse_time(value):
    t=dt.datetime.fromisoformat(value)
    if t.tzinfo is None:raise ValueError("Missing timezone")
    return t.astimezone(dt.timezone.utc)

def from_env(now=None):
    """Only trusted numeric outputs of the prerequisite quota job; no credentials."""
    s=json.loads(os.environ["GO_BUDGET_SNAPSHOT"])
    if not isinstance(s,dict) or set(s)!={"version","run","observed_at","meters"} or s["version"]!=1 or s["run"]!=os.environ["GITHUB_RUN_ID"]:
        raise ValueError("Invalid quota snapshot identity")
    age=(utc(now)-parse_time(s["observed_at"])).total_seconds()
    if not 0<=age<=MAX_AGE:raise ValueError("Stale quota snapshot")
    return meters(s["meters"])

def stamp(values,now=None):
    now=utc(now)
    return {"reserved_at":now.isoformat(),"day":now.date().isoformat(),"quota_at_reservation":meters(values)}

def capacity(values):
    peak=max(meters(values).values())
    return next(n for threshold,n in BANDS if peak<threshold)

def recent(a,now):
    if "reserved_at" in a:
        t=parse_time(a["reserved_at"])
        if t>now:raise ValueError("Future reservation")
        return t>now-dt.timedelta(hours=HOURS)
    # Legacy records with date only: conservatively charge them for the recorded
    # UTC day and the overlapping part of the next six hours. Undated historical
    # pre-policy records cannot be attributed to this rolling window.
    if "day" not in a:return False
    day=dt.date.fromisoformat(a["day"])
    if day>now.date():raise ValueError("Future reservation day")
    end=dt.datetime.combine(day+dt.timedelta(days=1),dt.time(),dt.timezone.utc)
    return end>now-dt.timedelta(hours=HOURS)

def counts(state,cat=None,now=None):
    now=utc(now);cat=cat or {}
    roles={a:0 for a in WEIGHTS}
    for folder,pattern in (("audit-attempts",r"[0-9a-f]{24}"),("triage-attempts",r"T[0-9a-f]{24}"),("dev-attempts",r"A[0-9]{3}(?:R1)?"),("native-attempts",r"N[0-9a-f]{40}"),("native-author-attempts",r"N10[1-4]"),("native-agent-review-attempts",r"N10[1-4]")):
        for p in (state/"dispatcher"/folder).glob("*.json"):
            if not re.fullmatch(pattern,p.stem):continue
            if p.is_symlink() or not p.is_file() or p.stat().st_size>100000:raise ValueError("Invalid reservation file")
            a=json.loads(p.read_text())
            if not recent(a,now):continue
            if folder in ("triage-attempts","native-attempts","native-agent-review-attempts"):roles["Sentinel"]+=1
            elif folder=="native-author-attempts":
                role=a.get("agent")
                if role not in roles or role=="Sentinel":raise ValueError("Unknown native author")
                roles[role]+=1
            elif folder=="audit-attempts":
                role=a.get("task",{}).get("agent")
                if role not in roles:raise ValueError("Unknown reserved audit agent")
                roles[role]+=1
            else:
                role=a.get("agent") or cat.get(p.stem.removesuffix("R1"),{}).get("agent")
                if role not in roles:raise ValueError("Unknown reserved development agent")
                roles[role]+=1
                roles["Sentinel"]+=1
    return roles

def allocation(state,values,cat=None,now=None):
    v=meters(values);roles=counts(state,cat,now);limit=capacity(v)
    return {"version":1,"window_hours":HOURS,"meters":v,"peak_percent":max(v.values()),
            "capacity":limit,"reserved_units":sum(roles.values()),"remaining_units":max(0,limit-sum(roles.values())),
            "role_units":roles,"soft_weights":dict(WEIGHTS)}

def rank(role,allocation):
    if role not in WEIGHTS:raise ValueError("Unknown agent")
    return Fraction(allocation["role_units"][role],WEIGHTS[role])

def permits(allocation,kind):
    if kind=="development":
        return allocation["remaining_units"]>=2 and allocation["peak_percent"]<8
    if kind=="audit":
        # At high pressure preserve a slot for independent review.
        return allocation["remaining_units"]>=(2 if allocation["peak_percent"]>=8 else 1)
    if kind=="triage":return allocation["remaining_units"]>=1
    raise ValueError("Unknown allocation kind")

def preflight(values,kind):
    v=meters(values)
    if kind=="development" and max(v.values())>=8:raise RuntimeError("Development review headroom exhausted")
    return v
