"""Verify the exact pinned Creeping Venom periodic handler in isolation."""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

M = json.loads(pathlib.Path(__file__).with_name("patch.json").read_text())

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def extract(raw):
    part = raw.decode("utf-8").split("class spell_rog_creeping_venom_AuraScript : public AuraScript", 1)[1]
    return part.split("void OnTick(AuraEffect const* /*aurEff*/)", 1)[1].split("void Register() override", 1)[0].strip()

def main(source):
    raw = source.read_bytes()
    assert blob(raw) == M["blob"]
    old, new = M["old"].encode(), M["new"].encode()
    assert raw.count(old) == 1
    updated = raw.replace(old, new, 1)
    assert updated.count(new) == 1 and updated.replace(new, old, 1) == raw
    assert extract(raw) == M["old"] and extract(updated) == M["new"]
    cpp = r"""
#include <cassert>
struct Unit {
    bool moving=false, crippling=false;
    int GetGUID(){return 1;}
    bool isMoving(){return moving;}
    bool HasAura(int id,int guid){assert(id==3409 && guid==1);return crippling;}
};
struct Aura {int refreshes=0;void RefreshDuration(){++refreshes;}};
struct Script {
    Unit* caster; Unit* target; Aura aura;
    Unit* GetCaster(){return caster;}
    Unit* GetTarget(){return target;}
    Aura* GetAura(){return &aura;}
    void original() """ + extract(raw) + "\nvoid revised() " + extract(updated) + r"""
};
int main(){
    Unit caster,target;
    for(int mask=0;mask<16;++mask){
        target.moving=(mask&1)!=0;
        target.crippling=(mask&2)!=0;
        Script s{(mask&4)?&caster:nullptr,(mask&8)?&target:nullptr,{}};
        bool valid=(mask&4)&&(mask&8);
        s.original();
        assert(s.aura.refreshes==int(valid&&target.moving&&target.crippling));
        s.aura.refreshes=0;
        s.revised();
        assert(s.aura.refreshes==int(valid&&target.moving));
        s.revised();
        assert(s.aura.refreshes==2*int(valid&&target.moving));
    }
}
"""
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "test.cpp"
        exe = pathlib.Path(d) / "test"
        path.write_text(cpp)
        subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic", "-fsanitize=undefined", "-fno-sanitize-recover=all", str(path), "-o", str(exe)], check=True, timeout=60)
        subprocess.run([str(exe)], check=True, timeout=10)
    print("Original blob:", blob(raw))
    print("Result blob:", blob(updated))
    print("Result SHA256:", hashlib.sha256(updated).hexdigest())
    print("PASS: 16 movement/poison/caster/target states, repeated ticks and exact rollback")

if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
