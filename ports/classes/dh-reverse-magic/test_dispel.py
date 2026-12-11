"""Run the exact native dispel mask and native aura selection in isolation."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

M = json.loads(pathlib.Path(__file__).with_name("patch.json").read_text())

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def extract(raw, start, end):
    return start + raw.decode("utf-8").split(start, 1)[1].split(end, 1)[0].rstrip()

def mask(raw):
    section = raw.decode("utf-8").split("class spell_dh_reverse_magic_SpellScript", 1)[1].split("void Register() override", 1)[0]
    return next(x.strip() for x in section.splitlines() if "uint32 dispelMask =" in x)

def main(root):
    raw = (root / "spell_dh.cpp").read_bytes()
    assert blob(raw) == M["blob"]
    dependencies = {}
    for name, sha in M["dependencies"].items():
        dependencies[name] = (root / name).read_bytes()
        assert blob(dependencies[name]) == sha, name
    old, new = M["old"].encode(), M["new"].encode()
    assert raw.count(old) == 1
    updated = raw.replace(old, new, 1)
    assert updated.count(new) == 1 and updated.replace(new, old, 1) == raw
    assert mask(raw) == M["old"].strip() and mask(updated) == M["new"].strip()
    enums = extract(dependencies["SharedDefines.h"], "enum DispelType\n", "//To all Immune system")
    masks = extract(dependencies["SpellInfo.cpp"], "uint32 SpellInfo::GetDispelMask() const", "uint32 SpellInfo::GetMechanicMask")
    select = extract(dependencies["Unit.cpp"], "void Unit::GetDispellableAuraList(", "bool Unit::HasAuraEffect")
    cpp = r"""
#include <cassert>
#include <cstdint>
#include <list>
#include <map>
#include <utility>
using uint32 = std::uint32_t;
using uint16 = std::uint16_t;
using uint8 = std::uint8_t;
""" + enums + r"""
constexpr int SPELL_ATTR7_DISPEL_CHARGES=1;
struct SpellInfo {
    struct {DispelType DispelTypeValue=DISPEL_NONE;} unused;
    struct Category {::DispelType DispelType=DISPEL_NONE;} Categories;
    bool useCharges=false;
    uint32 GetDispelMask() const;
    static uint32 GetDispelMask(DispelType);
    bool HasAttribute(int id) const {assert(id==SPELL_ATTR7_DISPEL_CHARGES);return useCharges;}
};
struct AuraApplication {bool positive=false;bool IsPositive() const {return positive;}};
struct Aura {
    SpellInfo info;
    AuraApplication app;
    bool passive=false, applied=true;
    uint8 stacks=1, charges=1;
    uint32 id=100;
    AuraApplication* GetApplicationOfTarget(int){return applied?&app:nullptr;}
    bool IsPassive() const {return passive;}
    SpellInfo const* GetSpellInfo() const {return &info;}
    uint32 GetId() const {return id;}
    uint8 GetCharges() const {return charges;}
    uint8 GetStackAmount() const {return stacks;}
};
using AuraMap=std::multimap<uint32,Aura*>;
using DispelChargesList=std::list<std::pair<Aura*,uint8>>;
struct Unit {
    AuraMap auras;
    bool friendly=true;
    AuraMap const& GetOwnedAuras() const {return auras;}
    int GetGUID() const {return 1;}
    bool IsFriendlyTo(Unit*) const {return friendly;}
    void GetDispellableAuraList(Unit*,uint32,DispelChargesList&);
};
""" + masks + "\n" + select + "\nuint32 originalMask(){ " + mask(raw) + " return dispelMask;}\nuint32 revisedMask(){ " + mask(updated) + r""" return dispelMask;}
int main(){
    Unit caster,target;
    Aura a;
    target.auras.emplace(a.id,&a);
    for(int type=DISPEL_NONE;type<=DESPEL_OLD_UNUSED;++type)
      for(int bits=0;bits<64;++bits){
        a.info.Categories.DispelType=static_cast<DispelType>(type);
        a.app.positive=bits&1;
        a.passive=bits&2;
        a.applied=bits&4;
        a.info.useCharges=bits&8;
        a.charges=(bits&16)?3:0;
        a.stacks=(bits&32)?2:0;
        DispelChargesList original,revised;
        target.GetDispellableAuraList(&caster,originalMask(),original);
        target.GetDispellableAuraList(&caster,revisedMask(),revised);
        bool eligible=a.applied&&!a.passive&&(a.info.useCharges?a.charges:a.stacks);
        if(type==DISPEL_POISON){
          assert(original.empty()==!eligible);
          assert(revised.empty());
        } else {
          assert(original==revised);
          if(type==DISPEL_MAGIC)assert(revised.empty()==!(eligible&&!a.app.positive));
        }
      }
    assert(originalMask()!=(revisedMask()));
}
"""
    with tempfile.TemporaryDirectory() as d:
        path=pathlib.Path(d)/"test.cpp"
        exe=pathlib.Path(d)/"test"
        path.write_text(cpp)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(path),"-o",str(exe)],check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(updated))
    print("Result SHA256:",hashlib.sha256(updated).hexdigest())
    print("PASS: 768 exact native selection cases, magic parity, poison exclusion and rollback")

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]))
