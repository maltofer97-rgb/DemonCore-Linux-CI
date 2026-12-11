"""Exact-source coordinate bounds regression on top of the verified six-edit candidate."""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
ROOT=pathlib.Path(__file__).resolve().parent
CLASSES=ROOT.parent
sys.path.insert(0,str(CLASSES/"talent-login-combined"))
import verify
M=json.loads((ROOT/"patch.json").read_text())
PREFLIGHT=CLASSES/"talent-combined"/"parents"/"talent-replacement-preflight"
def rep(s,old,new):
    verify.require(s.count(old)==1,"Fixture anchor drift: "+old)
    return s.replace(old,new,1)
def main(source,enums,logs):
    raw=source.read_bytes()
    verify.require(verify.blob(enums.read_bytes())==M["dbc_enums_blob"],"DBCEnums.h identity")
    for decl in ["static uint8 const MAX_TALENT_TIERS = 7;","static uint8 const MAX_TALENT_COLUMNS = 3;","static uint8 const MAX_PVP_TALENT_TIERS = 6;"]:
        verify.require(decl.encode() in enums.read_bytes(),"Native dimension mismatch")
    verify.require(verify.blob((CLASSES/"talent-login-combined"/"combined.json").read_bytes())==M["base_manifest_blob"],"Base manifest drift")
    verify.require(verify.blob((PREFLIGHT/"patch.json").read_bytes())==M["preflight_manifest_blob"],"Preflight manifest drift")
    fixture=PREFLIGHT/"test_preflight.py"
    verify.require(verify.blob(fixture.read_bytes())==M["preflight_fixture_blob"],"Preflight fixture drift")
    combined=verify.main(source,logs)
    verify.require(verify.identity(combined,M["base_blob"],M["base_sha256"]),"Base output drift")
    prior=json.loads((PREFLIGHT/"patch.json").read_text())
    verify.require([e["new"] for e in prior["edits"]]==[e["old"] for e in M["edits"]],"Not exact prior replacements")
    result=verify.replace(combined,M["edits"])
    verify.require(verify.replace(result,verify.reverse(M["edits"]))==combined,"Coordinate rollback")
    # Compose directly from the original as a second independent ordering.
    groups=[]
    for parent in verify.M["parents"]:
        folder=(CLASSES/"talent-combined" if parent["pr"]<54 else CLASSES/"talent-login-combined")/"parents"/parent["directory"]
        edits=json.loads((folder/"patch.json").read_text())["edits"]
        if parent["pr"]==51:
            edits=[{"old":old["old"],"new":new["new"]} for old,new in zip(edits,M["edits"])]
        groups.extend(edits)
    verify.require(verify.replace(raw,groups)==result,"Direct composition differs")
    verify.require(verify.replace(result,verify.reverse(groups))==raw,"Full original rollback")
    # Replay the original preflight regression against the revised exact methods.
    spec=importlib.util.spec_from_file_location("preflight_fixture",fixture)
    f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
    decl=rep(f.DECL,"MAX_TALENT_COLUMNS=3,MAX_TALENT_TIERS=7;","MAX_TALENT_COLUMNS=3,MAX_TALENT_TIERS=7,MAX_PVP_TALENT_TIERS=6;")
    decl=rep(decl,"TierID,OverrideSpellID;};","TierID,OverrideSpellID;uint32 ColumnIndex=0;};")
    decl=rep(decl,"struct DB2 {",r"""
unsigned normalLookups=0,invalidNormal=0,honorLookups=0,invalidHonor=0,pvpLookups=0;
template<class T,std::size_t N> struct Checked {
    std::array<T,N> data{};
    T& operator[](std::size_t i){
        ++normalLookups;if(i>=N){++invalidNormal;return data[0];}return data[i];
    }
};
struct DB2 {""")
    decl=rep(decl,"std::vector<TalentEntry const*> _talentByPos[13][7][3];","Checked<Checked<Checked<std::vector<TalentEntry const*>,3>,7>,13> _talentByPos;")
    decl=rep(decl,"uint32 GetRequiredHonorLevelForPvpTalent(PvpTalentEntry const*){return 0;}","uint32 GetRequiredHonorLevelForPvpTalent(PvpTalentEntry const* t){++honorLookups;if(t->TierID>=6||t->ColumnIndex>=3)++invalidHonor;return 0;}")
    decl=rep(decl,"{return pvp[c];}","{++pvpLookups;return pvp[c];}")
    decl=rep(decl,"unsigned removes=0,learns=0,overrides=0,adds=0;","unsigned removes=0,learns=0,overrides=0,adds=0;uint32 unlocked=7,prestige=0;")
    decl=rep(decl,"?71:7;","?71:unlocked;")
    decl=rep(decl,"uint32 GetPrestigeLevel(){return 0;}","uint32 GetPrestigeLevel(){return prestige;}")
    decl=rep(decl,"bool LearnPvpTalent(uint16);bool LearnPvpTalentOriginal(uint16);","bool LearnPvpTalent(uint16);bool LearnPvpTalentOriginal(uint16);bool LearnTalentPrior(uint32);bool LearnPvpTalentPrior(uint16);")
    methods=[]
    for original,edit in zip(prior["edits"],M["edits"]):
        name="LearnPvpTalent" if original["old"].startswith("bool Player::LearnPvpTalent(") else "LearnTalent"
        methods.extend([original["old"].replace("Player::"+name+"(","Player::"+name+"Original(",1),
                        edit["old"].replace("Player::"+name+"(","Player::"+name+"Prior(",1),edit["new"]])
    test=rep(f.TEST,"int main(){","void preflightRegression(){")
    extra=r"""
void counters(){normalLookups=invalidNormal=honorLookups=invalidHonor=pvpLookups=0;}
void unchanged(Player const& p){assert(p.removes==0&&p.learns==0&&p.adds==0&&p.overrides==0&&p.talents.count(1)&&p.pvp.count(201));}
int main(){
    preflightRegression();
    // Original #51 still attempted a bad lookup: instrumented fake table,
    // not an actual out-of-bounds memory access.
    setup();auto p=player();p.unlocked=8;sTalentStore.entries.at(3).TierID=7;
    counters();p.LearnTalentPrior(3);assert(invalidNormal>0);
    setup();p=player();sTalentStore.entries.at(3).ColumnIndex=3;
    counters();p.LearnTalentPrior(3);assert(invalidNormal>0);
    setup();p=player();sPvpTalentStore.entries.at(3).TierID=6;
    counters();p.LearnPvpTalentPrior(3);assert(invalidHonor>0);
    // All ordinary uint8 row/column coordinates: invalid entries must
    // return before table access or mutation, even with bad unlocked count.
    for(unsigned row=0;row<256;++row)for(unsigned col=0;col<256;++col){
        if(row<7&&col<3)continue;
        setup();p=player();p.unlocked=256;
        sTalentStore.entries.at(3).TierID=row;sTalentStore.entries.at(3).ColumnIndex=col;
        counters();assert(!p.LearnTalent(3));unchanged(p);assert(normalLookups==0&&invalidNormal==0);
    }
    // Valid coordinates: place the selected entry at its exact slot and
    // compare the revised function with the already tested #51 function.
    for(unsigned row=0;row<7;++row)for(unsigned col=0;col<3;++col){
        setup();auto& t=sTalentStore.entries.at(3);t.TierID=row;t.ColumnIndex=col;
        sDB2Manager._talentByPos[1][row][col].insert(sDB2Manager._talentByPos[1][row][col].begin(),&t);
        auto old=player();p=old;assert(old.LearnTalentPrior(3)&&p.LearnTalent(3));same(old,p);
    }
    for(unsigned row=0;row<6;++row)for(unsigned col=0;col<3;++col)
        for(unsigned prestige:{0u,1u}){
            setup();auto& t=sPvpTalentStore.entries.at(3);t.TierID=row;t.ColumnIndex=col;
            auto old=player();old.prestige=prestige;p=old;
            assert(old.LearnPvpTalentPrior(3)&&p.LearnPvpTalent(3));same(old,p);
        }
    for(uint32 row:{0u,5u,6u,7u,255u,256u,0xffffffffu})
        for(uint32 col:{0u,2u,3u,255u,256u,0xffffffffu})
            for(unsigned prestige:{0u,1u}){
                if(row<6&&col<3)continue;
                setup();p=player();p.prestige=prestige;
                sPvpTalentStore.entries.at(3).TierID=row;sPvpTalentStore.entries.at(3).ColumnIndex=col;
                counters();assert(!p.LearnPvpTalent(3));unchanged(p);
                assert(honorLookups==0&&invalidHonor==0&&pvpLookups==0);
            }
    setup();p=player();p.unlocked=0;counters();assert(!p.LearnTalent(3));unchanged(p);assert(normalLookups==0);
}
"""
    with tempfile.TemporaryDirectory() as d:
        cpp=pathlib.Path(d)/"test.cpp";exe=pathlib.Path(d)/"test"
        cpp.write_text(decl+"\n"+"\n".join(methods)+"\n"+test+extra)
        subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],check=True,timeout=60)
        subprocess.run([str(exe)],check=True,timeout=30)
    (logs/"coordinate-source-identity.json").write_text(json.dumps({"base_blob":verify.blob(combined),"base_sha256":verify.sha(combined),"result_blob":verify.blob(result),"result_sha256":verify.sha(result),"dbc_enums_blob":M["dbc_enums_blob"],"rollback":True},indent=2)+"\n")
    print("Combined coordinate result blob:",verify.blob(result))
    print("Combined coordinate result SHA256:",verify.sha(result))
    print("PASS exact coordinate guards: 65515 invalid ordinary coordinates, 21 valid normal slots, 18 valid PvP slots at both prestige states, malformed uint32 PvP boundaries, prior preflight parity, direct composition and rollback")
    return result
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
