"""Exact source visual-state regression, isolated from combat."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
ROOT = pathlib.Path(__file__).resolve().parent
M = json.loads((ROOT / "patch.json").read_text())

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def methods(raw):
    section = raw.decode("utf-8").split("class spell_mage_arcane_missiles_charges : public AuraScript", 1)[1]
    apply = section.split("void OnApply(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)", 1)[1].split("void OnRemove", 1)[0].strip()
    remove = section.split("void OnRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)", 1)[1].split("void Register", 1)[0].strip()
    return apply, remove

def main(source):
    raw = source.read_bytes()
    assert blob(raw) == M["blob"]
    old, new = M["old"].encode(), M["new"].encode()
    assert raw.count(old) == 1
    updated = raw.replace(old, new, 1)
    assert updated.count(new) == 1 and updated.replace(new, old, 1) == raw
    original_apply, original_remove = methods(raw)
    revised_apply, revised_remove = methods(updated)
    assert original_remove == revised_remove
    cpp = r"""
#include <cassert>
#include <cstdint>
#include <set>
#include <initializer_list>
using uint32 = std::uint32_t;
enum : uint32 {
    SPELL_MAGE_ARCANE_MISSILES_CHARGES=79683,
    SPELL_MAGE_ARCANE_MISSILES_VISUAL_ONE=170571,
    SPELL_MAGE_ARCANE_MISSILES_VISUAL_TWO=79808,
    SPELL_MAGE_ARCANE_MISSILES_VISUAL_THREE=170572
};
struct Aura {unsigned stack=1;unsigned GetStackAmount(){return stack;}};
struct Unit {
    Aura charge;bool active=true;unsigned casts=0;
    std::set<uint32> visuals;
    Aura* GetAura(uint32 id){assert(id==SPELL_MAGE_ARCANE_MISSILES_CHARGES);return active?&charge:nullptr;}
    bool HasAura(uint32 id){return GetAura(id)!=nullptr;}
    void RemoveAurasDueToSpell(uint32 id){visuals.erase(id);}
    void CastSpell(Unit* target,uint32 id,bool triggered){assert(target==this&&triggered);++casts;visuals.insert(id);}
};
struct Script {
    Unit* caster;Unit* GetCaster(){return caster;}
    void original() """ + original_apply + "\nvoid revised() " + revised_apply + "\nvoid remove() " + revised_remove + r"""
};
int main(){
    const uint32 ids[]={SPELL_MAGE_ARCANE_MISSILES_VISUAL_ONE,SPELL_MAGE_ARCANE_MISSILES_VISUAL_TWO,SPELL_MAGE_ARCANE_MISSILES_VISUAL_THREE};
    Unit p;Script s{&p};
    p.visuals={ids[0]};p.charge.stack=3;
    s.original();assert(p.visuals==std::set<uint32>({ids[0],ids[2]}));
    for(unsigned mask=0;mask<8;++mask)
        for(unsigned n=1;n<=3;++n){
            p.visuals.clear();
            for(unsigned i=0;i<3;++i)if(mask&(1u<<i))p.visuals.insert(ids[i]);
            p.charge.stack=n;p.casts=0;
            s.revised();assert(p.visuals==std::set<uint32>({ids[n-1]}));
            assert(p.charge.stack==n&&p.casts==1);
            s.revised();assert(p.visuals==std::set<uint32>({ids[n-1]}));
        }
    p.active=false;s.remove();assert(p.visuals.empty());
    s.revised();assert(p.visuals.empty());
    s.caster=nullptr;s.revised();s.remove();
}
"""
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "test.cpp"
        exe = pathlib.Path(d) / "test"
        path.write_text(cpp)
        subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic", str(path), "-o", str(exe)], check=True, timeout=60)
        subprocess.run([str(exe)], check=True, timeout=10)
    print("Original blob:", blob(raw))
    print("Result blob:", blob(updated))
    print("Result SHA256:", hashlib.sha256(updated).hexdigest())
    print("PASS Arcane Missiles visual reconciliation: 24 visual/stack states, repeat apply, removal, charge parity and rollback")

if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
