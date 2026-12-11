"""Test the actual pinned Dire Beast handler, before and after the map correction."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent
M = json.loads((ROOT / "patch.json").read_text())

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def handler(raw):
    source = raw.decode("utf-8")
    scope = source.split("class spell_hun_dire_beast : public SpellScriptLoader", 1)[1]
    return scope.split("void HandleOnHit()", 1)[1].split("void Register()", 1)[0].strip()

def main(source):
    raw = source.read_bytes()
    assert blob(raw) == M["blob"]
    old, new = M["old"].encode(), M["new"].encode()
    assert raw.count(old) == 1
    updated = raw.replace(old, new, 1)
    assert updated.count(new) == 1 and updated.replace(new, old, 1) == raw
    enums = re.findall(r"^\s*(DIRE_BEAST_[A-Z_]+\s*=\s*\d+,)", raw.decode("utf-8"), re.M)
    assert len(enums) == 12, enums
    cpp = r"""
#include <cassert>
#include <vector>
#include <cstdint>
enum {
""" + "\n".join(enums) + r"""
};
struct Player;
struct Unit {
    virtual Player* ToPlayer(){return nullptr;}
    virtual ~Unit()=default;
};
struct Cast {Unit* target;int spell;bool triggered;};
struct Player : Unit {
    unsigned zone=0,map=0;
    std::vector<Cast> casts;
    Player* ToPlayer() override{return this;}
    unsigned GetCurrentZoneID(){return zone;}
    unsigned GetMapId(){return map;}
    void CastSpell(Unit* target,int spell,bool triggered){casts.push_back({target,spell,triggered});}
};
struct Script {
    Unit* caster;Unit* target;
    Unit* GetCaster(){return caster;}
    Unit* GetHitUnit(){return target;}
    void original() """ + handler(raw) + "\nvoid revised() " + handler(updated) + r"""
};
void expect(Player const& p,Unit* target,int spell){
    assert(p.casts.size()==2);
    assert(p.casts[0].target==&p&&p.casts[0].spell==120694&&p.casts[0].triggered);
    assert(p.casts[1].target==target&&p.casts[1].spell==spell&&p.casts[1].triggered);
}
int main(){
    Unit target,nonPlayer;
    Player p;Script s{&p,&target};
    p.map=571;
    s.original();expect(p,&target,DIRE_BEAST_DUNGEONS);
    p.casts.clear();s.revised();expect(p,&target,DIRE_BEAST_NORTHREND);
    struct Route{unsigned map,zone;int spell;};
    for(Route r: std::vector<Route>{
        {0,0,DIRE_BEAST_EASTERN_KINGDOMS},{1,0,DIRE_BEAST_KALIMDOR},
        {8,0,DIRE_BEAST_OUTLAND},{530,0,DIRE_BEAST_OUTLAND},
        {10,0,DIRE_BEAST_NORTHREND},{1220,0,DIRE_BEAST_DUNGEONS},
        {33,0,DIRE_BEAST_DUNGEONS},
        {870,5785,DIRE_BEAST_JADE_FOREST},{870,5805,DIRE_BEAST_VALLEY_OF_THE_FOUR_WINDS},
        {870,5840,DIRE_BEAST_VALE_OF_THE_ETERNAL_BLOSSOM},{870,5841,DIRE_BEAST_KUN_LAI_SUMMIT},
        {870,5842,DIRE_BEAST_TOWNLONG_STEPPES},{870,6134,DIRE_BEAST_KRASARANG_WILDS},
        {870,6138,DIRE_BEAST_DREAD_WASTES}}){
        p.map=r.map;p.zone=r.zone;
        p.casts.clear();s.original();expect(p,&target,r.spell);
        p.casts.clear();s.revised();expect(p,&target,r.spell);
    }
    p.casts.clear();s.target=nullptr;s.original();s.revised();assert(p.casts.empty());
    s.caster=&nonPlayer;s.target=&target;s.original();s.revised();assert(p.casts.empty());
}
"""
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "test.cpp"
        exe = pathlib.Path(d) / "test"
        path.write_text(cpp)
        subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic", str(path), "-o", str(exe)], check=True, timeout=60)
        subprocess.run([str(exe)], check=True, timeout=10)
    print("Original blob:", blob(raw))
    print("Result blob:", blob(updated))
    print("Result SHA256:", hashlib.sha256(updated).hexdigest())
    print("PASS Dire Beast: Northrend route, 14 existing routes, exactly one energize and summon, absent target, non-player, rollback")

if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
