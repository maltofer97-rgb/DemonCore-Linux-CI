"""Exact native talent admission fixture. No live realm or DB changes."""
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
    if blob(raw)!=M["blob"]:
        raise ValueError("Pinned Player.cpp blob mismatch")
    result=raw
    for edit in M["edits"]:
        old,new=edit["old"].encode(),edit["new"].encode()
        if not old or old==new or result.count(old)!=1:
            raise ValueError("Unexpected talent admission anchor")
        result=result.replace(old,new,1)
    restored=result
    for edit in reversed(M["edits"]):
        old,new=edit["old"].encode(),edit["new"].encode()
        if restored.count(new)!=1: raise ValueError("Rollback anchor")
        restored=restored.replace(new,old,1)
    if restored!=raw:raise ValueError("Rollback identity")
    return result

DECL=r"""
#include <cassert>
#include <cstdint>
#include <map>
#include <array>
using uint8=std::uint8_t;
using uint32=std::uint32_t;
constexpr uint8 MAX_SPECIALIZATIONS=4;
constexpr int PLAYER_FIELD_CURRENT_SPEC_ID=0;
enum State {PLAYERSPELL_UNCHANGED, PLAYERSPELL_NEW};
using PlayerTalentMap=std::map<uint32,State>;
using PlayerPvPTalentMap=PlayerTalentMap;
struct TalentEntry {uint32 ID,SpellID,OverridesSpellID,SpecID;};
struct PvpTalentEntry {uint32 SpellID;};
struct SpellInfo {};
struct Player;
struct SpellMgr {
    bool found=true,valid=true;
    unsigned lookups=0,checks=0;
    SpellInfo spell;
    SpellInfo const* GetSpellInfo(uint32){++lookups;return found?&spell:nullptr;}
    static bool IsSpellValid(SpellInfo const*,Player*,bool);
};
SpellMgr manager;
SpellMgr* sSpellMgr=&manager;
bool SpellMgr::IsSpellValid(SpellInfo const*,Player*,bool){++manager.checks;return manager.valid;}
enum {CHAR_DEL_INVALID_TALENT, CHAR_DEL_INVALID_TALENT_PVP};
struct CharacterDatabasePreparedStatement {void setUInt32(int,uint32){}};
struct Database {
    unsigned writes=0,prepares=0;
    CharacterDatabasePreparedStatement stmt;
    auto GetPreparedStatement(int){++prepares;return &stmt;}
    void Execute(CharacterDatabasePreparedStatement*){++writes;}
} CharacterDatabase;
#define TC_LOG_DEBUG(...) ((void)0)
struct Player {
    std::array<PlayerTalentMap,4> talents,pvp;
    PlayerTalentMap invalidSink;
    unsigned invalidAccess=0,access=0,overrides=0;
    bool IsInWorld(){return false;}
    uint32 GetUInt32Value(int){return 71;}
    void AddOverrideSpell(uint32,uint32){++overrides;}
    // Detect the attempted out-of-bounds access without executing UB:
    // real Player.h indexes a raw four-element array with no guard.
    PlayerTalentMap* GetTalentMap(uint8 i){
        ++access;if(i>=4){++invalidAccess;return &invalidSink;}return &talents[i];
    }
    PlayerPvPTalentMap* GetPvPTalentMap(uint8 i){
        ++access;if(i>=4){++invalidAccess;return &invalidSink;}return &pvp[i];
    }
    bool AddTalent(TalentEntry const*,uint8,bool);
    bool AddTalentOriginal(TalentEntry const*,uint8,bool);
    bool AddPvPTalent(PvpTalentEntry const*,uint8);
    bool AddPvPTalentOriginal(PvpTalentEntry const*,uint8);
};
"""
TEST=r"""
void reset(){manager=SpellMgr{};CharacterDatabase=Database{};}
int main(){
    TalentEntry talent{10,100,200,71};
    PvpTalentEntry pvp{101};
    for(unsigned i=0;i<4;++i){
        Player old,newer;
        reset();assert(old.AddTalentOriginal(&talent,uint8(i),true));
        assert(old.AddPvPTalentOriginal(&pvp,uint8(i)));
        reset();assert(newer.AddTalent(&talent,uint8(i),true));
        assert(newer.AddPvPTalent(&pvp,uint8(i)));
        assert(old.talents==newer.talents&&old.pvp==newer.pvp&&old.overrides==newer.overrides);
        assert(old.access==newer.access&&newer.invalidAccess==0);
        // Existing talent update parity, including a DB-load call.
        assert(old.AddTalentOriginal(&talent,uint8(i),false));
        assert(newer.AddTalent(&talent,uint8(i),false));
        assert(old.talents==newer.talents);
    }
    Player original;reset();
    assert(original.AddTalentOriginal(&talent,4,false));
    assert(original.AddPvPTalentOriginal(&pvp,255));
    assert(original.invalidAccess>0&&original.overrides==1&&!original.invalidSink.empty());
    // All 252 invalid uint8 indices must stop before any lookup or side effect.
    Player p;reset();
    for(unsigned i=4;i<256;++i){
        assert(!p.AddTalent(&talent,uint8(i),false));
        assert(!p.AddTalent(&talent,uint8(i),true));
        assert(!p.AddPvPTalent(&pvp,uint8(i)));
    }
    assert(!p.AddTalent(nullptr,0,false)&&!p.AddPvPTalent(nullptr,0));
    assert(p.access==0&&p.invalidAccess==0&&p.overrides==0&&p.invalidSink.empty());
    assert(manager.lookups==0&&manager.checks==0&&CharacterDatabase.prepares==0&&CharacterDatabase.writes==0);
    // Keep existing missing-spell cleanup for an otherwise valid slot.
    manager.found=false;
    assert(!p.AddTalent(&talent,0,false)&&!p.AddPvPTalent(&pvp,0));
    assert(CharacterDatabase.writes==2&&p.access==0&&p.overrides==0);
    manager.found=true;manager.valid=false;
    assert(!p.AddTalent(&talent,0,false)&&!p.AddPvPTalent(&pvp,0));
    assert(CharacterDatabase.writes==4&&p.access==0&&p.overrides==0);
}
"""
def main(source):
    raw=source.read_bytes()
    result=transform(raw)
    methods=[]
    for edit in M["edits"]:
        old=edit["old"]
        name="AddPvPTalent" if old.startswith("bool Player::AddPvPTalent(") else "AddTalent"
        methods.extend([old.replace("Player::"+name+"(","Player::"+name+"Original(",1),edit["new"]])
    with tempfile.TemporaryDirectory() as d:
        cpp=pathlib.Path(d)/"test.cpp";exe=pathlib.Path(d)/"test"
        cpp.write_text(DECL+"\n"+"\n".join(methods)+"\n"+TEST)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic",
                        "-fsanitize=undefined","-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],
                       check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(result))
    print("Result SHA256:",hashlib.sha256(result).hexdigest())
    print("PASS exact talent admission: all 4 valid slots parity, 252 invalid indices rejected before side effects, null entries, valid-slot missing/invalid spell cleanup, exact rollback")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
