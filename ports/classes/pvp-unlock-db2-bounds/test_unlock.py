"""Exact DB2 unlock initialization regression; no actual client records."""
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
def require(ok,what):
    if not ok: raise ValueError(what)
def main(source,enums):
    raw=source.read_bytes()
    require(blob(raw)==M["blob"],"Original source identity")
    enum_bytes=enums.read_bytes()
    require(blob(enum_bytes)==M["dbc_enums_blob"],"DBCEnums identity")
    for decl in [b"static uint8 const MAX_PVP_TALENT_TIERS = 6;",b"static uint8 const MAX_TALENT_COLUMNS = 3;"]:
        require(decl in enum_bytes,"Native dimension mismatch")
    edit,=M["edits"]
    old,new=edit["old"].encode(),edit["new"].encode()
    require(bool(old) and old!=new and raw.count(old)==1,"Exact anchor")
    result=raw.replace(old,new,1)
    require(result.count(new)==1 and result.replace(new,old,1)==raw,"Rollback")
    decl=r"""
#include <cassert>
#include <cstdint>
#include <array>
#include <vector>
#include <initializer_list>
using uint32=std::uint32_t;
constexpr unsigned MAX_PVP_TALENT_TIERS=6,MAX_TALENT_COLUMNS=3;
struct PvpTalentUnlockEntry {uint32 ID,TierID,ColumnIndex,HonorLevel;};
struct InvalidRecord {};
// Real ASSERT is non-elidable WPAssert -> noreturn Trinity::Assert.
// Throw in this fixture to inspect whether any assignments occurred.
#define ASSERT(cond, ...) do { if(!(cond)) throw InvalidRecord{}; } while(0)
unsigned accesses=0,invalid=0;
template<class T,std::size_t N> struct Checked {
    std::array<T,N> data{};
    T& operator[](std::size_t i){
        ++accesses;if(i>=N){++invalid;return data[0];}return data[i];
    }
};
using Table=Checked<Checked<uint32,3>,6>;
struct DB2 {
    Table _pvpTalentUnlock;
    std::vector<PvpTalentUnlockEntry const*> sPvpTalentUnlockStore;
    void oldInit();
    void newInit();
};
"""
    methods="void DB2::oldInit(){\n"+edit["old"]+"\n}\nvoid DB2::newInit(){\n"+edit["new"]+"\n}\n"
    test=r"""
bool equal(Table const& a,Table const& b){
    for(unsigned i=0;i<6;++i)if(a.data[i].data!=b.data[i].data)return false;
    return true;
}
int main(){
    std::vector<PvpTalentUnlockEntry> rows;
    for(unsigned r=0;r<6;++r)for(unsigned c=0;c<3;++c)rows.push_back({r*3+c,r,c,r*10+c});
    DB2 a,b;
    for(auto const& row:rows){a.sPvpTalentUnlockStore.push_back(&row);b.sPvpTalentUnlockStore.push_back(&row);}
    a.oldInit();b.newInit();assert(equal(a._pvpTalentUnlock,b._pvpTalentUnlock)&&invalid==0);
    // Duplicate valid entries preserve the established last-record behavior.
    PvpTalentUnlockEntry duplicate{99,5,2,123};
    a.sPvpTalentUnlockStore.push_back(&duplicate);b.sPvpTalentUnlockStore.push_back(&duplicate);
    a.oldInit();b.newInit();assert(equal(a._pvpTalentUnlock,b._pvpTalentUnlock)&&b._pvpTalentUnlock.data[5].data[2]==123);
    for(uint32 row:{0u,5u,6u,7u,255u,256u,0xffffffffu})
        for(uint32 col:{0u,2u,3u,255u,256u,0xffffffffu}){
            if(row<6&&col<3)continue;
            PvpTalentUnlockEntry malformed{100,row,col,99};
            DB2 old;old.sPvpTalentUnlockStore={&rows[0],&malformed};
            accesses=invalid=0;old.oldInit();assert(invalid>0);
            for(bool badFirst:{false,true}){
                DB2 fixed;fixed._pvpTalentUnlock=b._pvpTalentUnlock;
                fixed.sPvpTalentUnlockStore=badFirst?std::vector<PvpTalentUnlockEntry const*>{&malformed,&rows[0]}:std::vector<PvpTalentUnlockEntry const*>{&rows[0],&malformed};
                accesses=invalid=0;
                bool rejected=false;try{fixed.newInit();}catch(InvalidRecord const&){rejected=true;}
                assert(rejected&&accesses==0&&invalid==0&&equal(fixed._pvpTalentUnlock,b._pvpTalentUnlock));
            }
        }
    DB2 empty;empty.newInit();
}
"""
    with tempfile.TemporaryDirectory() as d:
        cpp=pathlib.Path(d)/"test.cpp";exe=pathlib.Path(d)/"test"
        cpp.write_text(decl+methods+test)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(result))
    print("Result SHA256:",hashlib.sha256(result).hexdigest())
    print("PASS exact DB2 PvP unlock init: all 18 valid cells, duplicate parity, malformed uint32 coordinates before any write, original invalid lookup detected, empty and rollback")
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
