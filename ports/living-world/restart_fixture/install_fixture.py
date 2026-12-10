"""Apply only to a disposable, already overlaid core checkout, never production."""
import argparse
import pathlib
import subprocess

p=argparse.ArgumentParser()
p.add_argument("core",type=pathlib.Path)
p.add_argument("--fixture-only",action="store_true",required=True)
p.add_argument("--entry",required=True,type=int)
p.add_argument("--x",required=True,type=float)
p.add_argument("--y",required=True,type=float)
a=p.parse_args()
import math
if not all(math.isfinite(v) and abs(v)<17000 for v in (a.x,a.y)):
    raise SystemExit("Invalid reviewed test position")
if not 0<a.entry<=4294967295 or 900001<=a.entry<=900099:raise SystemExit("Reserved or invalid fixture entry")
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
            if(!map->IsGridLoaded({a.x!r}f,{a.y!r}f))
                map->LoadGrid({a.x!r}f,{a.y!r}f);
        }}
        if(c&&map)c->onMapTick(*map);''')
policy=source.with_name("NativeContentPolicy.h")
policy_text=policy.read_text()
anchor="inline constexpr std::uint32_t FixtureEntry = 0;"
if policy_text.count(anchor)!=1:raise SystemExit("Unexpected fixture policy anchor")
policy.write_text(policy_text.replace(anchor,f"inline constexpr std::uint32_t FixtureEntry = {a.entry};"))
source.write_text(s)
print("TEST-ONLY overlay installed; never distribute this binary")
