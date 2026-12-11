"""Run exact Ravager handler and native spell constants in an isolated fixture."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
M=json.loads(pathlib.Path(__file__).with_name("patch.json").read_text())

def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def extract(raw):
    text=raw.decode()
    constants=[line.strip().rstrip(",") for line in text.splitlines()
               if "SPELL_WARRIOR_RAVAGER_" in line and "=" in line and line.strip().startswith("SPELL_WARRIOR_")]
    constants += [line.strip().rstrip(",") for line in text.splitlines()
                  if line.strip().startswith("SPELL_WARRIOR_") and "SPECIALIZATION" in line and "= 137048" in line]
    section=text.split("class spell_warr_ravager_cast : public SpellScript",1)[1]
    method="void HandleDummy("+section.split("void HandleDummy(",1)[1].split("void Register()",1)[0].strip()
    return "enum : uint32 {"+",\n".join(constants)+"};\n"+method

def main(source):
    raw=source.read_bytes()
    assert blob(raw)==M["blob"]
    updated=raw
    for e in M["edits"]:
        old,new=e["old"].encode(),e["new"].encode()
        assert updated.count(old)==1
        updated=updated.replace(old,new,1)
    restored=updated
    for e in reversed(M["edits"]):
        old,new=e["old"].encode(),e["new"].encode()
        assert restored.count(new)==1
        restored=restored.replace(new,old,1)
    assert restored==raw
    cpp=r"""
#include <cassert>
#include <cstdint>
using uint32=std::uint32_t;
using SpellEffIndex=int;
struct WorldLocation {float GetPositionX()const{return 1;}float GetPositionY()const{return 2;}float GetPositionZ()const{return 3;}};
struct SpellInfo {uint32 Id=0;};
struct Unit {
    bool protection=false;
    int summons=0,parries=0;
    bool HasAura(uint32 id){assert(id==137048);return protection;}
    void CastSpell(float x,float y,float z,uint32 id,bool triggered){
        assert(x==1&&y==2&&z==3&&id==227876&&triggered);++summons;
    }
    void CastSpell(Unit* target,uint32 id,bool triggered){
        assert(target==this&&id==227744&&triggered);++parries;
    }
};
struct Base {
    Unit unit;
    SpellInfo info;
    WorldLocation location;
    bool dest=false;
    WorldLocation const* GetExplTargetDest(){return dest?&location:nullptr;}
    Unit* GetCaster(){return &unit;}
    SpellInfo* GetSpellInfo(){return &info;}
};
struct Original:Base {
""" + extract(raw) + r"""
};
struct Revised:Base {
""" + extract(updated) + r"""
};
int main(){
    for(uint32 spell:{152277u,228920u,1u})
      for(int spec=0;spec<2;++spec)
        for(int dest=0;dest<2;++dest){
            Original a; Revised b;
            a.info.Id=b.info.Id=spell;
            a.unit.protection=b.unit.protection=spec;
            a.dest=b.dest=dest;
            a.HandleDummy(1);b.HandleDummy(1);
            assert(a.unit.summons==dest&&b.unit.summons==dest);
            assert(a.unit.parries==int(spell==152277&&spec));
            assert(b.unit.parries==int(spell==228920&&spec));
        }
}
"""
    cpp=cpp.replace("#include <cassert>","#include <cassert>\n#include <initializer_list>")
    with tempfile.TemporaryDirectory() as d:
        path=pathlib.Path(d)/"test.cpp"
        exe=pathlib.Path(d)/"test"
        path.write_text(cpp)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(path),"-o",str(exe)],check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(updated))
    print("Result SHA256:",hashlib.sha256(updated).hexdigest())
    print("PASS: 12 spell/spec/destination cases, original misrouting reproduced, summon parity and exact rollback")

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]))
