"""Apply only to a disposable, already overlaid core checkout, never production."""
import argparse
import pathlib
import re
import subprocess

p=argparse.ArgumentParser()
p.add_argument("core",type=pathlib.Path)
p.add_argument("--fixture-only",action="store_true",required=True)
p.add_argument("--x",required=True,type=float)
p.add_argument("--y",required=True,type=float)
a=p.parse_args()
import math
if not all(math.isfinite(v) and abs(v)<17000 for v in (a.x,a.y)):
    raise SystemExit("Invalid reviewed test position")
root=a.core.resolve()
if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!="4cf91b4806e285ab14d3053de13282783addf01f":
    raise SystemExit("Unexpected core revision")
source=root/"modules/mod-living-world/src/mod_living_world.cpp"
s=source.read_text()
def replace(old,new):
    global s
    if s.count(old)!=1:raise SystemExit("Unexpected test fixture anchor")
    s=s.replace(old,new,1)
replace('#include "ScriptMgr.h"','#include "ScriptMgr.h"\n#include "MapManager.h"')
replace('        lifecycle_.start(enabled);','        lifecycle_.start(enabled);\n        // TEST ONLY: map 0 is a non-instanced, non-zone-thread map in pinned Legion.\n        if(enabled) sMapMgr->CreateBaseMap(0);')
replace('        if(c&&map)c->onMapTick(*map);',f'''        if(c&&map&&map->GetId()==0&&map->IsLivingWorldUpdateThread()&&!map->Instanceable()&&!map->CanCreatedZone()) {{
            if(!map->IsGridLoaded({a.x:.9g}f,{a.y:.9g}f))
                map->LoadGrid({a.x:.9g}f,{a.y:.9g}f);
        }}
        if(c&&map)c->onMapTick(*map);'''.replace("0f,","0.0f,").replace("0f)","0.0f)"))
# Fix integer-valued literals (e.g. 123f is not a C++ float).
s=re.sub(r"(?<![\w.])(-?\d+)f\b",r"\1.0f",s)
source.write_text(s)
print("TEST-ONLY overlay installed; never distribute this binary")
