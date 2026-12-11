"""Local same-run cold/warm engineering benchmark. Never used as independent review evidence."""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import cache_build as cache

ROOT=cache.ROOT
NAMES=("Build isolated OpenSSL 3.5 LTS","Configure Linux Release with Playerbots",
       "Compile both servers","Install and verify binaries")
LOGS=("openssl.log","configure.log","compile.log","install.log","cmake-selected.txt",
      "binaries.log","binary-smoke.log","module-config.log","native-build-evidence.json")

def admit():
    if not cache.trusted_fast(os.environ) or os.environ.get("FAST_REQUEST")!="true" or os.environ.get("AGENT_REQUEST")=="true":
        raise ValueError("Benchmark requires trusted manual non-agent main fast build")

def stats():
    raw=subprocess.check_output(["ccache","--print-stats"],text=True,timeout=60)
    return {k:int(v) for k,v in (line.split() for line in raw.splitlines() if len(line.split())==2 and line.split()[1].isdigit())}

def stamp_path():return pathlib.Path(os.environ["RUNNER_TEMP"])/"demoncore-benchmark.json"

def identity():
    return hashlib.sha256((ROOT/"logs/source-identity.json").read_bytes()).hexdigest()

def verify_identity(expected):
    # Recompute from the actual source tree, not the previously saved JSON.
    logs=ROOT/"logs"
    fresh=logs/"benchmark-source-identity.json"
    subprocess.run([sys.executable,str(ROOT/"native/verify_native_build.py"),"sources",str(ROOT/"core")],
                   cwd=ROOT,check=True,timeout=60)
    subprocess.run([sys.executable,str(ROOT/"native/source_identity.py"),str(ROOT/"core"),str(fresh)],
                   cwd=ROOT,check=True,timeout=120)
    value=hashlib.sha256(fresh.read_bytes()).hexdigest()
    if value!=expected or identity()!=expected:
        raise ValueError("Recomputed source identity changed")
    return value

def cache_counters(raw):
    keys=("direct_cache_hit","preprocessed_cache_hit","cache_miss")
    if any(type(raw.get(k)) is not int or raw[k]<0 for k in keys):
        raise ValueError("Missing or invalid ccache counters")
    return {k:raw[k] for k in keys}

def stage_delta(before,after):
    a=cache_counters(before);b=cache_counters(after)
    if any(b[k]<a[k] for k in a):raise ValueError("ccache counters went backwards")
    hits=b["direct_cache_hit"]-a["direct_cache_hit"]+b["preprocessed_cache_hit"]-a["preprocessed_cache_hit"]
    misses=b["cache_miss"]-a["cache_miss"]
    return {"hits":hits,"misses":misses,"hit_rate":round(hits/(hits+misses),4) if hits+misses else None}

def phase_stats(record):
    rows=record["counters"]
    if set(rows)!=set(NAMES):raise ValueError("Missing cold-stage cache stats")
    return {n:stage_delta(rows[n]["start"],rows[n]["end"]) for n in NAMES}

def start():
    if not cache.trusted_fast(os.environ) or os.environ.get("DEMONCORE_FAST_CACHE")!="1":
        raise ValueError("Unexpected benchmark context")
    root,_=cache.cache_paths(pathlib.Path(os.environ["RUNNER_TEMP"]))
    if any((root/"downloads").iterdir()) or any(cache_counters(stats()).values()):
        raise ValueError("Expected empty cache, not remote restored data")
    # Stats alone can be zeroed on a populated cache. Check the disk inventory too.
    if any(p.is_file() and p.name not in ("stats","CACHEDIR.TAG") for p in (root/"objects").rglob("*")):
        raise ValueError("Expected fresh local cache inventory")
    # Start before the ordinary OpenSSL step. No remote restore/save in this mode.
    stamp_path().write_text(json.dumps({"start":time.monotonic(),"controller":os.environ["GITHUB_SHA"]}))

def tick(index,phase):
    if not cache.trusted_fast(os.environ) or os.environ.get("CACHE_BENCHMARK")!="true":raise ValueError("Invalid benchmark timing")
    name=NAMES[int(index)]
    if phase not in ("start","end"):raise ValueError("Invalid phase")
    path=stamp_path();data=json.loads(path.read_text())
    marks=data.setdefault("steps",{}).setdefault(name,{})
    if phase in marks or (phase=="end" and "start" not in marks):raise ValueError("Invalid timing sequence")
    marks[phase]=time.monotonic()
    data.setdefault("counters",{}).setdefault(name,{})[phase]=cache_counters(stats())
    path.write_text(json.dumps(data))

def matched_steps(record):
    rows=record["steps"]
    if set(rows)!=set(NAMES):raise ValueError("Incomplete cold timing")
    result={}
    for name in NAMES:
        marks=rows[name]
        if set(marks)!={"start","end"} or not 0<marks["end"]-marks["start"]<=18000:raise ValueError("Invalid stage duration")
        result[name]=round(marks["end"]-marks["start"],3)
    return result

def extract_steps(source):
    # The canonical workflow is trusted main source, not PR or model content.
    # Require exactly the four fixed shell blocks; stop on layout change.
    result={}
    lines=source.splitlines()
    for name in NAMES:
        matches=[i for i,line in enumerate(lines) if line=="      - name: "+name]
        if len(matches)!=1:raise ValueError("Missing canonical step: "+name)
        i=matches[0]+1
        end=next((j for j in range(i,len(lines)) if lines[j].startswith("      - name: ")),len(lines))
        section=lines[i:end]
        if section.count("        run: |")!=1 or "        shell: bash" not in section:
            raise ValueError("Unexpected canonical shell step")
        pos=section.index("        run: |")+1
        body=[]
        for line in section[pos:]:
            if line and not line.startswith("          "):raise ValueError("Unexpected indentation")
            body.append(line[10:] if line else "")
        result[name]="\n".join(body)+"\n"
    return result

def safe_remove(path,parent,name):
    if path!=parent/name or path.is_symlink():raise ValueError("Unsafe benchmark cleanup")
    if path.exists():
        if not path.is_dir():raise ValueError("Unexpected cleanup target")
        shutil.rmtree(path)

def binary_hashes(log):
    result={}
    for line in log.splitlines():
        bits=line.split()
        if len(bits)==2 and len(bits[0])==64 and pathlib.Path(bits[1]).name in ("worldserver","bnetserver"):
            result[pathlib.Path(bits[1]).name]=bits[0]
    if set(result)!={"worldserver","bnetserver"}:raise ValueError("Missing binary hashes")
    return result

def compare():
    if not cache.trusted_fast(os.environ) or os.environ.get("DEMONCORE_FAST_CACHE")!="1":raise ValueError("Invalid benchmark context")
    record=json.loads(stamp_path().read_text())
    if record["controller"]!=os.environ["GITHUB_SHA"]:raise ValueError("Controller changed")
    logs=ROOT/"logs"
    cold={"elapsed_seconds":round(time.monotonic()-record["start"],3),"stats":stats(),
          "source_identity_sha256":identity(),"binaries":binary_hashes((logs/"binaries.log").read_text()),
          "steps_seconds":matched_steps(record),"stage_cache":phase_stats(record)}
    verify_identity(cold["source_identity_sha256"])
    saved=logs/"benchmark-cold";saved.mkdir(exist_ok=False)
    for name in LOGS:
        if not (logs/name).is_file():raise ValueError("Missing cold evidence "+name)
        shutil.copyfile(logs/name,saved/name)
        (logs/name).unlink()
    temp=pathlib.Path(os.environ["RUNNER_TEMP"])
    if pathlib.Path(os.environ["GITHUB_WORKSPACE"]).resolve()!=ROOT:raise ValueError("Workspace mismatch")
    for name in ("build","install"):safe_remove(ROOT/name,ROOT,name)
    for name in ("demoncore-openssl","openssl-3.5.10"):safe_remove(temp/name,temp,name)
    subprocess.check_call(["ccache","--zero-stats"],timeout=60)
    # Reuse the exact canonical shell commands, rebuilding and reinstalling SSL
    # and both servers; no retained build tree, SSL installation or final executable.
    commands=extract_steps((ROOT/".github/workflows/demoncore-native.yml").read_text())
    env={**os.environ,"CACHE_BENCHMARK":"false","GITHUB_ENV":str(temp/"benchmark-env"),
         "DEMONCORE_OPENSSL":str(temp/"demoncore-openssl"),
         "LD_LIBRARY_PATH":str(temp/"demoncore-openssl/lib")}
    begin=time.monotonic()
    durations={};warm_cache={}
    for name in NAMES:
        before=cache_counters(stats())
        t=time.monotonic()
        subprocess.run(["bash","-e","-o","pipefail","-c",commands[name]],cwd=ROOT,env=env,check=True)
        durations[name]=round(time.monotonic()-t,3)
        warm_cache[name]=stage_delta(before,stats())
    warm={"elapsed_seconds":round(time.monotonic()-begin,3),"stats":stats(),
          "source_identity_sha256":verify_identity(cold["source_identity_sha256"]),
          "binaries":binary_hashes((logs/"binaries.log").read_text()),
          "steps_seconds":durations,"stage_cache":warm_cache}
    cold_matched=sum(cold["steps_seconds"].values());warm_matched=sum(warm["steps_seconds"].values())
    data={"matched_cold_seconds":round(cold_matched,3),"matched_warm_seconds":round(warm_matched,3),
          "matched_speedup":round(cold_matched/warm_matched,3),"controller":record["controller"],"scope":"engineering only; not independent audit",
          "cold":cold,"warm":warm,"binary_hashes_equal":cold["binaries"]==warm["binaries"],
          "reuse_observed":{"openssl":warm_cache[NAMES[0]]["hits"]>0,
                            "server_compile":warm_cache[NAMES[2]]["hits"]>0},
          "note":"Matched stages compare OpenSSL, configure, compile and install/binary checks only. Cold total additionally includes source fetch and native tests; no claim that elapsed totals alone measure cache speedup."}
    (logs/"cache-benchmark.json").write_text(json.dumps(data,indent=2))
    print(json.dumps(data,indent=2),flush=True)

if __name__=="__main__":
    {"admit":admit,"start":start,"compare":compare,"tick":lambda:tick(*sys.argv[2:])}[sys.argv[1]]()
