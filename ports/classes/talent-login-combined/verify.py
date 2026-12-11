"""Compose exact #53/#54 source, replay original fixtures, write no native checkout."""
import hashlib
import itertools
import json
import pathlib
import subprocess
import sys
ROOT=pathlib.Path(__file__).resolve().parent
M=json.loads((ROOT/"combined.json").read_text())
PREV=ROOT.parent/"talent-combined"
def require(ok,what):
    if not ok: raise ValueError(what)
def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def replace(raw,edits):
    for e in edits:
        old,new=e["old"].encode(),e["new"].encode()
        require(bool(old) and old!=new and raw.count(old)==1,"Nonunique or invalid anchor")
        raw=raw.replace(old,new,1)
    return raw
def reverse(edits):return [{"old":e["new"],"new":e["old"]} for e in reversed(edits)]
def identity(raw,b,h):return blob(raw)==b and sha(raw)==h
def main(source,logs):
    original=source.read_bytes()
    require(identity(original,M["original_blob"],M["original_sha256"]),"Original source drift")
    prior=(PREV/"combined.json").read_bytes()
    require(blob(prior)==M["prior_combined"]["manifest_blob"],"Prior manifest drift")
    require(json.loads(prior)["parents"]==M["parents"][:3],"Parent list drift")
    groups=[];ranges=[];proof=[]
    for parent in M["parents"]:
        folder=(PREV if parent["pr"]<54 else ROOT)/"parents"/parent["directory"]
        data=(folder/"patch.json").read_bytes();fixture=folder/parent["fixture"]
        require(blob(data)==parent["manifest_blob"] and blob(fixture.read_bytes())==parent["fixture_blob"],"Manifest or fixture drift")
        p=json.loads(data)
        require((p["core"],p["client_build"],p["path"],p["blob"])==(M["core"],M["client_build"],M["path"],M["original_blob"]),"Wrong parent source")
        edits=p["edits"]
        for e in edits:
            anchor=e["old"].encode()
            require(bool(anchor) and original.count(anchor)==1,"Nonunique anchor")
            at=original.index(anchor);ranges.append([at,at+len(anchor)])
        result=replace(original,edits)
        require(identity(result,parent["result_blob"],parent["result_sha256"]),"Parent result drift")
        require(replace(result,reverse(edits))==original,"Parent rollback")
        subprocess.run([sys.executable,str(fixture),str(source)],check=True,timeout=120)
        require(source.read_bytes()==original,"Fixture mutated source")
        groups.append(edits);proof.append({"pr":parent["pr"],"head":parent["head"],"result_blob":blob(result),"result_sha256":sha(result)})
    ranges.sort()
    require(ranges==M["anchor_ranges"] and len(ranges)==6 and all(a[1]<=b[0] for a,b in zip(ranges,ranges[1:])),"Overlapping or changed ranges")
    first=replace(original,[e for group in groups[:3] for e in group])
    require(identity(first,M["prior_combined"]["result_blob"],M["prior_combined"]["result_sha256"]),"#53 reconstruction")
    edits=[e for group in groups for e in group]
    combined=replace(original,edits)
    require(identity(combined,M["result_blob"],M["result_sha256"]),"Combined identity")
    for order in itertools.permutations(groups):
        require(replace(original,[e for group in order for e in group])==combined,"Order dependence")
    for e in edits:require(combined.count(e["new"].encode())==1,"Tested function differs")
    require(replace(combined,reverse(edits))==original,"Combined rollback")
    logs.mkdir(parents=True,exist_ok=True)
    (logs/"source-identity.json").write_text(json.dumps({"core":M["core"],"original_blob":blob(original),"original_sha256":sha(original),"result_blob":blob(combined),"result_sha256":sha(combined),"parents":proof,"edits":6,"permutations":24,"rollback":True},indent=2)+"\n")
    print("Combined blob:",blob(combined))
    print("Combined SHA256:",sha(combined))
    print("PASS six disjoint native edits, four exact parent fixtures, 24 permutations, byte-exact rollback")
    return combined
if __name__=="__main__":main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
