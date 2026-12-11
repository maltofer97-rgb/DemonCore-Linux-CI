"""Exact original/revised Bone Shield absorb handler with isolated API mocks."""
import hashlib,json,pathlib,subprocess,sys,tempfile
M=json.loads(pathlib.Path(__file__).with_name("patch.json").read_text())
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def main(root):
    raw=(root/"spell_dk.cpp").read_bytes()
    assert blob(raw)==M["blob"]
    for name,sha in M["dependencies"].items():assert blob((root/name).read_bytes())==sha
    old,new=M["old"].encode(),M["new"].encode()
    assert raw.count(old)==1
    fixed=raw.replace(old,new,1)
    assert fixed.count(new)==1 and fixed.replace(new,old,1)==raw
    cpp=r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
using int32=std::int32_t;
using uint32=std::uint32_t;
constexpr int EFFECT_0=0,EFFECT_1=1,EFFECT_4=4;
constexpr int SPELL_SCHOOL_MASK_NORMAL=1,PLAYER_FIELD_SPELL_CRIT_PERCENTAGE=1;
bool roll_chance_f(float pct){return pct>=100;}
template<class T,class U> T CalculatePct(T n,U p){return T(n*p/100);}
struct Unit;
struct AuraEffect{int amount;int GetAmount()const{return amount;}};
struct Effect{int amount;int CalcValue(Unit*)const{return amount;}};
struct SpellInfo{
    Effect base{16},tap{2};
    Effect* Effects[5]={nullptr,&tap,nullptr,nullptr,&base};
};
struct Manager{SpellInfo info;SpellInfo* GetSpellInfo(int id){assert(id==221699);return &info;}};
Manager manager;Manager* sSpellMgr=&manager;
struct DamageInfo{
    uint32 damage;int mask;
    uint32 GetDamage()const{return damage;}
    int GetSchoolMask()const{return mask;}
};
struct Unit{
    bool spectral=false,tier=false,tap=false,player=true,skeletal=false;
    int cooldown=0,charge=0;
    AuraEffect spec{25},set{-3000},skel{5};
    AuraEffect* GetAuraEffect(int id,int eff){
        assert(eff==0);
        if(id==211078)return spectral?&spec:nullptr;
        if(id==192558)return skeletal?&skel:nullptr;
        assert(id==251876);return tier?&set:nullptr;
    }
    uint32 CountPctFromMaxHealth(int p){return 10u*p;}
    float GetFloatValue(int){return 100;}
    Unit* ToPlayer(){return player?this:nullptr;}
    bool HasSpell(int id){assert(id==221699);return tap;}
    void ModifySpellCooldown(int id,int n){assert(id==49028);cooldown+=n;}
    void ModSpellChargeCooldown(int id,int n){assert(id==221699);charge+=n;}
};
using Player=Unit;
struct Base{
    Unit* target;int stacks,procDelay;int mutations=0,afterRemoval=0;SpellInfo info;
    Base(Unit* u,int n,int d):target(u),stacks(n),procDelay(d){}
    Unit* GetTarget(){return target;}
    SpellInfo* GetSpellInfo(){return &info;}
    int GetStackAmount(){return stacks;}
    void ModStackAmount(int n){
        ++mutations;if(!stacks)++afterRemoval;
        stacks=std::max(0,stacks+n);
    }
};
struct Old:Base{using Base::Base;
""" + old.decode() + r"""
};
struct New:Base{using Base::Base;
""" + new.decode() + r"""
};
int main(){
    Unit u;u.spectral=u.tap=u.tier=true;
    DamageInfo magic{300,2},physical{300,1};
    float amount=0;
    Old a(&u,5,2000);a.Absorb(nullptr,magic,amount);
    assert(a.stacks==4 && u.charge==0 && u.cooldown==0);
    Old b(&u,1,0);b.Absorb(nullptr,physical,amount);
    assert(b.stacks==0 && b.afterRemoval==1 && u.charge==4000 && u.cooldown==-6000);
    unsigned cases=0;
    for(int stacks=1;stacks<=10;++stacks)
      for(int bits=0;bits<128;++bits)
        for(uint32 damage:{0u,249u,250u,251u,500u}){
            Unit x;
            x.spectral=bits&1;x.tier=bits&2;x.tap=bits&4;x.player=bits&8;x.skeletal=bits&16;
            bool physicalHit=bits&32,ready=bits&64;
            DamageInfo hit{damage,physicalHit?1:2};
            New n(&x,stacks,ready?0:2000);
            n.Absorb(nullptr,hit,amount);
            bool extra=x.spectral&&damage>250;
            bool normal=x.player&&physicalHit&&ready;
            int spent=std::min(stacks,int(extra)+int(normal));
            assert(n.stacks==stacks-spent);
            assert(n.mutations==(spent?1:0)&&n.afterRemoval==0);
            assert(x.charge==(x.player&&x.tap?2000*spent:0));
            assert(x.cooldown==(x.player&&x.tier?-3000*spent:0));
            assert(n.procDelay==(normal?2000:ready?0:2000));
            assert(amount==CalculatePct(damage,16*(extra?2:1)+(x.skeletal?5:0)));
            ++cases;
        }
    assert(cases==6400);
}
"""
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)/"test.cpp";e=pathlib.Path(d)/"test";p.write_text(cpp)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(p),"-o",str(e)],check=True,timeout=60)
        subprocess.run([str(e)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(fixed))
    print("Result SHA256:",hashlib.sha256(fixed).hexdigest())
    print("PASS: missing and excessive cooldown credit reproduced; 6400 charge/damage/talent/set/timer states; one mutation; rollback")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
