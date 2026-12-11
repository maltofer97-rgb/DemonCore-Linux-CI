"""Exact-source gameplay duration fixture; no live realm or client data."""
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

def handler(raw):
    scope = raw.decode("utf-8").split("class spell_warl_drain_soul : public SpellScriptLoader", 1)[1]
    return scope.split("void OnTick(AuraEffect const* /*aurEff*/)", 1)[1].split("void Register()", 1)[0].strip()

def main(source):
    raw = source.read_bytes()
    assert blob(raw) == M["blob"]
    old, new = M["old"].encode(), M["new"].encode()
    assert raw.count(old) == 1
    updated = raw.replace(old, new, 1)
    assert updated.count(new) == 1 and updated.replace(new, old, 1) == raw
    cpp = r"""
#include <cassert>
#include <cstdint>
#include <cstddef>
#include <map>
#include <algorithm>
#include <array>
using int32 = std::int32_t;
constexpr int EFFECT_0=0, AURA_ATTR_REAPPLIED_AURA=1;
struct AuraEffect {float amount=0;float GetAmount(){return amount;}};
struct Mask {
    int kind;
    bool HasFlag(int flag) const {return flag==1026&&kind==1;}
    bool HasFlag(int a,int b) const {return a==0&&b==256&&kind==2;}
};
struct SpellInfo {struct {Mask SpellClassMask;} ClassOptions;};
struct Aura {
    int32 duration, maximum; unsigned owner; SpellInfo info; unsigned edits=0;
    int32 GetDuration(){return duration;}
    int32 GetMaxDuration(){return maximum;}
    unsigned GetCasterGUID(){return owner;}
    SpellInfo const* GetSpellInfo(){return &info;}
    void SetDuration(int32 d){duration=d;++edits;}
    void SetMaxDuration(int32 d){maximum=d;}
    void SetAuraAttribute(int){}
};
struct Application {Aura* a;Aura* GetBase(){return a;}};
struct Unit {
    using AuraApplicationMap=std::map<int,Application*>;
    AuraApplicationMap auras;
    unsigned guid=1;bool talented=true;AuraEffect bonus{1000};
    AuraEffect* GetAuraEffect(unsigned id,int){return talented&&id==212371?&bonus:nullptr;}
    unsigned GetGUID(){return guid;}
    AuraApplicationMap const& GetAppliedAuras(){return auras;}
};
struct Script {
    Unit* caster; Unit* victim;
    Unit* GetCaster(){return caster;}
    Unit* GetUnitOwner(){return victim;}
    void revised() """ + handler(updated) + r"""
};
Aura aura(int32 d,int32 max,unsigned owner,int kind){return {d,max,owner,{{{kind}}},0};}
int main(){
    Unit caster,victim;Script script{&caster,&victim};
    std::array<int,3> order{0,1,2};
    do {
        auto a=aura(1500,8000,1,2),b=aura(2000,8000,1,2),c=aura(5000,8000,1,2);
        auto foreign=aura(100,8000,2,2),other=aura(2500,8000,1,1);
        std::array<Application,5> apps{{{&a},{&b},{&c},{&foreign},{&other}}};
        victim.auras.clear();
        for(int i=0;i<3;++i)victim.auras[i]=&apps[order[i]];
        victim.auras[3]=&apps[3];victim.auras[4]=&apps[4];
        script.revised();
        assert(a.duration==2500&&a.edits==1);
        assert(b.duration==2000&&b.edits==0&&c.duration==5000&&c.edits==0);
        assert(foreign.duration==100&&foreign.edits==0);
        assert(other.duration==3500&&other.edits==1);
    } while(std::next_permutation(order.begin(),order.end()));
    auto a=aura(7500,8000,1,2),b=aura(7500,8000,1,2);
    Application x{&a},y{&b};victim.auras={{0,&x},{1,&y}};
    script.revised();assert(a.duration==8000&&a.edits==1&&b.edits==0);
    caster.talented=false;script.revised();assert(a.edits==1&&b.edits==0);
    caster.talented=true;victim.auras.clear();script.revised();
    script.victim=nullptr;script.revised();script.caster=nullptr;script.revised();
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
    print("PASS Rot and Decay: shortest own aura in six orders, one extension, cap, stable tie, other aura parity, absent talent/targets, rollback")

if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
