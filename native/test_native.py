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
        expected=transform(original,row)
        assert path.read_bytes()==expected
        # Demonstrate exact byte-level rollback in memory, never mutate the checkout.
        reverted=expected
        for edit in reversed(row["edits"]):
            before,after=edit["old"].encode(),edit["new"].encode()
            assert reverted.count(after)==1
            reverted=reverted.replace(after,before,1)
        assert reverted==original
    spell=(core/"src/server/game/Spells/SpellInfo.cpp").read_text()
    spell_fn="SpellEffectInfo const* SpellInfo::GetEffect("+extract(spell,"SpellEffectInfo const* SpellInfo::GetEffect(","\n\nbool SpellInfo::HasEffect")
    original_spell=subprocess.check_output(["git","-C",str(core),"show","HEAD:src/server/game/Spells/SpellInfo.cpp"],text=True)
    spell_old="SpellEffectInfo const* SpellInfo::GetEffectOriginal("+extract(original_spell,"SpellEffectInfo const* SpellInfo::GetEffect(","\n\nbool SpellInfo::HasEffect")
    include=core/"src/server/game/Spells"
    declarations=r"""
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
"""
    assertions=r"""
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
// Exercise actual fallback chains and missing-map behavior with a separate fixture.
SpellInfo raid; SpellEffectInfo base; raid.EffectMask=1u; raid.Effects[0]=&base;
raid.EffectDifficultyMask[0]=uint64(1)<<DIFFICULTY_NORMAL_RAID;
raid.EffectsMap.emplace(MAKE_PAIR16(0,DIFFICULTY_NORMAL_RAID),SpellEffectInfo{});
assert(raid.GetEffect(0,DIFFICULTY_MYTHIC_RAID)==&raid.EffectsMap.at(MAKE_PAIR16(0,DIFFICULTY_NORMAL_RAID)));
assert(raid.GetEffect(0,DIFFICULTY_HEROIC_RAID)==&raid.EffectsMap.at(MAKE_PAIR16(0,DIFFICULTY_NORMAL_RAID)));
raid.EffectsMap.clear();
assert(raid.GetEffect(0,DIFFICULTY_MYTHIC_RAID)==nullptr);
raid.EffectDifficultyMask[0]=0;
assert(raid.GetEffect(0,DIFFICULTY_MYTHIC_RAID)==&base);
// Every uint8 pair in an empty effect mask must be safe and return NullEffect.
SpellInfo empty;
for(unsigned i=0;i<256;++i)for(unsigned d=0;d<256;++d)
    assert(empty.GetEffect(uint8(i),uint8(d))==&empty.NullEffect);
// Boundary mask bit 31 and difficulty bit 63 are valid in the guarded implementation.
SpellInfo boundary; boundary.EffectMask=uint32(1)<<31;boundary.Effects[31]=&base;
boundary.EffectDifficultyMask[31]=uint64(1)<<63;
boundary.EffectsMap.emplace(MAKE_PAIR16(31,63),SpellEffectInfo{});
assert(boundary.GetEffect(31,63)==&boundary.EffectsMap.at(MAKE_PAIR16(31,63)));
assert(boundary.GetEffect(31,64)==&boundary.NullEffect);
}
"""
    fixture=declarations+spell_fn+spell_old+assertions
    compile_run(fixture,include)
    print("Native effect-index regression passed; XP and parser candidates are inactive")
    print("UBSan fixture executed: 1953 legacy-parity pairs, 65536 empty-mask pairs, raid fallback, missing-map and high-bit boundaries")
    print("Exact in-memory patch rollback verified against pinned original bytes; no live realm or DB2 claim")
if __name__=="__main__":
    main(sys.argv[1])
