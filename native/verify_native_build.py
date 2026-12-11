"""Independent actual-build evidence. Only called in secretless native CI."""
import json
import pathlib
import subprocess
import sys
import re
from apply_native import ROOT, blob

def check_sources(core):
    e=json.loads((ROOT/"native/evidence.json").read_text())["upstream"]
    for entry in ("spell_info_h","shared_defines","core_license"):
        row=e[entry]
        raw=(core/row["path"]).read_bytes()
        if blob(raw)!=row["blob"]:raise ValueError("Pinned evidence mismatch: "+entry)
    h=(core/e["spell_info_h"]["path"]).read_text()
    for declaration in e["spell_info_h"]["declarations"]:
        if declaration not in h:raise ValueError("Native declaration missing")
    defs=(core/e["shared_defines"]["path"]).read_text()
    enum=defs.split("enum SpellEffIndex",1)[1].split("MAX_SPELL_EFFECTS",1)[0]
    if [int(v) for v in re.findall(r"EFFECT_[0-9]+\\s*=\\s*([0-9]+)",enum)]!=list(range(32)):
        raise ValueError("Unexpected effect indices")
    a=e["a201"]
    header=(ROOT/a["path"]).read_bytes()
    if blob(header)!=a["blob"] or a["signature"].encode() not in header:raise ValueError("A201 evidence mismatch")
    if (core/"src/server/game/Spells/DemonCoreEffectIndexFence.h").read_bytes()!=header:raise ValueError("Installed header mismatch")
    print("Pinned native source types, A201 and license verified")

def check_build(build,logs):
    compile_log=(logs/"compile.log").read_text(errors="strict")
    required=("SpellInfo.cpp.o","PlayerbotMgr.cpp.o","Linking CXX executable src/server/worldserver/worldserver","Linking CXX executable src/server/bnetserver/bnetserver")
    found=[]
    for token in required:
        matches=[line for line in compile_log.splitlines() if token in line and (("Building CXX object" in line) if token.endswith(".o") else True)]
        if not matches:raise ValueError("Actual native build evidence missing: "+token)
        found.append(matches[-1])
    dep=subprocess.check_output(["ninja","-C",str(build),"-t","deps"],text=True,timeout=120)
    for name in ("Formulas.h","DemonCoreEffectIndexFence.h"):
        if not any(line.strip().endswith("/"+name) for line in dep.splitlines()):raise ValueError("Native build dependency absent: "+name)
    (logs/"native-build-evidence.json").write_text(json.dumps({"actual_compile_lines":found,"native_header_dependencies":["Formulas.h","DemonCoreEffectIndexFence.h"],"fixture_tests_are_not_runtime_tests":True},indent=2))
    print("Actual native translation units, headers and both server link steps verified")

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="sources":check_sources(pathlib.Path(sys.argv[2]))
    elif len(sys.argv)==4 and sys.argv[1]=="build":check_build(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]))
    else:raise SystemExit("usage: verify_native_build.py sources <core> | build <build> <logs>")
