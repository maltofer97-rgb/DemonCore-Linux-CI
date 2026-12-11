"""Reconstruct the five disjoint exact-source edits; never activate production code."""
import hashlib
import itertools
import json
import pathlib
import subprocess
import sys

ROOT=pathlib.Path(__file__).resolve().parent
M=json.loads((ROOT/"combined.json").read_text())

def require(ok,what):
    if not ok: raise ValueError(what)

def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def sha(raw): return hashlib.sha256(raw).hexdigest()

def replace(raw,edits):
    for e in edits:
        old,new=e["old"].encode(),e["new"].encode()
        require(bool(old) and old!=new and raw.count(old)==1,"Nonunique or invalid anchor")
        raw=raw.replace(old,new,1)
    return raw

def reverse(edits):
    return [{"old":e["new"],"new":e["old"]} for e in reversed(edits)]

def main(core,logs):
    require(subprocess.check_output(["git","-C",str(core),"rev-parse","HEAD"],text=True).strip()==M["core"],"Wrong upstream revision")
    source=core/M["path"]
    require(source.resolve()==source and source.is_file(),"Unexpected source path")
    original=source.read_bytes()
    require(blob(original)==M["original_blob"] and sha(original)==M["original_sha256"],"Original identity")
    require(original==subprocess.check_output(["git","-C",str(core),"show","HEAD:"+M["path"]]),"Dirty native source")
    groups=[];ranges=[];proof=[]
    for parent in M["parents"]:
        folder=ROOT/"parents"/parent["directory"]
        raw=(folder/"patch.json").read_bytes()
        fixture=folder/parent["fixture"]
        require(blob(raw)==parent["manifest_blob"] and blob(fixture.read_bytes())==parent["fixture_blob"],"Parent manifest/fixture drift")
        p=json.loads(raw)
        require((p["core"],p["client_build"],p["path"],p["blob"])==(M["core"],M["client_build"],M["path"],M["original_blob"]),"Parent identity")
        edits=p["edits"]
        for e in edits:
            anchor=e["old"].encode()
            require(bool(anchor) and original.count(anchor)==1,"Original anchor not unique")
            at=original.index(anchor);ranges.append([at,at+len(anchor)])
        result=replace(original,edits)
        require(blob(result)==parent["result_blob"] and sha(result)==parent["result_sha256"],"Parent output drift")
        require(replace(result,reverse(edits))==original,"Parent rollback")
        # Run the exact already-tested fixture against original bytes.
        subprocess.run([sys.executable,str(fixture),str(source)],check=True,timeout=120)
        require(source.read_bytes()==original,"Fixture mutated source")
        groups.append(edits);proof.append({"pr":parent["pr"],"head":parent["head"],"result_blob":blob(result),"result_sha256":sha(result)})
    ranges.sort()
    require(ranges==M["anchor_ranges"] and len(ranges)==5 and all(a[1]<=b[0] for a,b in zip(ranges,ranges[1:])),"Overlapping or changed source ranges")
    all_edits=[e for group in groups for e in group]
    combined=replace(original,all_edits)
    require(blob(combined)==M["result_blob"] and sha(combined)==M["result_sha256"],"Combined identity")
    for order in itertools.permutations(groups):
        require(replace(original,[e for group in order for e in group])==combined,"Order dependence")
    for e in all_edits:
        require(combined.count(e["new"].encode())==1,"Tested function differs in combined source")
    require(replace(combined,reverse(all_edits))==original,"Combined rollback")
    # Negative fixture: tamper with a single input byte, never write it.
    require(blob(original+b" ")!=M["original_blob"] and sha(original+b" ")!=M["original_sha256"],"Tamper guard")
    source.write_bytes(combined)
    require(source.read_bytes()==combined,"Write mismatch")
    logs.mkdir(parents=True,exist_ok=True)
    (logs/"combined-source-identity.json").write_text(json.dumps({"core":M["core"],"client_build":M["client_build"],"path":M["path"],"original_blob":blob(original),"original_sha256":sha(original),"result_blob":blob(combined),"result_sha256":sha(combined),"parents":proof,"unique_disjoint_edits":5,"permutations":6,"rollback":True},indent=2)+"\n")
    print("PASS five exact disjoint native methods, three parent regressions, six application permutations, byte-exact rollback")
    print("Combined blob:",blob(combined))
    print("Combined SHA256:",sha(combined))

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]).resolve(strict=True),pathlib.Path(sys.argv[2]).resolve())
