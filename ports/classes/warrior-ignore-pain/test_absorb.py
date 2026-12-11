"""Compile original and corrected native Ignore Pain callback."""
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
    part=raw.decode().split("class spell_warr_ignore_pain : public AuraScript",1)[1]
    return "void Absorb("+part.split("void Absorb(",1)[1].split("void Register()",1)[0].rstrip()

def main(root):
    raw=(root/"spell_warrior.cpp").read_bytes()
    unit=(root/"Unit.cpp").read_bytes()
    assert blob(raw)==M["blob"] and blob(unit)==M["dependency"]["Unit.cpp"]
    assert b"float currentAbsorb = absorbAurEff->GetAmount();" in unit
    assert b"CallScriptEffectAbsorbHandlers(absorbAurEff, aurApp, dmgInfo, currentAbsorb, defaultPrevented);" in unit
    assert b"currentAbsorb = RoundToInterval(currentAbsorb, 0.f, float(dmgInfo.GetDamage()));" in unit
    old,new=M["old"].encode(),M["new"].encode()
    assert raw.count(old)==1
    updated=raw.replace(old,new,1)
    assert updated.count(new)==1 and updated.replace(new,old,1)==raw
    cpp=r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
using uint32=std::uint32_t;
constexpr int EFFECT_1=1;
template<class T,class U> T CalculatePct(T base,U pct){return T(base*pct/100.0f);}
struct AuraEffect {float amount;float GetAmount()const{return amount;}};
struct DamageInfo {uint32 damage;uint32 GetDamage()const{return damage;}};
struct Effect {float BasePoints=90;};
struct SpellInfo {Effect e;Effect* Effects[2]={nullptr,&e};};
struct Base {SpellInfo info;SpellInfo* GetSpellInfo(){return &info;}};
struct Original:Base {
""" + extract(raw) + r"""
};
struct Revised:Base {
""" + extract(updated) + r"""
};
template<class Script> float run(Script& s,float pool,uint32 damage){
    AuraEffect aura{pool};DamageInfo dmg{damage};float current=std::max(pool,0.f);
    s.Absorb(&aura,dmg,current);
    return std::clamp(current,0.f,float(damage)); // native core's post-hook clamp
}
int main(){
    Original original;Revised revised;
    assert(run(original,950,1000)==950);
    assert(run(revised,950,1000)==900);
    unsigned cases=0;
    for(uint32 damage=0;damage<=1000;damage+=10){
        for(uint32 pool=0;pool<=1100;pool+=5){
            float cap=float(CalculatePct(damage,90.f));
            float amount=run(revised,float(pool),damage);
            assert(amount==std::min(float(pool),cap));
            assert(amount<=pool && amount<=cap);
            ++cases;
        }
    }
    assert(cases==22321);
    // Two sequential hits: first leaves 50 capacity, second uses that remainder.
    float pool=950;
    pool-=run(revised,pool,1000);
    assert(pool==50);
    pool-=run(revised,pool,100);
    assert(pool==0);
    for(float pct:{0.f,50.f,90.f,100.f}){
        revised.info.e.BasePoints=pct;
        assert(run(revised,950,1000)==std::min(950.f,float(CalculatePct(1000u,pct))));
    }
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
    print("PASS: original overabsorb reproduced, 22321 damage/pool cases, sequential depletion, data-driven percentage and rollback")

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]))
