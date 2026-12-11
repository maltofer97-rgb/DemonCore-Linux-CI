"""Verify the atomic two-file Tombstone port against pinned source."""
import hashlib,json,pathlib,subprocess,sys,tempfile
M=json.loads(pathlib.Path(__file__).with_name("patches.json").read_text())
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def main(root):
    pairs=[]
    for p in M:
        raw=(root/pathlib.Path(p["path"]).name).read_bytes()
        assert blob(raw)==p["blob"]
        old,new=p["old"].encode(),p["new"].encode()
        assert raw.count(old)==1
        fixed=raw.replace(old,new,1)
        assert fixed.count(new)==1 and fixed.replace(new,old,1)==raw
        print(p["path"],"original",blob(raw),"result",blob(fixed),"SHA256",hashlib.sha256(fixed).hexdigest())
        pairs.append((raw.decode(),fixed.decode()))
    spell=(root/"Spell.cpp").read_bytes()
    assert blob(spell)=="fc90449c65aea1dd301f156353827b477c4e55e5"
    section=spell.decode().split("SpellMissInfo Spell::DoSpellHitOnUnit(",1)[1].split("void Spell::DoTriggersOnSpellHit",1)[0]
    assert section.index("m_spellAura = Aura::TryRefreshStackOrCreate")<section.index("HandleEffects(unit, nullptr, nullptr, effectNumber, SPELL_EFFECT_HANDLE_HIT_TARGET)")
    def calc(s):
        return "void CalculateAmount("+s.split("class spell_dk_tombstone_AuraScript",1)[1].split("void CalculateAmount(",1)[1].split("void Register()",1)[0].rstrip()
    def energize(s):
        return "case 219809: // Tombstone"+s.split("case 219809: // Tombstone",1)[1].split("case 1454:",1)[0].rstrip()
    cpp=r"""
#include <cassert>
#include <cstdint>
#include <algorithm>
using uint32=std::uint32_t;
constexpr int EFFECT_0=0,EFFECT_1=1,EFFECT_2=2,EFFECT_3=3,EFFECT_4=4;
struct Unit;
struct Aura {
    int id=195181,stacks=0,custom=0;
    uint32 GetStackAmount(){return stacks;}
    void ModStackAmount(int delta){stacks=std::max(0,stacks+delta);}
    int GetCustomData(){return custom;}
    void SetCustomData(int n){custom=n;}
    int GetId(){return id;}
};
struct Effect {int value=0;int CalcValue(Unit*)const{return value;}};
struct SpellInfo {
    int Id=219809;
    Effect e[5]={{0},{2},{6},{6},{5}};
    Effect* Effects[5]={&e[0],&e[1],&e[2],&e[3],&e[4]};
};
struct AuraEffect{int GetAmount()const{return -3000;}};
struct Unit {
    Aura bones;
    bool tap=false,tier=false;
    int chargeDelta=0,cooldownDelta=0;
    AuraEffect bonus;
    Aura* GetAura(int id){assert(id==195181);return bones.stacks?&bones:nullptr;}
    int CountPctFromMaxHealth(int pct){return 100*pct;}
    Unit* ToPlayer(){return this;}
    bool HasSpell(int id){assert(id==221699);return tap;}
    AuraEffect* GetAuraEffect(int id,int effect){assert(id==251876&&effect==0);return tier?&bonus:nullptr;}
    void ModSpellChargeCooldown(int id,int d){assert(id==221699);chargeDelta+=d;}
    void ModifySpellCooldown(int id,int d){assert(id==49028);cooldownDelta+=d;}
};
using Player=Unit;
struct Manager {SpellInfo info;SpellInfo* GetSpellInfo(int id){assert(id==221699);return &info;}};
Manager mgr;Manager* sSpellMgr=&mgr;
struct Base {
    Unit* caster;
    Aura tomb{219809,0,0};
    SpellInfo info;
    explicit Base(Unit* u):caster(u){}
    Unit* GetCaster(){return caster;}
    Aura* GetAura(){return &tomb;}
    SpellInfo* GetSpellInfo(){return &info;}
};
struct Old:Base{using Base::Base;
""" + calc(pairs[0][0]) + r"""
};
struct New:Base{using Base::Base;
""" + calc(pairs[0][1]) + r"""
};
int oldEnergy(Unit* unitTarget,SpellInfo* m_spellInfo,int damage){
    switch(m_spellInfo->Id){""" + energize(pairs[1][0]) + r"""}
    return damage;
}
int newEnergy(Unit* unitTarget,SpellInfo* m_spellInfo,Aura* m_spellAura,int damage){
    switch(m_spellInfo->Id){""" + energize(pairs[1][1]) + r"""}
    return damage;
}
int main(){
    Unit u;u.bones.stacks=7;Old a(&u);float amount=0;bool recalc=false;
    a.CalculateAmount(nullptr,amount,recalc);
    assert(u.bones.stacks==2 && amount==3000);
    assert(oldEnergy(&u,&a.info,0)==120); // 12 RP, expected 30
    unsigned cases=0;
    for(int n=0;n<=10;++n)for(int flags=0;flags<4;++flags){
        Unit x;x.bones.stacks=n;x.tap=flags&1;x.tier=flags&2;
        New s(&x);float shield=0;
        s.CalculateAmount(nullptr,shield,recalc);
        int spent=std::min(n,5);
        assert(x.bones.stacks==n-spent);
        assert(shield==spent*600);
        assert(x.chargeDelta==(x.tap?2000*spent:0));
        assert(x.cooldownDelta==(x.tier?-3000*spent:0));
        assert(newEnergy(&x,&s.info,&s.tomb,60)==60*spent);
        assert(newEnergy(&x,&s.info,&s.tomb,60)==0); // no duplicate reward
        assert(newEnergy(&x,&s.info,nullptr,60)==0);
        x.bones.stacks=3;
        s.CalculateAmount(nullptr,shield,recalc);
        assert(newEnergy(&x,&s.info,&s.tomb,60)==180);
        ++cases;
    }
    assert(cases==44);
}
""";
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)/"test.cpp";e=pathlib.Path(d)/"test";p.write_text(cpp)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(p),"-o",str(e)],check=True,timeout=60)
        subprocess.run([str(e)],check=True,timeout=10)
    print("PASS: original post-consumption undergrant, 44 stack/talent/tier states, reapply, single reward, missing aura, exact rollback")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
