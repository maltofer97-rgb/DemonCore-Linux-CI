"""Exact source regression for the Bone Shield removal hook and Ossuary state."""
import hashlib,json,pathlib,subprocess,sys,tempfile
M=json.loads(pathlib.Path(__file__).with_name("patch.json").read_text())
def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def section(raw):
    return raw.decode().split("class spell_dk_bone_shield_AuraScript",1)[1].split("AuraScript* GetAuraScript()",1)[0]
def method(s,start,end):
    return start+s.split(start,1)[1].split(end,1)[0].rstrip()
def main(root):
    raw=(root/"spell_dk.cpp").read_bytes()
    assert blob(raw)==M["blob"]
    for name,sha in M["dependencies"].items():
        assert blob((root/name).read_bytes())==sha
    core=(root/"SpellAuras.cpp").read_text()
    assert "else if (stackAmount <= 0)" in core and "Remove(removeMode);" in core
    effects=(root/"SpellAuraEffects.cpp").read_text()
    assert "CallScriptEffectRemoveHandlers" in effects
    old,new=M["old"].encode(),M["new"].encode()
    assert raw.count(old)==1
    fixed=raw.replace(old,new,1)
    assert fixed.count(new)==1 and fixed.replace(new,old,1)==raw
    before,after=section(raw),section(fixed)
    assert "OnEffectRemove +=" not in before
    assert "OnEffectRemove += AuraEffectRemoveFn(spell_dk_bone_shield_AuraScript::OnRemove, EFFECT_0, SPELL_AURA_SCHOOL_ABSORB, AURA_EFFECT_HANDLE_REAL);" in after
    # The original class has no real-removal callback. The extracted apply and
    # new removal callbacks run with a minimal model of the native dispatch.
    apply=method(before,"void OnStackChange(","void OnUpdate").replace("AuraEffect const* aurEff","AuraEffect const* /*aurEff*/",1)
    assert method(after,"void OnStackChange(","void OnUpdate").replace("AuraEffect const* aurEff","AuraEffect const* /*aurEff*/",1)==apply
    remove=method(after,"void OnRemove(","void Register()")
    cpp=r"""
#include <cassert>
constexpr int EFFECT_0=0;
using AuraEffectHandleModes=int;
struct AuraEffect{int GetAmount()const{return 5;}};
struct Unit{
    bool talent=true,discount=false;
    int casts=0,removes=0;
    AuraEffect threshold;
    AuraEffect* GetAuraEffect(int id,int eff){assert(id==219786&&eff==0);return talent?&threshold:nullptr;}
    bool HasAura(int id){assert(id==219788);return discount;}
    void CastSpell(Unit* self,int id,bool triggered){assert(self==this&&id==219788&&triggered);discount=true;++casts;}
    void RemoveAurasDueToSpell(int id){assert(id==219788);discount=false;++removes;}
};
struct Script{
    Unit* unit;
    int stacks=0;
    Unit* GetTarget(){return unit;}
    int GetStackAmount(){return stacks;}
""" + apply + "\n" + remove + r"""
};
int main(){
    Unit u;Script s{&u,8};
    s.OnStackChange(nullptr,1);assert(u.discount);
    // Original removal dispatch has no registered callback.
    assert(u.discount);
    s.OnRemove(nullptr,1);assert(!u.discount);
    for(int stacks=0;stacks<=10;++stacks)
      for(int talent=0;talent<2;++talent)
        for(int existing=0;existing<2;++existing){
          u.talent=talent;u.discount=existing;s.stacks=stacks;
          s.OnStackChange(nullptr,1);
          assert(u.discount==(talent?stacks>=5:bool(existing)));
          s.OnRemove(nullptr,1);assert(!u.discount);
          s.OnRemove(nullptr,1);assert(!u.discount);
        }
    u.talent=true;s.stacks=5;s.OnStackChange(nullptr,1);assert(u.discount);
    s.stacks=4;s.OnStackChange(nullptr,1);assert(!u.discount);
    s.stacks=5;s.OnStackChange(nullptr,1);assert(u.discount);
    s.OnRemove(nullptr,1);assert(!u.discount);
    s.OnStackChange(nullptr,1);assert(u.discount);
    s.unit=nullptr;s.OnRemove(nullptr,1);
}
"""
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)/"test.cpp";e=pathlib.Path(d)/"test";p.write_text(cpp)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(p),"-o",str(e)],check=True,timeout=60)
        subprocess.run([str(e)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(fixed))
    print("Result SHA256:",hashlib.sha256(fixed).hexdigest())
    print("PASS: missing real-removal hook, 44 stack/talent/discount states, threshold, repeat removal, reapply, null target and rollback")
if __name__=="__main__": main(pathlib.Path(sys.argv[1]))
