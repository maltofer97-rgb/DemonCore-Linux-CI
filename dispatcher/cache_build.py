"""Bounded local compiler cache, optional free-only remote cache, no model credentials."""
import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys

REPO = "maltofer97-rgb/DemonCore-Linux-CI"
MAX_CACHE_BYTES = 2_200_000_000
MAX_REPO_BEFORE_SAVE = 7_000_000_000
OPENSSL_SHA = "809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03"
CONFIG = """compiler_check = content
direct_mode = false
hash_dir = true
hard_link = false
file_clone = false
compression = true
max_size = 2G
sloppiness =
"""
ROOT = pathlib.Path(__file__).resolve().parents[1]

def command(*args, timeout=60):
    return subprocess.check_output(args, timeout=timeout)

def output(name,value):
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:
        f.write(name+"="+str(value)+"\n")

def trusted_fast(env):
    return (env.get("GITHUB_REPOSITORY")==REPO and env.get("GITHUB_REF")=="refs/heads/main"
            and env.get("GITHUB_EVENT_NAME")=="workflow_dispatch"
            and env.get("GITHUB_RUN_ATTEMPT")=="1")

def digest(path):
    h=hashlib.sha256()
    with pathlib.Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def fingerprint(fields):
    return hashlib.sha256(json.dumps(fields,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def toolchain():
    fields={"schema":1,"openssl":OPENSSL_SHA,"config":CONFIG,
            "core":os.environ["CORE_SHA"],"bots":os.environ["BOTS_SHA"],
            "workflow":digest(ROOT/".github/workflows/demoncore-native.yml"),
            "helper":digest(__file__),
            "image":os.environ.get("ImageVersion","unknown"),
            "os_release":digest("/etc/os-release"),
            "machine":command("uname","-m").decode().strip(),
            "packages":hashlib.sha256(command("dpkg-query","-W","-f=${binary:Package}=${Version}\\n")).hexdigest()}
    for name in ("gcc","g++","ccache","cmake","ninja"):
        path=shutil.which(name)
        if not path:raise ValueError("Missing build tool: "+name)
        fields[name]={"sha256":digest(path),"version":command(name,"--version").decode(errors="replace").splitlines()[0]}
    for compiler,part in (("gcc","cc1"),("g++","cc1plus")):
        path=command(compiler,"-print-prog-name="+part).decode().strip()
        fields[part]=digest(path)
    return fingerprint(fields)

def cache_paths(temp):
    return temp/"demoncore-build-cache",temp/"demoncore-ccache.conf"

def setup_local(temp):
    root,conf=cache_paths(temp)
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    (root/"objects").mkdir();(root/"downloads").mkdir()
    conf.write_text(CONFIG)
    conf.chmod(0o600)
    return root,conf

def prepare():
    if not trusted_fast(os.environ):raise ValueError("Untrusted fast-cache context")
    root,conf=setup_local(pathlib.Path(os.environ["RUNNER_TEMP"]))
    key=toolchain()
    sha=os.environ["GITHUB_SHA"]
    if not re.fullmatch(r"[0-9a-f]{40}",sha):raise ValueError("Invalid controller SHA")
    with open(os.environ["GITHUB_ENV"],"a") as f:
        f.write(f"DEMONCORE_FAST_CACHE=1\nCCACHE_DIR={root/'objects'}\nCCACHE_CONFIGPATH={conf}\n")
    output("prefix","demoncore-ccache-v1-"+key+"-")
    output("key","demoncore-ccache-v1-"+key+"-"+sha)

def admitted(repo,limit,usage,local_bytes=0):
    # Require positive, independently observed free storage settings; fail closed on missing values.
    size=usage.get("active_caches_size_in_bytes")
    cap=limit.get("max_cache_size_gb")
    return (repo.get("full_name")==REPO and repo.get("private") is False
            and type(cap) is int and 0<cap<=10
            and type(size) is int and 0<=size<=MAX_REPO_BEFORE_SAVE
            and type(local_bytes) is int and 0<=local_bytes<=MAX_CACHE_BYTES
            and size+local_bytes+500_000_000<=cap*1_000_000_000)

def gh(path):
    return json.loads(command("gh","api","-H","X-GitHub-Api-Version: 2026-03-10","repos/"+REPO+path,timeout=25))

def tree_size(root):
    if root.is_symlink() or not root.is_dir():raise ValueError("Unexpected cache root")
    total=0;count=0
    for current,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            p=pathlib.Path(current)/name
            st=p.lstat()
            if stat.S_ISLNK(st.st_mode) or not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)):
                raise ValueError("Unsafe cache member")
            count+=1
            if count>200000:raise ValueError("Too many cache members")
            if stat.S_ISREG(st.st_mode):total+=st.st_size
            if total>MAX_CACHE_BYTES:raise ValueError("Cache exceeds local ceiling")
    return total

def remote_gate(saving=False):
    allowed=False
    try:
        if trusted_fast(os.environ):
            root,_=cache_paths(pathlib.Path(os.environ["RUNNER_TEMP"]))
            size=tree_size(root) if saving else 0
            allowed=admitted(gh(""),gh("/actions/cache/storage-limit"),gh("/actions/cache/usage"),size)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        print("Remote cache unavailable; local-only fallback",flush=True)
    output("allowed","true" if allowed else "false")

def validate_restore():
    root,conf=cache_paths(pathlib.Path(os.environ["RUNNER_TEMP"]))
    try:
        tree_size(root)
        if set(p.name for p in root.iterdir())!={"objects","downloads"}:
            raise ValueError("Unexpected restored cache layout")
    except (OSError,ValueError):
        print("Discarding invalid restored cache",flush=True)
        if root.is_symlink():root.unlink()
        elif root.exists():shutil.rmtree(root)
        root.mkdir(mode=0o700);(root/"objects").mkdir();(root/"downloads").mkdir()
    if conf.read_text()!=CONFIG or conf.is_symlink():raise ValueError("Cache configuration changed")
    command("ccache","--zero-stats")
    print(command("ccache","--show-config").decode(),end="")

def summary():
    root,_=cache_paths(pathlib.Path(os.environ["RUNNER_TEMP"]))
    # The configured automatic limit applies to objects; trim explicitly before upload.
    command("ccache","--cleanup",timeout=120)
    stats=command("ccache","--show-stats").decode()
    print(stats,end="")
    pathlib.Path("logs/ccache-stats.txt").write_text(stats)
    try:print("Local cache bytes:",tree_size(root))
    except ValueError:print("Local cache over limit; remote save will be denied")

if __name__=="__main__":
    op=sys.argv[1]
    {"prepare":prepare,"restore-gate":remote_gate,"validate-restore":validate_restore,
     "summary":summary,"save-gate":lambda:remote_gate(True)}[op]()
