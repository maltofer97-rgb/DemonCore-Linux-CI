"""Exact-source talent replacement preflight fixture; not a live realm."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile
ROOT=pathlib.Path(__file__).resolve().parent
M=json.loads((ROOT/"patch.json").read_text())
def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def transform(raw):
    if blob(raw)!=M["blob"]:raise ValueError("Pinned blob mismatch")
    result=raw
    for edit in M["edits"]:
        old,new=edit["old"].encode(),edit["new"].encode()
        if not old or old==new or result.count(old)!=1:raise ValueError("Anchor mismatch")
        result=result.replace(old,new,1)
    restored=result
    for edit in reversed(M["edits"]):
        old,new=edit["old"].encode(),edit["new"].encode()
        if restored.count(new)!=1:raise ValueError("Rollback mismatch")
        restored=restored.replace(new,old,1)
    if restored!=raw:raise ValueError("Rollback identity")
    return result
DECL=r"""
#include <cassert>
#include <cstdint>
#include <vector>
#include <set>
#include <map>
#include <array>
using uint8=std::uint8_t;using uint16=std::uint16_t;using uint32=std::uint32_t;
constexpr unsigned MAX_TALENT_COLUMNS=3,MAX_TALENT_TIERS=7;
constexpr int PLAYER_FIELD_CURRENT_SPEC_ID=0,PLAYER_FIELD_MAX_TALENT_TIERS=1;
constexpr int PLAYER_FIELD_PLAYER_FLAGS=2,PLAYER_FLAGS_RESTING=3,UNIT_FIELD_FLAGS_2=4,UNIT_FLAG2_ALLOW_CHANGING_TALENTS=5;
constexpr uint32 ChallengersBurden=1,SPEC_HUNTER_BEASTMASTER=253;
namespace ChallengeSpells { constexpr uint32 ChallengersBurden=1; }
namespace WorldPackets {namespace Talent {
enum class LearnTalentReasons {CantRemoveTalent,CantDoThatRightNow,AffectingCombat,ChallengeModeActive,NotEnoughTalentInPrimaryTree,RestArea};
struct Data {uint32 SpecID=0;std::vector<uint32> TalentIDs;LearnTalentReasons Reason{};};
struct LearnTalentFailed {Data Talent;auto Write(){return Talent.Reason;}};
struct LearnPvPTalentFailed {Data PvPTalent;auto Write(){return PvPTalent.Reason;}};
}}
struct TalentEntry{uint32 ID,SpellID,SpecID,ClassID,TierID,ColumnIndex;};
struct PvpTalentEntry{uint32 SpellID,SpecID,ClassID,TierID,OverrideSpellID;};
template<class T> struct Store {std::map<uint32,T> entries;T const* LookupEntry(uint32 id){auto it=entries.find(id);return it==entries.end()?nullptr:&it->second;}};
Store<TalentEntry> sTalentStore;Store<PvpTalentEntry> sPvpTalentStore;
struct DB2 {
    std::vector<TalentEntry const*> _talentByPos[13][7][3];
    std::vector<PvpTalentEntry const*> pvp[3];
    uint32 GetRequiredHonorLevelForPvpTalent(PvpTalentEntry const*){return 0;}
    auto GetPvpTalentByPosition(uint32,uint32,uint32 c){return pvp[c];}
} sDB2Manager;
struct SpellInfo{};
struct Player;
struct SpellMgr {
    bool found=true,valid=true;SpellInfo info;
    SpellInfo const* GetSpellInfo(uint32){return found?&info:nullptr;}
    static bool IsSpellValid(SpellInfo const*,Player*,bool);
} mgr;
SpellMgr* sSpellMgr=&mgr;
bool SpellMgr::IsSpellValid(SpellInfo const*,Player*,bool){return mgr.valid;}
struct Pet{void RemoveAurasDueToSpell(uint32){}};
#define TC_LOG_DEBUG(...) ((void)0)
#define TC_LOG_ERROR(...) ((void)0)
#define TC_LOG_INFO(...) ((void)0)
struct Player {
    bool challenge=false,rest=true,pvpRules=true,dead=false,combat=false;
    unsigned removes=0,learns=0,overrides=0,adds=0;
    std::set<uint32> talents,pvp,spells,cooldowns;
    struct {uint32 HonorLevel=100;} m_honorInfo;
    WorldPackets::Talent::LearnTalentReasons reason{};
    void SendDirectMessage(WorldPackets::Talent::LearnTalentReasons r){reason=r;}
    uint32 GetUInt32Value(int f){return f==PLAYER_FIELD_CURRENT_SPEC_ID?71:7;}
    bool isDead(){return dead;}bool isInCombat(){return combat;}
    bool HasAura(uint32){return challenge;}uint32 getClass(){return 1;}
    uint8 GetActiveTalentGroup(){return 0;}uint32 GetPrestigeLevel(){return 0;}
    bool HasFlag(int,int){return rest;}
    bool HasTalent(uint32 id,uint8){return talents.count(id);}
    bool HasPvPTalent(uint32 id){return pvp.count(id);}
    bool HasSpellCooldown(uint32 id){return cooldowns.count(id);}
    bool HasSpell(uint32 id){return spells.count(id);}
    void RemoveTalent(TalentEntry const* t){++removes;talents.erase(t->ID);spells.erase(t->SpellID);}
    void RemovePvPTalent(uint32 id,uint8,bool,bool){++removes;pvp.erase(id);spells.erase(id);}
    bool AddTalent(TalentEntry const* t,uint8,bool){if(!mgr.found||!mgr.valid)return false;++adds;talents.insert(t->ID);return true;}
    bool AddPvPTalent(PvpTalentEntry const* t,uint8){if(!mgr.found||!mgr.valid)return false;++adds;pvp.insert(t->SpellID);return true;}
    void learnSpell(uint32 id,bool){++learns;spells.insert(id);}
    void AddOverrideSpell(uint32,uint32){++overrides;}
    bool HasPvpRulesEnabled(){return pvpRules;}
    uint32 GetSpecializationId(){return 71;}uint32 GetEffectiveLevel(){return 110;}
    Pet* GetPet(){return nullptr;}
    bool LearnTalent(uint32);bool LearnTalentOriginal(uint32);
    bool LearnPvpTalent(uint16);bool LearnPvpTalentOriginal(uint16);
};
"""
TEST=r"""
void setup(){
    mgr=SpellMgr{};sDB2Manager=DB2{};
    sTalentStore.entries={{1,{1,101,71,1,0,0}},{2,{2,102,71,1,0,1}},{3,{3,103,71,1,0,2}}};
    sPvpTalentStore.entries={{1,{201,71,1,0,0}},{2,{202,71,1,0,0}},{3,{203,71,1,0,300}}};
    for(unsigned i=0;i<3;++i){
        sDB2Manager._talentByPos[1][0][i].push_back(&sTalentStore.entries.at(i+1));
        sDB2Manager.pvp[i].push_back(&sPvpTalentStore.entries.at(i+1));
    }
}
Player player(bool two=false){
    Player p;p.talents={1};p.pvp={201};p.spells={101,201};
    if(two){p.talents.insert(2);p.pvp.insert(202);p.spells.insert(102);p.spells.insert(202);}
    return p;
}
void same(Player const& a,Player const& b){assert(a.talents==b.talents&&a.pvp==b.pvp&&a.spells==b.spells&&a.removes==b.removes&&a.learns==b.learns&&a.adds==b.adds&&a.overrides==b.overrides);}
int main(){
    setup();
    auto old=player(),p=player();old.challenge=p.challenge=true;
    assert(!old.LearnPvpTalentOriginal(3)&&old.removes==1&&!old.pvp.count(201));
    assert(!p.LearnPvpTalent(3)&&p.removes==0&&p.pvp.count(201)&&p.spells.count(201));
    assert(p.reason==WorldPackets::Talent::LearnTalentReasons::ChallengeModeActive);
    // Two previously active entries: later cooldown rejects the whole preflight.
    old=player(true);p=old;old.cooldowns=p.cooldowns={102,202};
    assert(!old.LearnTalentOriginal(3)&&old.removes==1);
    assert(!p.LearnTalent(3)&&p.removes==0&&p.talents.size()==2);
    old=player(true);p=old;old.cooldowns=p.cooldowns={202};
    assert(!old.LearnPvpTalentOriginal(3)&&old.removes==1);
    assert(!p.LearnPvpTalent(3)&&p.removes==0&&p.pvp.size()==2);
    // Invalid replacement metadata must not consume the old talent.
    for(bool missing : {true,false}){
        mgr.found=!missing;mgr.valid=false;
        old=player();p=old;assert(!old.LearnTalentOriginal(3)&&old.removes==1);
        assert(!p.LearnTalent(3)&&p.removes==0&&p.talents.count(1));
        old=player();p=old;assert(!old.LearnPvpTalentOriginal(3)&&old.removes==1);
        assert(!p.LearnPvpTalent(3)&&p.removes==0&&p.pvp.count(201));
    }
    mgr=SpellMgr{};
    sTalentStore.entries.at(3).SpellID=0;sPvpTalentStore.entries.at(3).SpellID=0;
    old=player();p=old;assert(!old.LearnTalentOriginal(3)&&old.removes==1);
    assert(!p.LearnTalent(3)&&p.removes==0);
    old=player();p=old;assert(!old.LearnPvpTalentOriginal(3)&&old.removes==1);
    assert(!p.LearnPvpTalent(3)&&p.removes==0);
    setup();
    for(bool two : {false,true}){
        old=player(two);p=old;assert(old.LearnTalentOriginal(3)&&p.LearnTalent(3));same(old,p);
        for(bool rules : {false,true}){
            old=player(two);p=old;old.pvpRules=p.pvpRules=rules;
            assert(old.LearnPvpTalentOriginal(3)&&p.LearnPvpTalent(3));same(old,p);
        }
    }
    old=player();p=old;old.rest=p.rest=false;
    assert(!old.LearnTalentOriginal(3)&&!p.LearnTalent(3));same(old,p);
    assert(!old.LearnPvpTalentOriginal(3)&&!p.LearnPvpTalent(3));same(old,p);
}
"""
def main(source):
    raw=source.read_bytes();result=transform(raw);methods=[]
    for edit in M["edits"]:
        old=edit["old"];name="LearnPvpTalent" if old.startswith("bool Player::LearnPvpTalent(") else "LearnTalent"
        methods.extend([old.replace("Player::"+name+"(","Player::"+name+"Original(",1),edit["new"]])
    with tempfile.TemporaryDirectory() as d:
        cpp=pathlib.Path(d)/"test.cpp";exe=pathlib.Path(d)/"test"
        cpp.write_text(DECL+"\n"+"\n".join(methods)+"\n"+TEST)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(result))
    print("Result SHA256:",hashlib.sha256(result).hexdigest())
    print("PASS exact talent replacement preflight: challenge denial, later cooldown, zero/missing/invalid spell preserve old talents; valid and rest denial parity; rollback")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
