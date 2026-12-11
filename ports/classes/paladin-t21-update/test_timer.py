"""Run the exact T21 native update handler against deterministic aura states."""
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
    part=raw.decode().split("class spell_pal_t21_prot : public AuraScript",1)[1]
    return part.split("PrepareAuraScript(spell_pal_t21_prot);",1)[1].split("void OnRemove",1)[0].strip()

def main(source):
    raw=source.read_bytes()
    assert blob(raw)==M["blob"]
    old,new=M["old"].encode(),M["new"].encode()
    assert raw.count(old)==1
    updated=raw.replace(old,new,1)
    assert updated.count(new)==1 and updated.replace(new,old,1)==raw
    cpp=r"""
#include <cassert>
#include <cstdint>
#include <limits>
#include <vector>
using int32=std::int32_t;
using uint32=std::uint32_t;
constexpr int EFFECT_0=0;
template<class T,class U> float CalculatePct(T base,U pct){return base*pct/100.0f;}
struct Unit;
struct AuraEffect {float amount=100;float GetAmount() const{return amount;}};
struct Effect {float CalcValue(Unit*)const{return 10;}};
struct SpellInfo {Effect effect;Effect* Effects[1]={&effect};};
struct Unit {
    bool four=false,shield=false;
    AuraEffect bonus;
    std::vector<float> casts;
    AuraEffect const* GetAuraEffect(int id,int eff){assert(id==251870&&eff==0);return four?&bonus:nullptr;}
    bool HasAura(int id){assert(id==132403);return shield;}
    void CastCustomSpell(Unit* target,int id,float* bp,void*,void*,bool triggered){
        assert(target==this&&id==253331&&triggered);casts.push_back(*bp);
    }
};
struct Base {
    Unit* caster;
    SpellInfo info;
    explicit Base(Unit* u):caster(u){}
    Unit* GetCaster(){return caster;}
    SpellInfo* GetSpellInfo(){return &info;}
};
struct Original:Base {using Base::Base;
""" + extract(raw) + r"""
};
struct Revised:Base {using Base::Base;
""" + extract(updated) + r"""
};
int main(){
    Unit u;u.four=true;
    Original a(&u);
    a.OnUpdate(1000);assert(u.casts.size()==1&&u.casts.back()==20);
    u.shield=true;a.OnUpdate(1000);assert(u.casts.size()==1); // stale bonus
    u.casts.clear();Original b(&u);
    b.OnUpdate(1001);b.OnUpdate(1);b.OnUpdate(1);
    assert(u.casts.size()==3); // repeated casts below interval
    for(int bits=0;bits<4;++bits){
        u.casts.clear();u.four=bits&1;u.shield=bits&2;
        Revised r(&u);
        r.OnUpdate(0);r.OnUpdate(999);assert(u.casts.empty());
        r.OnUpdate(1);assert(u.casts.size()==1);
        assert(u.casts.back()==(u.four&&!u.shield?20:10));
        u.shield=!u.shield;
        r.OnUpdate(400);r.OnUpdate(599);assert(u.casts.size()==1);
        r.OnUpdate(1);assert(u.casts.size()==2);
        assert(u.casts.back()==(u.four&&!u.shield?20:10));
        u.four=!u.four;r.OnUpdate(1001);assert(u.casts.size()==3);
        assert(u.casts.back()==(u.four&&!u.shield?20:10));
        r.OnUpdate(1);assert(u.casts.size()==3);
        r.OnUpdate(std::numeric_limits<uint32>::max());assert(u.casts.size()==4);
        r.OnUpdate(0);assert(u.casts.size()==4);
    }
    u.casts.clear();Revised r(nullptr);
    r.OnUpdate(1000);assert(u.casts.empty());
    r.caster=&u;r.OnUpdate(1000);assert(u.casts.size()==1);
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
    print("PASS: exact-zero stall, overshoot repeat, four bonus states, transitions, large diff, missing caster recovery and rollback")

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]))
