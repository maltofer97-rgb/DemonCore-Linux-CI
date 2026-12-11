"""Exact-source PvP talent lifecycle regression, not a live aura test."""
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
    edit,=M["edits"]
    before,after=edit["old"].encode(),edit["new"].encode()
    if not before or before==after or raw.count(before)!=1:raise ValueError("Anchor mismatch")
    result=raw.replace(before,after,1)
    if result.count(after)!=1 or result.replace(after,before,1)!=raw:raise ValueError("Rollback mismatch")
    return result
DECL=r"""
#include <cassert>
#include <cstdint>
#include <map>
#include <set>
using uint32=std::uint32_t;
enum {PLAYERSPELL_UNCHANGED,PLAYERSPELL_NEW,PLAYERSPELL_REMOVED};
constexpr int CONFIG_PLAYER_ALLOW_PVP_TALENTS_ALL_THE_TIME=0;
struct World{bool always=false;bool getBoolConfig(int){return always;}} world;
World* sWorld=&world;
struct PvpTalentEntry{uint32 SpellID,OverrideSpellID;};
struct DB2{PvpTalentEntry row{100,200};bool found=true;
    PvpTalentEntry const* GetPvpTalentBySpellID(uint32){return found?&row:nullptr;}
} sDB2Manager;
struct Map{bool dungeon=false;bool IsDungeon(){return dungeon;}};
struct Player {
    unsigned level=110,learns=0,removes=0,addOverrides=0,removeOverrides=0;
    Map map;
    std::map<uint32,int> talents{{100,PLAYERSPELL_UNCHANGED}};
    std::set<uint32> spells,overrides;
    unsigned getLevel(){return level;}
    Map* GetMap(){return &map;}
    unsigned GetActiveTalentGroup(){return 0;}
    auto GetPvPTalentMap(unsigned){return &talents;}
    void AddOverrideSpell(uint32 a,uint32 b){assert(a==200&&b==100);++addOverrides;overrides.insert(a);}
    void RemoveOverrideSpell(uint32 a,uint32 b){assert(a==200&&b==100);++removeOverrides;overrides.erase(a);}
    void learnSpell(uint32 id,bool){++learns;spells.insert(id);}
    void removeSpell(uint32 id,bool){++removes;spells.erase(id);}
    void TogglePvpTalents(bool);
    void TogglePvpTalentsOriginal(bool);
};
"""
TEST=r"""
void same(Player const& a,Player const& b){assert(a.spells==b.spells&&a.overrides==b.overrides&&a.learns==b.learns&&a.removes==b.removes&&a.addOverrides==b.addOverrides&&a.removeOverrides==b.removeOverrides);}
int main(){
    for(bool always:{false,true})for(bool enable:{false,true})
        for(bool dungeon:{false,true})for(unsigned level:{109u,110u})
            for(int state:{PLAYERSPELL_UNCHANGED,PLAYERSPELL_NEW,PLAYERSPELL_REMOVED}){
                world.always=always;sDB2Manager.found=true;
                Player old;old.level=level;old.map.dungeon=dungeon;old.talents[100]=state;
                Player p=old;
                old.TogglePvpTalentsOriginal(enable);p.TogglePvpTalents(enable);
                const bool gated=level<110||(dungeon&&enable&&!always);
                if(state==PLAYERSPELL_REMOVED&&always&&!gated){
                    assert(old.learns==1&&old.spells.count(100)&&old.overrides.count(200));
                    assert(p.learns==0&&p.removes==1&&p.removeOverrides==1&&p.spells.empty()&&p.overrides.empty());
                }else same(old,p);
            }
    world.always=true;
    Player p;p.spells.insert(100);p.overrides.insert(200);p.talents[100]=PLAYERSPELL_REMOVED;
    p.TogglePvpTalents(true);assert(p.spells.empty()&&p.overrides.empty()&&p.learns==0);
    p.TogglePvpTalents(false);assert(p.learns==0);
    sDB2Manager.found=false;Player missing;
    missing.TogglePvpTalents(true);assert(missing.learns==0&&missing.removes==0);
}
"""
def main(source):
    raw=source.read_bytes();result=transform(raw);edit,=M["edits"]
    old=edit["old"].replace("Player::TogglePvpTalents(","Player::TogglePvpTalentsOriginal(",1)
    # The original expression intentionally relies on &&/|| precedence;
    # suppress only the corresponding warning for the legacy fixture.
    old="#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored \"-Wparentheses\"\n"+old+"\n#pragma GCC diagnostic pop\n"
    with tempfile.TemporaryDirectory() as d:
        cpp=pathlib.Path(d)/"test.cpp";exe=pathlib.Path(d)/"test"
        cpp.write_text(DECL+"\n"+old+edit["new"]+TEST)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic",
                        "-fsanitize=undefined","-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(result))
    print("Result SHA256:",hashlib.sha256(result).hexdigest())
    print("PASS exact PvP talent toggle: 48 state/config/level/dungeon/enable cases, removed talent never relearned, override cleanup, legacy parity, rollback")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
