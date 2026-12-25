"""One bounded, read-only Legion contract review via the official OpenCode CLI."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import random
import signal
import sqlite3
import subprocess
import tempfile
import threading
import time
import urllib.request

CLI_SHA = "e92f7128630d206bd32ae5a8e9adfed106b1c97082ffdc591e742ae6a396d34f"
CATALOG = "https://opencode.ai/inference/v1/models"
# Closed set of chat models. Never substitute a similar paid ID.
MODELS = (
    "deepseek-v4.1-flash-free", "hy4-flash-free", "mimo-v2.6-flash-free",
    "flint-v1.1-free", "nemotron-3.5-super-vl-free", "nemotron-3.5-lightning-free",
    "iceman-free", "big-pickle", "muse-ember-1.1-free",
)
SPECS = (
    ("TargetFence", "For [guid,actualGuid,map,actualMap,epoch,actualEpoch,inWorld], "
     "return 1 iff inWorld=1, both GUIDs equal and nonzero, both maps equal "
     "(zero allowed), and both epochs equal and nonzero. Else 0.",
     [[7,7,0,0,3,3,1],[9,9,3,3,7,7,1],[0,0,1,1,1,1,1],[1,1,3,4,1,1,1],
      [3,3,1,1,1,2,1],[1,2,3,3,5,5,1],[1,1,3,3,0,0,1],[1,1,1,1,1,1,0]]),
    ("LifecycleFence", "For [id,actualId,epoch,actualEpoch,active], return 1 iff "
     "active=1, IDs equal and nonzero, epochs equal and nonzero. Else 0.",
     [[0,0,2,2,1],[1,1,1,1,0],[4,4,2,2,1],[7,7,8,7,1],
      [2,2,0,0,1],[5,4,3,3,1],[2,2,1,1,1],[9,9,9,9,1]]),
    ("SpawnBudget", "For [live,cap,requested,tickBudget], return "
     "min(requested, tickBudget, max(0,cap-live)).",
     [[4,4,9,9],[7,4,2,1],[1,5,3,7],[1,10,9,4],[12,13,12,2],[0,10,0,1],
      [2,20,5,0],[0,3,3,3]]),
    ("EffectIndexFence", "For [index,count,loaded], return 1 iff "
     "loaded=1 and index is strictly less than count. Else 0.",
     [[0,0,1],[0,1,1],[2,3,0],[3,3,1],[2,3,1],[4,2,1],[1,2,1],[0,1,0]]),
)


def free_chat(row):
    if row.get("id") not in MODELS or row.get("type") != "chat":
        return False
    cost = row.get("cost", {}).get("text", {})
    prices = [cost.get(side, {}).get("price") for side in ("input", "output")]
    prices.extend(cost.get("input", {}).get("cache", {}).values())
    return all(type(p) in (float, int) and p == 0 for p in prices)


def task(slot, seed, oracle=None):
    op = slot % len(SPECS)
    name, spec, fixtures = SPECS[op]
    rows = fixtures.copy()
    random.Random(seed + slot).shuffle(rows)
    # The CLI sees synthetic integers and a plain-language specification only.
    prompt = ("You are a QA agent checking a game server contract. Do not use tools. "
              + spec + " Return just one JSON array with eight integer results in row order, "
              "without commentary or markdown. Rows: " + json.dumps(rows))
    data = "".join(" ".join(map(str, [op] + r + [0]*(7-len(r))))+"\n" for r in rows)
    if oracle is None:
        return name, prompt
    answers = subprocess.check_output([oracle], input=data, text=True, timeout=5)
    results = [int(x) for x in answers.splitlines()]
    if len(results) != len(rows):
        raise ValueError("invalid reference")
    return name, prompt, results


def peak(intervals):
    # Half-open intervals, so a hand-off is not counted as parallel work.
    events = [(t,d) for a,b in intervals if a < b for t,d in [(a,1),(b,-1)]]
    active = maximum = 0
    for _, delta in sorted(events):
        active += delta
        maximum = max(maximum, active)
    return maximum


def profile(home):
    # One shared, throwaway profile per batch. Do not inherit auth, config or plugins.
    config = home / ".config" / "opencode"
    config.mkdir(parents=True)
    policies = [{"action": "provider.use", "resource": "*", "effect": "deny"},
                {"action": "provider.use", "resource": "opencode", "effect": "allow"}]
    for action in ("tool.use","plugin.use","mcp.use","websearch.use","skill.use",
                   "experimental.server.pair"):
        policies.append({"action": action, "resource": "*", "effect": "deny"})
    (config/"opencode.json").write_text(json.dumps({
        "update": "disable", "policies": policies, "model": "opencode/" + MODELS[0],
        "permissions": [{"action": "*", "resource": "*", "effect": "deny"}],
    }))
    return {"HOME": str(home), "PATH": "/usr/bin:/bin", "CI": "true",
            "OPENCODE_DISABLE_AUTOUPDATE": "1", "LANG": "C.UTF-8"}


def parse(events, expected):
    for event in events:
        if event["type"] in ("error", "retry"):
            err = event.get("error", {})
            code = err.get("status")
            info = {"status": "http-" + str(code) if type(code) is int else "cli-error"}
            if err.get("type") == "provider.free-limit":
                info["free_limit"] = True
            if type(err.get("retryAfterMs")) is int:
                info["retry_ms"] = err["retryAfterMs"]
            return info
        if event["type"] == "tool_use":
            return {"status": "unexpected-tool"}
    starts = [e for e in events if e["type"] == "step_start"]
    ends = [e for e in events if e["type"] == "step_finish"]
    texts = [e["part"] for e in events if e["type"] == "text" and e["part"]["text"].strip()]
    if len(starts) != 1 or len(ends) != 1 or not texts:
        return {"status": "incomplete"}
    end = ends[0]["part"]
    if type(end.get("cost")) not in (int, float) or end["cost"] != 0:
        return {"status": "unverified-cost"}
    if end.get("reason") != "stop":
        return {"status": "not-finished"}
    answer = "".join(p["text"] for p in texts).strip()
    if answer.startswith('```') and answer.endswith('```'):
        answer = answer[3:-3].removeprefix("json").strip()
    try:
        values = json.loads(answer)
    except ValueError:
        values = None
    good = values == expected and all(type(i) is int for i in values)
    return {"status": "pass" if good else "wrong-answer", "cost": 0,
            "step": [starts[0]["timestamp"], ends[0]["timestamp"]],
            "text": [texts[0]["time"]["start"], texts[-1]["time"]["end"]]}


def verify_model(home, sid, expected):
    db = home / ".local/share/opencode/opencode.db"
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as conn:
        rows = conn.execute("SELECT data FROM session_message "
                            "WHERE type='assistant' AND session_id=?", (sid,))
        actual = [json.loads(row[0])["model"] for row in rows]
    return (len(actual) == 1 and actual[0].get("providerID") == "opencode"
            and actual[0].get("id") == expected)


def review(cli, env, cwd, barrier, item):
    idx, model, name, prompt, expected = item
    result = {"agent": idx + 1, "model": model, "contract": name}
    try:
        barrier.wait(timeout=12)
        cmd = [cli, "run", "--standalone", "--format", "json", "--agent", "plan",
               "--title", "Legion QA "+str(idx+1), "--model", "opencode/"+model, prompt]
        with subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              text=True, start_new_session=True) as proc:
            try:
                output, _ = proc.communicate(timeout=105)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                return dict(result, status="timeout")
        events = [json.loads(line) for line in output.splitlines() if line.strip()]
        metrics = parse(events, expected)
        if "step" in metrics:
            sessions = {e["sessionID"] for e in events}
            if proc.returncode or len(sessions) != 1 or not verify_model(
                    Path(env["HOME"]), sessions.pop(), model):
                return dict(result, status="unverified-model")
        result.update(metrics)
    except Exception as exc:
        result["status"] = "invalid-" + type(exc).__name__
    return result


def local_cli(cli, args, env, cwd):
    p = subprocess.run([cli,*args,"--standalone"], stdin=subprocess.DEVNULL, env=env, cwd=cwd,
                       capture_output=True, timeout=45, text=True)
    if p.returncode:
        raise RuntimeError("OpenCode setup failed at " + args[0])
    return p.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", type=Path)
    parser.add_argument("--prepare", type=Path, help="Compile-time reference executable, offline only")
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--width", type=int, choices=range(1,16), default=9)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if any(os.getenv(k) for k in ("OPENCODE_API_KEY","OPENCODE_GO_API_KEY","OPENCODE_AUTH_CONTENT")):
        raise SystemExit("Run this task without credentials")
    if args.prepare:
        seed = int(time.time())
        expected = [task(i,seed,args.prepare.resolve())[2] for i in range(15)]
        args.answers.write_text(json.dumps({"seed":seed, "expected":expected}))
        return
    data = json.loads(args.answers.read_text())
    seed = int(data["seed"])
    cli = args.cli.resolve()
    if hashlib.sha256(cli.read_bytes()).hexdigest() != CLI_SHA:
        raise SystemExit("Expected the pinned official Linux x64 CLI 2.6.7")
    request = urllib.request.Request(CATALOG, headers={
        "User-Agent": "DemonCore-Free-Review/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as res:
        if res.url != CATALOG:
            raise SystemExit("Unexpected catalog redirect")
        available = {m["id"] for m in json.load(res)["data"] if free_chat(m)}
    tasks, results = [], []
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp) / "empty"
        cwd.mkdir()
        env = profile(Path(tmp) / "profile")
        models = local_cli(cli, ["models"],env,cwd).splitlines()
        if not models or any(not m.startswith("opencode/") for m in models):
            raise SystemExit("Free profile must not expose other providers")
        for idx in range(args.width):
            model = MODELS[idx % len(MODELS)]
            if model not in available or "opencode/"+model not in models:
                results.append({"agent":idx+1, "model":model, "status":"not-listed-free"})
                continue
            tasks.append((idx, model, *task(idx,seed), data["expected"][idx]))
        if tasks:
            barrier = threading.Barrier(len(tasks))
            with concurrent.futures.ThreadPoolExecutor(len(tasks)) as pool:
                work = [pool.submit(review, cli, env, cwd, barrier, item) for item in tasks]
                results.extend(f.result() for f in work)
    passed = [r for r in results if r["status"] == "pass"]
    report = {"schema":1, "seed":seed, "requested":args.width, "launched":len(tasks),
              "checked":len(passed), "passed_models":len({r["model"] for r in passed}),
              "step_peak":peak(r["step"] for r in passed),
              "text_peak":peak(r["text"] for r in passed),
              "results":sorted(results,key=lambda r:r["agent"])}
    args.report.write_text(json.dumps(report,indent=2)+"\n")
    print("FREE_RESULT",json.dumps(report),flush=True)
    if len(passed) != args.width:
        raise SystemExit("Some agent results could not be verified")


if __name__ == "__main__":
    main()
