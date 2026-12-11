"""Exact-source teleport direction regression; a mock player, not a live realm."""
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

def handler(raw):
    section = raw.decode("utf-8").split("class spell_dru_teleport_moonglade : public SpellScriptLoader", 1)[1]
    return section.split("void HandleAfterCast()", 1)[1].split("void Register()", 1)[0].strip()

def main(source, distance):
    raw = source.read_bytes()
    assert blob(raw) == M["blob"]
    assert blob(distance.read_bytes()) == M["distance_blob"]
    assert b"float WorldObject::GetDistance(float x, float y, float z) const" in distance.read_bytes()
    old, new = M["old"].encode(), M["new"].encode()
    assert raw.count(old) == 1
    updated = raw.replace(old, new, 1)
    assert updated.count(new) == 1 and updated.replace(new, old, 1) == raw
    cpp = r"""
#include <cassert>
#include <cstdint>
struct Player;
struct Unit {
    virtual Player* ToPlayer(){return nullptr;}
    virtual ~Unit()=default;
};
struct Recall {};
struct Player : Unit {
    unsigned map=1, saved=0, outgoing=0, returning=0;
    float distance=0;
    Recall m_recallLoc;
    Player* ToPlayer() override{return this;}
    unsigned GetMapId(){return map;}
    float GetDistance(float,float,float){return distance;}
    float GetOrientation(){return 0;}
    void SaveRecallPosition(){++saved;}
    void TeleportTo(unsigned destination,float,float,float,float){
        assert(destination==1);++outgoing;
    }
    void TeleportTo(Recall const&){++returning;}
};
struct Script {
    Unit* caster;
    Unit* GetCaster(){return caster;}
    void original() """ + handler(raw) + "\nvoid revised() " + handler(updated) + r"""
};
void expect(Player const& p,unsigned out,unsigned back){
    assert(p.saved==out&&p.outgoing==out&&p.returning==back);
}
int main(){
    for(float d: {0.0f,99.9f,100.0f,100.1f,200.0f}){
        Player original,revised;original.distance=revised.distance=d;
        Script a{&original},b{&revised};a.original();b.revised();
        expect(original,d>100.0f,d<=100.0f);expect(revised,d>100.0f,d<=100.0f);
    }
    for(unsigned map: {0u,530u,571u,870u,1220u}){
        for(float d: {0.0f,99.9f,100.0f,100.1f,200.0f}){
            Player p;p.map=map;p.distance=d;
            Script s{&p};s.revised();expect(p,1,0);
        }
    }
    Unit nonPlayer;Script s{&nonPlayer};s.original();s.revised();
}
"""
    cpp = "#include <initializer_list>\n" + cpp
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "test.cpp"
        exe = pathlib.Path(d) / "test"
        path.write_text(cpp)
        subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic", str(path), "-o", str(exe)], check=True, timeout=60)
        subprocess.run([str(exe)], check=True, timeout=10)
    print("Original blob:", blob(raw))
    print("Result blob:", blob(updated))
    print("Result SHA256:", hashlib.sha256(updated).hexdigest())
    print("PASS Moonglade: same-map boundary parity, other-map outbound selection, non-player, exact rollback")

if __name__ == "__main__":
    main(*(pathlib.Path(x) for x in sys.argv[1:]))
