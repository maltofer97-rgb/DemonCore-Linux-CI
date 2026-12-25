"""Generate and validate boundary cases with one loopback llama.cpp instance. No keys."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
from pathlib import Path
import subprocess
from threading import Barrier
from time import monotonic_ns

from free_agents import SPECS, peak

# Each case specifies a contract, a requested return value, and a distinct test input.
CASES = (
    (0, 1, {0:7,2:0}), (0, 0, {0:4,1:3}), (0, 0, {4:1,5:2}), (0, 1, {0:9,2:2}),
    (1, 0, {0:0,1:0}), (1, 1, {0:3,2:5}), (1, 0, {4:0}), (1, 1, {0:7,2:6}),
    (2, 0, {0:8,1:4}), (2, 2, {0:3,1:5}), (2, 3, {2:3,3:5}), (2, 1, {3:1}),
    (3, 0, {0:4,1:4}), (3, 1, {0:0,2:1}), (3, 1, {0:3,2:1}),
)


def infer(prompt, size, boolean, seed, required):
    rules = ['digit'] * size
    if boolean:
        rules[-1] = 'bit'
    for i, value in required.items():
        rules[i] = f'"{value}"'
    grammar = 'root ::= "[" ' + ' "," '.join(rules) + ' "]"\ndigit ::= [0-9]\nbit ::= [01]'
    data = {"model":"legion-qa", "stream":True, "temperature":0.2, "seed":seed,
            "max_tokens":40, "grammar":grammar,
            "messages":[{"role":"user","content":prompt}]}
    conn = HTTPConnection("127.0.0.1",19375,timeout=180)
    try:
        conn.request("POST","/v1/chat/completions",json.dumps(data),
                     {"Content-Type":"application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Local llama.cpp status {response.status}")
        times, parts, finish = [], [], None
        for line in response:
            if not line.startswith(b"data: "):
                continue
            if line.strip() == b"data: [DONE]":
                break
            choice = json.loads(line[6:])["choices"][0]
            text = choice["delta"].get("content")
            if text:
                times.append(monotonic_ns())
                parts.append(text)
            if choice.get("finish_reason"):
                finish = choice["finish_reason"]
        if finish != "stop" or len(times) < 2:
            raise ValueError("No complete stream")
        row = json.loads("".join(parts))
        if (not isinstance(row,list) or len(row) != size or
                any(type(x) is not int or x < 0 or x > 9 for x in row) or
                (boolean and row[-1] > 1)):
            raise ValueError("Invalid fixture")
        return row, (times[0], times[-1])
    finally:
        conn.close()


def agent(index, barrier, oracle, seed):
    op, goal, required = CASES[index]
    name, spec, samples = SPECS[op]
    n = len(samples[0])
    mask = ",".join(str(required.get(i,"?")) for i in range(n))
    examples = ("[6,6,3,3,8,8,1] -> 1, [6,6,3,3,8,7,1] -> 0",
                "[8,8,4,4,1] -> 1, [2,3,4,4,1] -> 0",
                "[1,7,5,4] -> 4, [1,6,7,9] -> 5",
                "[5,6,1] -> 1, [5,5,1] -> 0")
    prompt = (f"Create one unit test input for {name}. {spec}\n"
              f"Examples: {examples[op]}. The desired result is {goal}. Fill each ? with one digit (0 to 9) "
              f"while keeping all fixed numbers unchanged. Return the full input "
              f"JSON array only. Template [{mask}].")
    result = {"agent":index+1, "task":name, "goal":goal, "attempts":[]}
    barrier.wait(timeout=10)
    for attempt in range(2):
        row, stream = infer(prompt, n, op != 2, seed+index+100*attempt, required)
        values = [op] + row + [0]*(7-n)
        actual = int(subprocess.check_output([oracle], text=True, timeout=5,
                     input=" ".join(map(str,values))+"\n"))
        ok = actual == goal and all(row[i] == v for i,v in required.items())
        result["attempts"].append({"row":row,"value":actual,"pass":ok,"text":stream})
        if ok:
            break
        prompt += (f" Your previous answer {row} gave {actual} or changed a fixed "
                   f"number. Fix it to match [{mask}] and give {goal}.")
    return result


def summarize(results):
    attempts = [a for r in results for a in r["attempts"]]
    valid = [a for a in attempts if a["pass"]]
    return {"agents":len(results), "first_pass":sum(r["attempts"][0]["pass"] for r in results),
            "verified":len(valid), "stream_peak":peak(a["text"] for a in attempts),
            "verified_stream_peak":peak(a["text"] for a in valid),
            "unique_valid":len({(r["task"],tuple(a["row"])) for r in results
                                for a in r["attempts"] if a["pass"]})}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--oracle",type=Path,required=True)
    parser.add_argument("--report",type=Path,required=True)
    parser.add_argument("--width",type=int,choices=range(1,len(CASES)+1),default=15)
    parser.add_argument("--seed",type=int,default=221)
    args = parser.parse_args()
    barrier = Barrier(args.width)
    start = monotonic_ns()
    with ThreadPoolExecutor(args.width) as pool:
        futures = [pool.submit(agent,i,barrier,args.oracle.resolve(),args.seed)
                   for i in range(args.width)]
        results = [f.result() for f in futures]
    summary = summarize(results)
    summary.update(seconds=round((monotonic_ns()-start)/1e9,2),seed=args.seed)
    args.report.write_text(json.dumps(dict(summary,results=results),indent=2)+"\n")
    print("LOCAL_QA",json.dumps(summary),flush=True)


if __name__ == "__main__":
    main()
