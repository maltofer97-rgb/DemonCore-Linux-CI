"""Exact-source artifact ability count regression (not a live cast)."""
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

def transform(raw,row):
    if blob(raw)!=row["blob"]: raise ValueError("Pinned blob mismatch")
    edit,=row["edits"]
    old,new=edit["old"].encode(),edit["new"].encode()
    if not old or old==new or raw.count(old)!=1: raise ValueError("Anchor mismatch")
    result=raw.replace(old,new,1)
    if result.count(new)!=1 or result.replace(new,old,1)!=raw: raise ValueError("Rollback mismatch")
    return result

DECL=r"""
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <limits>
using uint8=std::uint8_t;
using uint32=std::uint32_t;
using int32=std::int32_t;
using int64=std::int64_t;
using SpellEffIndex=int;
struct Unit {
    Unit* selected=nullptr;
    unsigned casts=0;
    bool talent=false;
    Unit* ToPlayer(){return this;}
    Unit* GetSelectedUnit(){return selected;}
    bool HasAura(uint32 id){assert(id==238131);return talent;}
    void CastSpell(Unit* target,uint32 id,bool triggered){
        assert(target==this&&id==242387&&triggered);++casts;
    }
};
using Player=Unit;
struct Spell {std::size_t count=0;std::size_t GetTargetCount() const{return count;}};
struct SpellInfo {uint32 Id=222029;};
struct Script {
    Unit caster, primary, secondary;
    Unit* hit=&secondary;
    Spell spell;
    SpellInfo info;
    int32 damage=0;
    unsigned writes=0;
    Unit* GetCaster(){return &caster;}
    Unit* GetHitUnit(){return hit;}
    Unit* GetExplTargetUnit(){return &primary;}
    Spell* GetSpell(){return &spell;}
    SpellInfo* GetSpellInfo(){return &info;}
    int32 GetHitDamage(){return damage;}
    void SetHitDamage(int32 v){damage=v;++writes;}
"""
TEST=r"""
};
int main(){
    Script s;
    s.caster.selected=&s.primary;
    // Entire ordinary domain: compare both actual methods, including signed damage.
    for(std::size_t n=1;n<256;++n)
        for(int32 d : {int32(1000),int32(-1000),std::numeric_limits<int32>::min(),int32(0)}){
            s.spell.count=n;s.damage=d;s.HandleOnHitOriginal(0);auto expected=s.damage;
            s.damage=d;s.HandleOnHit(0);assert(s.damage==expected);
        }
    s.spell.count=256;s.damage=1000;s.HandleOnHit(0);
    assert(s.damage==1000/DIV256);
    s.spell.count=257;s.damage=1000;s.HandleOnHitOriginal(0);
    assert(s.damage==1000); // narrowed zero (druid) or one (monk)
    s.damage=1000;s.HandleOnHit(0);assert(s.damage==1000/DIV257);
    s.spell.count=257;s.damage=-1000;s.HandleOnHit(0);assert(s.damage==-1000/DIV257);
    s.spell.count=0;s.damage=1000;s.HandleOnHit(0);assert(s.damage==1000);
    s.hit=&s.primary;s.damage=1000;s.writes=0;s.HandleOnHit(0);
    assert(s.damage==1000&&s.writes==0);
#ifdef MONK
    s.caster.talent=true;s.caster.casts=0;
    s.info.Id=222029;s.HandleOnHit(0);assert(s.caster.casts==1);
    s.info.Id=205414;s.HandleOnHit(0);assert(s.caster.casts==1);
#endif
}
"""
def main(source_dir):
    for row in M["patches"]:
        raw=(source_dir/pathlib.Path(row["path"]).name).read_bytes()
        result=transform(raw,row)
        edit,=row["edits"]
        old=edit["old"].replace("void HandleOnHit(","void HandleOnHitOriginal(",1)
        if row["class"]=="druid":
            defs="#define DIV256 255\n#define DIV257 256\n"
        else:
            defs="#define MONK\n#define DIV256 256\n#define DIV257 257\n"
        # initializer-list support for the signed parity fixture
        text="#include <initializer_list>\n"+defs+DECL+old+"\n"+edit["new"]+TEST
        with tempfile.TemporaryDirectory() as d:
            cpp=pathlib.Path(d)/"test.cpp";exe=pathlib.Path(d)/"test"
            cpp.write_text(text)
            subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic",
                            "-fsanitize=undefined","-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],
                           check=True,timeout=60)
            subprocess.run([str(exe)],check=True,timeout=10)
        print(row["class"],"original",blob(raw),"result",blob(result),"sha256",hashlib.sha256(result).hexdigest(),flush=True)
        print("PASS exact artifact handler: "+row["class"]+" ordinary parity, 256/257 targets, signed damage, primary unchanged, rollback",flush=True)
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
