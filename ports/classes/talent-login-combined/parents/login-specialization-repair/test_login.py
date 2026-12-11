"""Exact-source persisted specialization selection fixture, no live database."""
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
    old,new=edit["old"].encode(),edit["new"].encode()
    if not old or old==new or raw.count(old)!=1:raise ValueError("Anchor mismatch")
    result=raw.replace(old,new,1)
    if result.count(new)!=1 or result.replace(new,old,1)!=raw:raise ValueError("Rollback mismatch")
    return result
DECL=r"""
#include <cassert>
#include <cstdint>
#include <array>
#include <initializer_list>
using uint8=std::uint8_t;
using uint32=std::uint32_t;
constexpr uint8 MAX_SPECIALIZATIONS=4;
enum {f_specialization,f_lootspecialization,f_activespec};
constexpr int PLAYER_FIELD_CURRENT_SPEC_ID=0;
struct Field {uint32 value;uint32 GetUInt32() const{return value;}uint8 GetUInt8() const{return uint8(value);}};
struct ChrSpecializationEntry {uint32 ID,ClassID,OrderIndex;};
ChrSpecializationEntry a{71,1,0},b{72,1,1},c{73,1,2},d{74,1,3},foreign{250,6,0},badOrder{999,1,255},orphan{998,1,2};
struct DB2 {
    std::array<ChrSpecializationEntry const*,4> slots{&a,&b,&c,nullptr};
    ChrSpecializationEntry const* preferred=&a;
    unsigned invalid=0;
    ChrSpecializationEntry const* GetChrSpecializationByIndex(uint32 cls,uint32 index){
        assert(cls==1);if(index>=4){++invalid;return nullptr;}return slots[index];
    }
    ChrSpecializationEntry const* GetDefaultChrSpecializationForClass(uint32 cls){assert(cls==1);return preferred;}
} sDB2Manager;
struct Store{
    ChrSpecializationEntry const* LookupEntry(uint32 id){
        for(auto p:{&a,&b,&c,&d,&foreign,&badOrder,&orphan})if(p->ID==id)return p;
        return nullptr;
    }
} sChrSpecializationStore;
struct Player{
    unsigned level=110,primary=0,active=0,current=0,loot=0,resets=0,invalidReset=0;
    uint32 getClass(){return 1;}unsigned getLevel(){return level;}
    void SetPrimarySpecialization(uint32 id){primary=id;}uint32 GetPrimarySpecialization(){return primary;}
    void SetLootSpecID(uint32 id){loot=id;}
    void SetActiveTalentGroup(uint8 group){active=group;}uint8 GetActiveTalentGroup(){return uint8(active);}
    void SetUInt32Value(int,uint32 id){current=id;}
    void ResetTalentSpecialization(){
        ++resets;
        // Exact relevant native behavior: reset group only below level 10.
        if(level<10){
            auto spec=sDB2Manager.preferred;assert(spec);
            primary=current=spec->ID;active=spec->OrderIndex;
        }
        // Native reset calls SendTalentsInfoData, which indexes the group.
        if(active>=4)++invalidReset;
    }
    bool load(Field const* fields);
    bool loadOriginal(Field const* fields);
};
"""
TEST=r"""
void check(Player const& p){assert(p.active<4&&sDB2Manager.slots[p.active]&&p.current==sDB2Manager.slots[p.active]->ID);}
int main(){
    sDB2Manager=DB2{};
    Field bad[]={{71},{42},{255}};
    Player old;assert(old.loadOriginal(bad));
    assert(old.invalidReset==1&&sDB2Manager.invalid==1&&old.active==255);
    // Preserve all valid primary/active combinations, including distinct IDs.
    for(unsigned count:{2u,3u,4u}){
        sDB2Manager=DB2{};
        sDB2Manager.slots={&a,&b,count>=3?&c:nullptr,count==4?&d:nullptr};
        for(unsigned primary=0;primary<count;++primary)
            for(unsigned group=0;group<count;++group){
                Field f[]={{sDB2Manager.slots[primary]->ID},{42},{group}};
                Player before,after;assert(before.loadOriginal(f)&&after.load(f));
                check(after);assert(before.primary==after.primary&&before.current==after.current&&before.active==after.active&&before.loot==after.loot&&after.resets==0);
            }
        for(unsigned group=count;group<256;++group){
            Field f[]={{72},{42},{group}};
            Player p;assert(p.load(f));check(p);
            assert(p.primary==72&&p.current==72&&p.active==1&&p.resets==1&&p.invalidReset==0);
        }
        for(unsigned invalidPrimary:{0u,250u,998u,999u}){
            Field f[]={{invalidPrimary},{42},{1}};
            Player p;assert(p.load(f));check(p);assert(p.primary==72&&p.current==72&&p.resets==1);
            f[2].value=255;Player q;assert(q.load(f));check(q);assert(q.primary==71&&q.current==71&&q.resets==1);
            Player low;low.level=9;assert(low.load(f));check(low);assert(low.primary==71&&low.current==71&&low.resets==1);
        }
        assert(sDB2Manager.invalid==0);
    }
    for(auto invalidDefault:{static_cast<ChrSpecializationEntry const*>(nullptr),static_cast<ChrSpecializationEntry const*>(&foreign),static_cast<ChrSpecializationEntry const*>(&badOrder)}){
        sDB2Manager=DB2{};sDB2Manager.preferred=invalidDefault;
        Field f[]={{0},{42},{255}};
        Player p;assert(!p.load(f));assert(p.resets==0&&p.primary==0&&p.current==0&&p.loot==0&&sDB2Manager.invalid==0);
    }
}
"""
def main(source):
    raw=source.read_bytes();result=transform(raw);edit,=M["edits"]
    old="bool Player::loadOriginal(Field const* fields){\n"+edit["old"]+"\nreturn true;\n}\n"
    new="bool Player::load(Field const* fields){\n"+edit["new"]+"\nreturn true;\n}\n"
    with tempfile.TemporaryDirectory() as d:
        cpp=pathlib.Path(d)/"test.cpp";exe=pathlib.Path(d)/"test"
        cpp.write_text(DECL+"\n"+old+new+TEST)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(result))
    print("Result SHA256:",hashlib.sha256(result).hexdigest())
    print("PASS exact login specialization selection: 2/3/4-slot valid parity, all invalid uint8 groups, cross-class/missing metadata, low-level repair, fail closed, rollback")
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
