"""Bind canonical native build inputs to exact controller commit and source bytes."""
import hashlib
import json
import pathlib
import subprocess
import sys
from apply_native import ROOT, blob, transform

def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()

def main(core,out):
    core=core.resolve(strict=True)
    manifest_path=ROOT/"native/patches.json"
    manifest=json.loads(manifest_path.read_text())
    roots={"core":core,"bots":core/"modules/mod-playerbots"}
    if any(git(root,"rev-parse","HEAD")!=manifest[name] for name,root in roots.items()):
        raise ValueError("Unexpected upstream revisions")
    rows=[]
    for row in manifest["patches"]:
        root=roots[row["repo"]]
        old=subprocess.check_output(["git","-C",str(root),"show","HEAD:"+row["path"]])
        new=(root/row["path"]).read_bytes()
        if transform(old,row)!=new:raise ValueError("Applied source mismatch")
        rows.append({"id":row["id"],"repo":row["repo"],"path":row["path"],
                     "before":blob(old),"after":blob(new),"sha256":hashlib.sha256(new).hexdigest()})
    # A previously rejected replacement may not silently enter the assembled tree.
    deferred=json.loads((ROOT/"native/deferred-patches.json").read_text())
    if deferred.get("not_applied") is not True:raise ValueError("Invalid deferred catalog")
    for row in deferred["patches"]:
        raw=(roots[row["repo"]]/row["path"]).read_bytes()
        for edit in row["edits"]:
            if raw.count(edit["old"].encode())!=1 or edit["new"].encode() in raw:
                raise ValueError("Deferred candidate changed: "+row["id"])
    result={"controller_sha":git(ROOT,"rev-parse","HEAD"),"core":manifest["core"],"bots":manifest["bots"],
            "manifest_sha256":hashlib.sha256(manifest_path.read_bytes()).hexdigest(),"source_files":rows,
            "a201":blob((core/"src/server/game/Spells/DemonCoreEffectIndexFence.h").read_bytes()),
            "held_candidates_not_applied":True}
    out.write_text(json.dumps(result,indent=2))
    print("Exact canonical native build source identity verified")

if __name__=="__main__":main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
