"""Exact-source Spirit Link fixture; no runtime or DB2 acceptance claim."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent
M = json.loads((ROOT / "patch.json").read_text())

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def transform(raw):
    if blob(raw) != M["blob"]:
        raise ValueError("Unexpected original blob")
    edit, = M["edits"]
    before, after = edit["old"].encode(), edit["new"].encode()
    if not before or before == after or raw.count(before) != 1:
        raise ValueError("Unexpected Spirit Link anchor")
    result = raw.replace(before, after, 1)
    if result.count(after) != 1 or result.replace(after, before, 1) != raw:
        raise ValueError("Rollback identity mismatch")
    return result

DECL = r"""
#include <cassert>
#include <cstdint>
#include <map>
#include <memory>
#include <vector>
using uint32 = std::uint32_t;
using ObjectGuid = unsigned;
struct Unit {
    uint32 health, maxHealth, writes=0;
    float GetHealthPct() const { return 100.0f * health / maxHealth; }
    uint32 GetMaxHealth() const { return maxHealth; }
    void SetHealth(uint32 value) { health=value; ++writes; }
};
struct TargetInfo { ObjectGuid targetGUID; };
using TargetInfoPtr = std::shared_ptr<TargetInfo>;
struct Spell {
    std::vector<TargetInfoPtr> targets;
    auto GetUniqueTargetInfo() { return &targets; }
};
namespace ObjectAccessor {
    std::map<ObjectGuid, std::vector<Unit*>> sequence;
    std::map<ObjectGuid, unsigned> calls;
    Unit* GetUnit(Unit&, ObjectGuid id) {
        auto it=sequence.find(id);
        if(it==sequence.end())return nullptr;
        auto& n=calls[id];
        const auto i=n++;
        return i<it->second.size()?it->second[i]:nullptr;
    }
}
struct Script {
    Unit* caster;
    Spell spell;
    Unit* GetCaster(){return caster;}
    Spell* GetSpell(){return &spell;}
"""
TEST = r"""
};
void reset(){ObjectAccessor::sequence.clear();ObjectAccessor::calls.clear();}
TargetInfoPtr hit(ObjectGuid id){return std::make_shared<TargetInfo>(TargetInfo{id});}
int main(){
    Unit caster{100,100}, a{80,100}, b{40,200};
    Script s{&caster,{{hit(1),hit(2)}}};
    reset();ObjectAccessor::sequence={{1,{&a,&a}},{2,{&b,&b}}};
    s.HandleAfterCastOriginal();auto aOld=a.health,bOld=b.health;
    assert(aOld==50&&bOld==100);
    a={80,100};b={40,200};reset();
    ObjectAccessor::sequence={{1,{&a,&a}},{2,{&b,&b}}};
    s.HandleAfterCast();assert(a.health==aOld&&b.health==bOld&&a.writes==1&&b.writes==1);
    // Missing selected member: old code divides by two despite one contributor.
    a={80,100};reset();ObjectAccessor::sequence={{1,{&a,&a}}};
    s.HandleAfterCastOriginal();assert(a.health==40);
    a={80,100};reset();ObjectAccessor::sequence={{1,{&a,&a}}};
    s.HandleAfterCast();assert(a.health==80&&a.writes==1);
    // A target appearing only in pass two is not a participant in the snapshot.
    a={80,100};b={40,200};reset();
    ObjectAccessor::sequence={{1,{&a,&a}},{2,{nullptr,&b}}};
    s.HandleAfterCast();assert(a.health==80&&b.health==40&&b.writes==0);
    assert(ObjectAccessor::calls[2]==1);
    // A participant that disappears before the write is not dereferenced.
    a={80,100};b={40,200};reset();
    ObjectAccessor::sequence={{1,{&a,nullptr}},{2,{&b,&b}}};
    s.HandleAfterCast();assert(a.writes==0&&b.writes==1&&b.health==100);
    reset();s.HandleAfterCast();
    s.spell.targets.clear();s.HandleAfterCast();
    s.spell.targets={nullptr};s.HandleAfterCast();
    s.caster=nullptr;s.HandleAfterCast();
}
"""
def main(source):
    raw=source.read_bytes()
    result=transform(raw)
    edit, = M["edits"]
    # Compile the exact original and replacement bodies, not a second copy
    # of the logic. The original fixture must reproduce the known defect.
    old=edit["old"].replace("void HandleAfterCast()", "void HandleAfterCastOriginal()", 1)
    new=edit["new"]
    assert result.count(new.encode()) == 1
    with tempfile.TemporaryDirectory() as d:
        d=pathlib.Path(d)
        cpp=d/"test.cpp"; exe=d/"test"
        cpp.write_text(DECL+old+"\n"+new+TEST)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic",
                        "-fsanitize=undefined","-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],
                       check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=10)
    print("Original blob:",blob(raw))
    print("Result blob:",blob(result))
    print("Result SHA256:",hashlib.sha256(result).hexdigest())
    print("PASS exact native Spirit Link: legacy parity, missing target reproduces old health loss, late appearance excluded, disappearance safe, empty/null targets, rollback")
if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]))
