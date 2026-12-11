"""Isolated engineering-only cache profiles. No remote storage or inference."""
import json
import os
import pathlib
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import cache_build as old
import cache_benchmark as benchmark

ROOT=old.ROOT
GIB=1024**3
SSL_LIMIT=512*1024**2
SERVER_LIMIT=4*GIB
HEADROOM=2*GIB
PER_JOB=3*GIB
DISK_RESERVE=20*GIB
NAMES=benchmark.NAMES
LOGS=benchmark.LOGS+("compile-resource.log","compile-memory.json","openssl-resource.log","openssl-memory.json")
COUNTERS=("direct_cache_hit","preprocessed_cache_hit","cache_miss")
CONFIG="""compiler_check = content
direct_mode = false
hash_dir = true
hard_link = false
file_clone = false
compression = true
sloppiness =
remote_storage =
remote_only = false
"""

def admit(env=None):
    e=os.environ if env is None else env
    if not old.trusted_fast(e) or e.get("FAST_REQUEST")!="true" or e.get("AGENT_REQUEST")=="true":
        raise ValueError("Engineering optimization requires first-attempt manual main non-agent build")
    if e.get("CACHE_BENCHMARK")=="true" and e.get("DISABLE_PCH_REQUEST")=="true":
        raise ValueError("Four-pass benchmark starts with PCH on")

def root():
    return pathlib.Path(os.environ["RUNNER_TEMP"])/"demoncore-local-profiles"

def available_memory():
    info=pathlib.Path("/proc/meminfo").read_text()
    m=re.search(r"(?m)^MemAvailable:\s+(\d+) kB$",info)
    if not m:raise ValueError("Cannot determine available memory")
    available=int(m[1])*1024
    # cgroup v2 may impose a tighter limit than the host.
    for cgroup in cgroups():
        maximum=cgroup/"memory.max";current=cgroup/"memory.current"
        if maximum.exists() != current.exists():raise ValueError("Incomplete memory limit")
        if maximum.exists():
            limit=maximum.read_text().strip()
            if limit!="max":available=min(available,max(0,int(limit)-int(current.read_text())))
    return available

def cgroups():
    # Include the process's actual cgroup v2 and visible ancestors.
    base=pathlib.Path("/sys/fs/cgroup")
    rows=[line[3:] for line in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
    if len(rows)>1:raise ValueError("Ambiguous cgroup")
    rel=pathlib.PurePosixPath(rows[0] if rows else "/")
    if ".." in rel.parts:raise ValueError("Unexpected cgroup path")
    path=base.joinpath(*rel.parts[1:])
    if not path.is_dir():raise ValueError("Unavailable process cgroup")
    return [path,*[parent for parent in path.parents if parent==base or base in parent.parents]]

def available_cpu():
    cpus=len(os.sched_getaffinity(0))
    for group in cgroups():
        limit=group/"cpu.max"
        if limit.is_file():
            quota,period=limit.read_text().split()
            if quota!="max":cpus=min(cpus,max(1,int(quota)//int(period)))
    return cpus

def jobs_for(cpu,available):
    if type(cpu) is not int or cpu<1 or type(available) is not int or available<HEADROOM+PER_JOB:
        raise ValueError("Insufficient confirmed memory for engineering compile")
    return min(4,cpu,(available-HEADROOM)//PER_JOB)

def config_text(limit):
    return CONFIG+"max_size = "+str(limit)+"\n"

def create_cache(path,limit):
    path.mkdir(mode=0o700,parents=False,exist_ok=False)
    conf=path.parent/(path.name+".conf")
    with conf.open("x") as f:f.write(config_text(limit))
    conf.chmod(0o600)
    return path,conf

def env_for(path,conf,base=None):
    env=dict(os.environ if base is None else base)
    for k in tuple(env):
        if k.startswith("CCACHE_"):del env[k]
    env.update(CCACHE_DIR=str(path),CCACHE_CONFIGPATH=str(conf))
    return env

def run_cache(path,conf,*args):
    return subprocess.check_output(["ccache",*args],env=env_for(path,conf),text=True,timeout=120)

def pair(kind):
    if kind=="openssl":name="openssl"
    elif kind=="server":
        mode=os.environ["DEMONCORE_PCH"]
        if mode not in ("ON","OFF"):raise ValueError("Unknown PCH mode")
        name="server-"+mode.lower()
    else:raise ValueError("Unknown cache kind")
    return root()/name,root()/(name+".conf")

def stats(kind):
    p,c=pair(kind)
    raw=run_cache(p,c,"--print-stats")
    result={k:int(v) for k,v in (line.split() for line in raw.splitlines() if len(line.split())==2 and line.split()[1].isdigit())}
    benchmark.cache_counters(result)
    return result

def inventory(path):
    if path.is_symlink() or not path.is_dir():raise ValueError("Unsafe local cache path")
    total=0;files=0;objects=0
    for p in path.rglob("*"):
        st=p.lstat()
        if stat.S_ISLNK(st.st_mode) or not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)):
            raise ValueError("Unexpected local cache entry")
        if stat.S_ISREG(st.st_mode):
            total+=st.st_size;files+=1
            if p.name not in ("stats","CACHEDIR.TAG"):objects+=1
        if files>500000:raise ValueError("Cache inventory too large")
    return {"bytes":total,"files":files,"objects":objects}

def snapshot(kind):
    p,_=pair(kind)
    return {"stats":stats(kind),"inventory":inventory(p)}

def zero(kind):
    p,c=pair(kind);run_cache(p,c,"--zero-stats")

def check_disk():
    free=shutil.disk_usage(root()).free
    if free<DISK_RESERVE:raise ValueError("Insufficient free disk reserve for engineering build")
    return free

def prepare():
    admit()
    if any(k.startswith("CCACHE_") for k in os.environ):raise ValueError("Unexpected inherited ccache environment")
    r=root();r.mkdir(mode=0o700,exist_ok=False);(r/"downloads").mkdir()
    ssl,sc=create_cache(r/"openssl",SSL_LIMIT)
    mode="OFF" if os.environ.get("DISABLE_PCH_REQUEST")=="true" else "ON"
    srv,cc=create_cache(r/("server-"+mode.lower()),SERVER_LIMIT)
    memory=available_memory();cpu=available_cpu();jobs=jobs_for(cpu,memory)
    check_disk()
    with open(os.environ["GITHUB_ENV"],"a") as f:
        for k,v in {"DEMONCORE_FAST_CACHE":"1","DEMONCORE_JOBS":jobs,"DEMONCORE_PCH":mode,
                    "CCACHE_DIR":srv,"CCACHE_CONFIGPATH":cc,"DEMONCORE_SSL_CACHE":ssl,"DEMONCORE_SSL_CONFIG":sc}.items():
            f.write(f"{k}={v}\n")
    pathlib.Path("logs/cache-resources.json").write_text(json.dumps({"jobs":jobs,"cpu":cpu,"available_bytes":memory,
        "headroom_bytes":HEADROOM,"per_job_bytes":PER_JOB,"free_disk_bytes":check_disk(),"ssl_limit":SSL_LIMIT,"server_limit":SERVER_LIMIT},indent=2))

def check():
    admit()
    if os.environ.get("DEMONCORE_FAST_CACHE")!="1":raise ValueError("Missing engineering mode")
    # Keep fixed concurrency for a fair comparison; stop if capacity falls,
    # never silently change jobs mid-benchmark or increase above four.
    jobs=int(os.environ["DEMONCORE_JOBS"])
    if not 1<=jobs<=jobs_for(available_cpu(),available_memory()):
        raise ValueError("Memory headroom no longer sufficient for selected jobs")
    check_disk()
    for kind,limit in (("openssl",SSL_LIMIT),("server",SERVER_LIMIT)):
        p,c=pair(kind)
        if p.is_symlink() or c.is_symlink() or c.read_text()!=config_text(limit):
            raise ValueError("Local cache configuration changed")
        for key,expected in (("remote_storage",""),("remote_only","false"),("direct_mode","false"),("sloppiness",""),("compiler_check","content")):
            if run_cache(p,c,"--get-config",key).strip()!=expected:raise ValueError("Unexpected effective ccache setting "+key)
    # Verify the actual compiler environment, not only the sanitized test subprocess.
    allowed={"CCACHE_DIR","CCACHE_CONFIGPATH"}
    if any(k.startswith("CCACHE_") and k not in allowed for k in os.environ):
        raise ValueError("Unexpected compiler-cache environment override")
    actual=(os.environ.get("CCACHE_DIR"),os.environ.get("CCACHE_CONFIGPATH"))
    if actual not in [tuple(str(x) for x in pair(k)) for k in ("openssl","server")]:
        raise ValueError("Unexpected compiler-cache path")
    # This is admission headroom, not a hard per-process memory cap.

def low_memory_streak(streak,available):
    return streak+1 if available<GIB else 0

def terminate(process):
    if process.poll() is not None:return
    try:os.killpg(process.pid,signal.SIGTERM)
    except ProcessLookupError:return
    try:process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        try:os.killpg(process.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        process.wait(timeout=10)

def guarded_build(kind):
    check()
    jobs=int(os.environ["DEMONCORE_JOBS"])
    if kind=="server":
        args=["cmake","--build","build","--parallel",str(jobs)];prefix="compile"
    elif kind=="openssl":
        args=["make","-j"+str(jobs)];prefix="openssl"
    else:raise ValueError("Unexpected guarded build kind")
    # Only the engineering compiler process group is affected. No CI cancellation,
    # no unrelated processes and no automatic retry.
    logs=ROOT/"logs"
    process=subprocess.Popen(["/usr/bin/time","-v","-o",str(logs/(prefix+"-resource.log")),*args],
                             start_new_session=True)
    samples=0;minimum=None;streak=0;reason="completed"
    try:
        while process.poll() is None:
            available=available_memory();samples+=1
            minimum=available if minimum is None else min(minimum,available)
            streak=low_memory_streak(streak,available)
            if streak>=3:
                reason="memory_floor";terminate(process)
                raise RuntimeError("Engineering compiler stopped after sustained low memory")
            time.sleep(2)
        if process.returncode:
            reason="compiler_failure"
            raise subprocess.CalledProcessError(process.returncode,args)
    except BaseException:
        if reason=="completed":reason="monitor_failure"
        terminate(process)
        raise
    finally:
        (logs/(prefix+"-memory.json")).write_text(json.dumps({"samples":samples,
            "min_available_bytes":minimum,"jobs":jobs,"stop_reason":reason,
            "floor_bytes":GIB,"sample_interval_seconds":2,"consecutive_low_samples":3},indent=2))

def stamp():
    return root()/"benchmark-state.json"

def start():
    check()
    if os.environ["DEMONCORE_PCH"]!="ON":raise ValueError("Benchmark must start with PCH on")
    for kind in ("openssl","server"):
        s=snapshot(kind)
        if s["inventory"]["objects"] or any(benchmark.cache_counters(s["stats"]).values()):
            raise ValueError("Benchmark cache not empty")
    if any((root()/"downloads").iterdir()):raise ValueError("Benchmark archive not empty")
    stamp().write_text(json.dumps({"controller":os.environ["GITHUB_SHA"],"jobs":int(os.environ["DEMONCORE_JOBS"]),"steps":{},"counters":{}}))

def stage_kind(index):
    return "openssl" if index==0 else "server"

def tick(index,phase):
    admit()
    if os.environ.get("CACHE_BENCHMARK")!="true":raise ValueError("Unexpected benchmark tick")
    index=int(index);name=NAMES[index]
    if phase not in ("start","end"):raise ValueError("Invalid benchmark phase")
    data=json.loads(stamp().read_text());marks=data["steps"].setdefault(name,{})
    if phase in marks or (phase=="end" and "start" not in marks):raise ValueError("Invalid timing sequence")
    marks[phase]=time.monotonic()
    data["counters"].setdefault(name,{})[phase]=snapshot(stage_kind(index))
    stamp().write_text(json.dumps(data))

def delta(before,after):
    a=before["stats"];b=after["stats"]
    result=benchmark.stage_delta(a,b)
    # Report bypasses, not only hit rate among cacheable calls.
    extra={}
    for key in sorted(set(a)&set(b)):
        if key in COUNTERS or key in ("cache_size_kibibyte","files_in_cache","stats_zeroed_timestamp","stats_updated_timestamp"):continue
        if b[key]>=a[key] and b[key]!=a[key]:extra[key]=b[key]-a[key]
    result.update(other_counter_deltas=extra,cache_bytes=after["inventory"]["bytes"],cache_files=after["inventory"]["files"])
    return result

def record(stages,identity):
    logs=ROOT/"logs"
    return {"seconds":round(sum(v["seconds"] for v in stages.values()),3),"stages":stages,
            "source_identity":benchmark.verify_identity(identity),"binaries":benchmark.binary_hashes((logs/"binaries.log").read_text()),
            "compiler_resources":(logs/"compile-resource.log").read_text(),
            "openssl_resources":(logs/"openssl-resource.log").read_text(),
            "memory_samples":{k:json.loads((logs/(k+"-memory.json")).read_text()) for k in ("compile","openssl")}}

def save_logs(label):
    logs=ROOT/"logs";dest=logs/("profile-"+label);dest.mkdir(exist_ok=False)
    for name in LOGS:
        src=logs/name
        if not src.is_file():raise ValueError("Missing benchmark log "+name)
        shutil.copyfile(src,dest/name);src.unlink()

def clean():
    if pathlib.Path(os.environ["GITHUB_WORKSPACE"]).resolve()!=ROOT:raise ValueError("Workspace mismatch")
    for name in ("build","install"):benchmark.safe_remove(ROOT/name,ROOT,name)
    temp=pathlib.Path(os.environ["RUNNER_TEMP"])
    for name in ("demoncore-openssl","openssl-3.5.10"):benchmark.safe_remove(temp/name,temp,name)

def repeat(label,commands,identity):
    clean()
    for kind in ("openssl","server"):zero(kind)
    stages={}
    env={**os.environ,"CACHE_BENCHMARK":"false","GITHUB_ENV":str(root()/"benchmark-env"),
         "DEMONCORE_OPENSSL":str(pathlib.Path(os.environ["RUNNER_TEMP"])/"demoncore-openssl"),
         "LD_LIBRARY_PATH":str(pathlib.Path(os.environ["RUNNER_TEMP"])/"demoncore-openssl/lib")}
    # Keep trusted manual benchmark admission for child checks even while
    # disabling timing hooks. A disabled-PCH request is not used for the pair.
    for i,name in enumerate(NAMES):
        check()
        before=snapshot(stage_kind(i));begin=time.monotonic()
        subprocess.run(["bash","-e","-o","pipefail","-c",commands[name]],cwd=ROOT,env=env,check=True)
        stages[name]={"seconds":round(time.monotonic()-begin,3),**delta(before,snapshot(stage_kind(i)))}
    result=record(stages,identity);save_logs(label)
    return result

def switch_off():
    # Keep SSL isolated; start a fresh C++ cache for the no-PCH cold pass.
    p,c=pair("server")
    benchmark.safe_remove(p,root(),"server-on")
    p,c=create_cache(root()/"server-off",SERVER_LIMIT)
    os.environ.update(DEMONCORE_PCH="OFF",CCACHE_DIR=str(p),CCACHE_CONFIGPATH=str(c))
    # Clear SSL objects too, so both profile cold passes have empty caches.
    p,c=pair("openssl");benchmark.safe_remove(p,root(),"openssl")
    p.mkdir(mode=0o700)
    # Archive reuse is measured separately; reset it for matched cold runs.
    downloads=root()/"downloads"
    benchmark.safe_remove(downloads,root(),"downloads");downloads.mkdir()

def compare():
    check()
    data=json.loads(stamp().read_text())
    if data["controller"]!=os.environ["GITHUB_SHA"] or data["jobs"]!=int(os.environ["DEMONCORE_JOBS"]):
        raise ValueError("Benchmark controller or jobs changed")
    identity=benchmark.identity()
    times=benchmark.matched_steps(data)
    if set(data["counters"])!=set(NAMES):raise ValueError("Incomplete first-pass counters")
    stages={n:{"seconds":times[n],**delta(data["counters"][n]["start"],data["counters"][n]["end"])} for n in NAMES}
    results={"pch_on_cold":record(stages,identity)}
    def progress():
        (ROOT/"logs/cache-profile-partial.json").write_text(json.dumps({"complete":False,"jobs":data["jobs"],"profiles":results},indent=2))
    save_logs("pch-on-cold");progress()
    commands=benchmark.extract_steps((ROOT/".github/workflows/demoncore-native.yml").read_text())
    results["pch_on_warm"]=repeat("pch-on-warm",commands,identity);progress()
    switch_off()
    results["pch_off_cold"]=repeat("pch-off-cold",commands,identity);progress()
    results["pch_off_warm"]=repeat("pch-off-warm",commands,identity);progress()
    report={"complete":True,"scope":"engineering only; no independent approval","jobs":data["jobs"],"profiles":results,
            "pch_on_speedup":round(results["pch_on_cold"]["seconds"]/results["pch_on_warm"]["seconds"],3),
            "pch_off_speedup":round(results["pch_off_cold"]["seconds"]/results["pch_off_warm"]["seconds"],3),
            "warm_binary_hashes_equal":{m:results[m+"_cold"]["binaries"]==results[m+"_warm"]["binaries"] for m in ("pch_on","pch_off")},
            "note":"Matched stages only; no live realm, no redistribution; RSS is process-family maximum, not aggregate hard cap."}
    (ROOT/"logs/cache-profile-report.json").write_text(json.dumps(report,indent=2))
    (ROOT/"logs/cache-profile-partial.json").unlink()
    print(json.dumps(report,indent=2))

def summary():
    # A comparison switches its subprocess to OFF; the next workflow step
    # still has the original GITHUB_ENV. Use the actual surviving profile.
    if not (root()/"server-on").is_dir() and (root()/"server-off").is_dir():
        os.environ["DEMONCORE_PCH"]="OFF"
    report={k:snapshot(k) for k in ("openssl","server")}
    (ROOT/"logs/cache-local-summary.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))

if __name__=="__main__":
    {"admit":admit,"prepare":prepare,"check":check,"start":start,"tick":lambda:tick(*sys.argv[2:]),"compare":compare,"summary":summary,"guarded":lambda:guarded_build(sys.argv[2])}[sys.argv[1]]()
