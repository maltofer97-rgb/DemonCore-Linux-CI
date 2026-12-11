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

def start():
    if not cache.trusted_fast(os.environ) or os.environ.get("DEMONCORE_FAST_CACHE")!="1":
        raise ValueError("Unexpected benchmark context")
    root,_=cache.cache_paths(pathlib.Path(os.environ["RUNNER_TEMP"]))
    if any((root/"downloads").iterdir()) or stats().get("cache_miss",0)!=0 or stats().get("preprocessed_cache_hit",0)!=0:
        raise ValueError("Expected empty cache, not remote restored data")
    # Start before the ordinary OpenSSL step. No remote restore/save in this mode.
    stamp_path().write_text(json.dumps({"start":time.monotonic(),"controller":os.environ["GITHUB_SHA"]}))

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
          "source_identity_sha256":identity(),"binaries":binary_hashes((logs/"binaries.log").read_text())}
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
    env={**os.environ,"GITHUB_ENV":str(temp/"benchmark-env"),
         "DEMONCORE_OPENSSL":str(temp/"demoncore-openssl"),
         "LD_LIBRARY_PATH":str(temp/"demoncore-openssl/lib")}
    begin=time.monotonic()
    durations={}
    for name in NAMES:
        t=time.monotonic()
        subprocess.run(["bash","-e","-o","pipefail","-c",commands[name]],cwd=ROOT,env=env,check=True)
        durations[name]=round(time.monotonic()-t,3)
    warm={"elapsed_seconds":round(time.monotonic()-begin,3),"stats":stats(),
          "source_identity_sha256":identity(),"binaries":binary_hashes((logs/"binaries.log").read_text()),"steps_seconds":durations}
    if cold["source_identity_sha256"]!=warm["source_identity_sha256"]:raise ValueError("Source identity changed")
    data={"controller":record["controller"],"scope":"engineering only; not independent audit",
          "cold":cold,"warm":warm,"binary_hashes_equal":cold["binaries"]==warm["binaries"],
          "note":"Cold includes source checkout, exact patch/test verification and CMake; warm repeats OpenSSL, configure, compile, install and binary checks only. Compare full observed elapsed with that asymmetry, not a pure cache speedup."}
    (logs/"cache-benchmark.json").write_text(json.dumps(data,indent=2))
    print(json.dumps(data,indent=2),flush=True)

if __name__=="__main__":
    {"admit":admit,"start":start,"compare":compare}[sys.argv[1]]()
