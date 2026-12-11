"""Extracted-function UBSan tests with explicit fixtures; not full-runtime tests.
The native CI separately compiles the original translation units and verifies dependencies.
"""
import pathlib
import subprocess
import sys
import tempfile
import json
from apply_native import ROOT, transform

def compile_run(source, include):
    with tempfile.TemporaryDirectory() as d:
        d=pathlib.Path(d)
        cpp=d/"test.cpp"; exe=d/"test"
        cpp.write_text(source)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic",
                        "-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(include),str(cpp),"-o",str(exe)],check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=10)

def extract(text, start, end):
    return text.split(start,1)[1].split(end,1)[0]

def main(core):
    core=pathlib.Path(core)
    manifest=json.loads((ROOT/"native/patches.json").read_text())
    for row in manifest["patches"]:
        root=core if row["repo"]=="core" else core/"modules/mod-playerbots"
        path=root/row["path"]
        original=subprocess.check_output(["git","-C",str(root),"show","HEAD:"+row["path"]])
        assert path.read_bytes()==transform(original,row)
    spell=(core/"src/server/game/Spells/SpellInfo.cpp").read_text()
    spell_fn="SpellEffectInfo const* SpellInfo::GetEffect("+extract(spell,"SpellEffectInfo const* SpellInfo::GetEffect(","\n\nbool SpellInfo::HasEffect")
    original_spell=subprocess.check_output(["git","-C",str(core),"show","HEAD:src/server/game/Spells/SpellInfo.cpp"],text=True)
    spell_old="SpellEffectInfo const* SpellInfo::GetEffectOriginal("+extract(original_spell,"SpellEffectInfo const* SpellInfo::GetEffect(","\n\nbool SpellInfo::HasEffect")
    include=core/"src/server/game/Spells"
    compile_run("""
#include "DemonCoreEffectIndexFence.h"
#include <cassert>
#include <cstdint>
#include <map>
using uint8=std::uint8_t;
using uint32=std::uint32_t;
using uint64=std::uint64_t;
constexpr unsigned MAX_SPELL_EFFECTS=32;
enum {DIFFICULTY_HEROIC=2, DIFFICULTY_NORMAL_RAID=14, DIFFICULTY_HEROIC_RAID=15,
 DIFFICULTY_MYTHIC_RAID=16, DIFFICULTY_MYTHIC_KEYSTONE=8, DIFFICULTY_MYTHIC_DUNGEON=23};
#define MAKE_PAIR16(a,b) (unsigned(a)*256+unsigned(b))
#define SI64LIT(n) INT64_C(n)
struct SpellEffectInfo {};
namespace Trinity { namespace Containers {
template<class M> auto MapGetValuePtr(M const& m,unsigned k)->typename M::mapped_type const* {
auto it=m.find(k); return it==m.end()?nullptr:&it->second;
}}}
struct SpellInfo {
uint32 EffectMask=0; uint64 EffectDifficultyMask[32]={}; SpellEffectInfo NullEffect;
SpellEffectInfo const* Effects[32]={}; std::map<unsigned,SpellEffectInfo> EffectsMap;
SpellEffectInfo const* GetEffect(uint8 effect,uint8 difficulty=0) const;
SpellEffectInfo const* GetEffectOriginal(uint8 effect,uint8 difficulty=0) const;
};
"""+spell_fn+spell_old+"""
int main(){SpellInfo s; SpellEffectInfo e; s.EffectMask=(uint32(1)<<31)|1u; s.Effects[0]=&e;s.Effects[31]=&e;
assert(s.GetEffect(0)==&e);assert(s.GetEffect(31)==&e);assert(s.GetEffect(32)==&s.NullEffect);
assert(s.GetEffect(255)==&s.NullEffect);assert(s.GetEffect(1)==&s.NullEffect);
assert(s.GetEffect(0,64)==&s.NullEffect);assert(s.GetEffect(0,255)==&s.NullEffect);
s.EffectDifficultyMask[0]=uint64(1)<<63;s.EffectsMap.emplace(MAKE_PAIR16(0,63),SpellEffectInfo{});
assert(s.GetEffect(0,63)==&s.EffectsMap.at(MAKE_PAIR16(0,63)));
s.EffectDifficultyMask[0]|=uint64(1)<<DIFFICULTY_HEROIC;s.EffectsMap.emplace(MAKE_PAIR16(0,DIFFICULTY_HEROIC),SpellEffectInfo{});
assert(s.GetEffect(0,DIFFICULTY_MYTHIC_KEYSTONE)==&s.EffectsMap.at(MAKE_PAIR16(0,DIFFICULTY_HEROIC)));
for(unsigned i=0;i<31;++i)for(unsigned d=0;d<63;++d)
    assert(s.GetEffect(uint8(i),uint8(d))==s.GetEffectOriginal(uint8(i),uint8(d)));
}
""",include)
    print("Native effect-index regression passed; XP and parser candidates are inactive")
if __name__=="__main__":
    main(sys.argv[1])
