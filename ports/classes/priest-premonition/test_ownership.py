"""Isolate the exact Premonition loop and real Unit aura ownership lookup."""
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
    s=raw.decode().split("class spell_pri_premonition_pvp_SpellScript",1)[1]
    return "for (std::vector<TargetInfoPtr>::iterator ihit"+s.split("for (std::vector<TargetInfoPtr>::iterator ihit",1)[1].split("if (!count)",1)[0].rstrip()

def main(root):
    raw=(root/"spell_priest.cpp").read_bytes()
    unit=(root/"Unit.cpp").read_bytes()
    assert blob(raw)==M["blob"] and blob(unit)==M["dependency"]["Unit.cpp"]
    old,new=M["old"].encode(),M["new"].encode()
    assert raw.count(old)==1
    updated=raw.replace(old,new,1)
    assert updated.count(new)==1 and updated.replace(new,old,1)==raw
    start="AuraApplication * Unit::GetAuraApplication("
    native=start+unit.decode().split(start,1)[1].split("AuraApplication * Unit::GetAuraApplicationOfRankedSpell",1)[0].rstrip()
    cpp=r"""
#include <cassert>
#include <cstdint>
#include <map>
#include <memory>
#include <vector>
using uint32=std::uint32_t;
using int32=std::int32_t;
constexpr int EFFECT_0=0;
struct ObjectGuid {
    int value=0;
    bool IsEmpty() const{return value==0;}
    bool operator==(ObjectGuid other) const{return value==other.value;}
};
struct Aura {
    ObjectGuid owner;
    int32 duration=10000;
    uint32 GetEffectMask() const{return 2;}
    ObjectGuid GetCasterGUID() const{return owner;}
    ObjectGuid GetCastItemGUID() const{return {};}
    int32 GetDuration() const{return duration;}
    void SetDuration(int32 d){duration=d;}
};
struct AuraApplication {
    Aura* aura;
    Aura* GetBase() const{return aura;}
};
using AuraApplicationMap=std::multimap<uint32,std::shared_ptr<AuraApplication>>;
struct Unit {
    ObjectGuid guid;
    AuraApplicationMap m_appliedAuras;
    ObjectGuid GetGUID() const{return guid;}
    AuraApplication* GetAuraApplication(uint32,ObjectGuid={},ObjectGuid={},uint32=0,AuraApplication* =nullptr) const;
    Aura* GetAura(uint32,ObjectGuid={},ObjectGuid={},uint32=0) const;
};
""" + native + r"""
struct TargetInfo {uint32 effectMask;ObjectGuid targetGUID;};
using TargetInfoPtr=std::shared_ptr<TargetInfo>;
struct ObjectAccessor {
    static Unit* member;
    static Unit* GetUnit(Unit&,ObjectGuid){return member;}
};
Unit* ObjectAccessor::member=nullptr;
uint32 original(Unit* caster,std::vector<TargetInfoPtr>* memberList,int32 duration){
    uint32 count=0;
""" + extract(raw) + r"""
    return count;
}
uint32 revised(Unit* caster,std::vector<TargetInfoPtr>* memberList,int32 duration){
    uint32 count=0;
""" + extract(updated) + r"""
    return count;
}
int main(){
    Unit caster{{1},{}},member{{3},{}};
    Aura own{{1},10000},foreign{{2},10000};
    std::vector<TargetInfoPtr> targets={std::make_shared<TargetInfo>(TargetInfo{1,{3}})};
    member.m_appliedAuras.emplace(194384,std::make_shared<AuraApplication>(AuraApplication{&foreign}));
    member.m_appliedAuras.emplace(194384,std::make_shared<AuraApplication>(AuraApplication{&own}));
    ObjectAccessor::member=&member;
    assert(original(&caster,&targets,3000)==1);
    assert(foreign.duration==13000 && own.duration==10000);
    for(int bits=0;bits<16;++bits){
        bool hasOwn=bits&1,hasForeign=bits&2,resolves=bits&4,effect=bits&8;
        own.duration=foreign.duration=10000;
        member.m_appliedAuras.clear();
        if(hasForeign)member.m_appliedAuras.emplace(194384,std::make_shared<AuraApplication>(AuraApplication{&foreign}));
        if(hasOwn)member.m_appliedAuras.emplace(194384,std::make_shared<AuraApplication>(AuraApplication{&own}));
        ObjectAccessor::member=resolves?&member:nullptr;
        targets[0]->effectMask=effect?1:2;
        uint32 expected=hasOwn&&resolves&&effect;
        assert(revised(&caster,&targets,3000)==expected);
        assert(own.duration==10000+3000*int(expected));
        assert(foreign.duration==10000);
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
    print("PASS: foreign-first reproduction, 16 ownership/target/mask cases and rollback")

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]))
