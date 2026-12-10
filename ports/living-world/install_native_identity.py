"""Apply narrow, exact-anchor native changes to the pinned Legion checkout."""
import pathlib
import subprocess

def install(root):
    root=pathlib.Path(root)
    assert subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()=="4cf91b4806e285ab14d3053de13282783addf01f"
    files={}
    def change(path,old,new):
        p=root/path
        data=files.get(p,p.read_bytes())
        a,b=old.encode(),new.encode()
        if data.count(a)!=1: raise ValueError("Unexpected native anchor: "+path)
        files[p]=data.replace(a,b,1)
    summon="src/server/game/Entities/Creature/TemporarySummon.h"
    change(summon,"class TC_GAME_API TempSummon : public Creature",
        """// Module-owned metadata; not a client GUID and never serialized to world DB.
struct LivingWorldNpcTag
{
    uint64 logicalId=0,attempt=0,epoch=0;
    bool Valid() const { return logicalId && attempt && epoch; }
};
class TC_GAME_API TempSummon : public Creature""")
    change(summon,"        void SetTempSummonType(TempSummonType type);",
        """        void SetTempSummonType(TempSummonType type);
        bool SetLivingWorldNpcTag(LivingWorldNpcTag const& tag)
        {
            if (_livingWorldNpcTag.Valid() || !tag.Valid() || IsInWorld()) return false;
            _livingWorldNpcTag=tag;
            return true;
        }
        LivingWorldNpcTag const& GetLivingWorldNpcTag() const { return _livingWorldNpcTag; }""")
    change(summon,"        TempSummonType m_type;","        LivingWorldNpcTag _livingWorldNpcTag;\n        TempSummonType m_type;")
    header="src/server/game/Maps/Map.h"
    change(header,"class TempSummon;","class TempSummon;\nstruct LivingWorldNpcTag;")
    change(header,
        "TempSummon* SummonCreature(uint32 entry, Position const& pos, SummonPropertiesEntry const* properties = nullptr, uint32 duration = 0, Unit* summoner = nullptr, ObjectGuid targetGuid = ObjectGuid::Empty, uint32 spellId = 0, int32 vehId = 0, ObjectGuid viewerGuid = ObjectGuid::Empty, GuidUnorderedSet* viewersList = nullptr);",
        "TempSummon* SummonCreature(uint32 entry, Position const& pos, SummonPropertiesEntry const* properties = nullptr, uint32 duration = 0, Unit* summoner = nullptr, ObjectGuid targetGuid = ObjectGuid::Empty, uint32 spellId = 0, int32 vehId = 0, ObjectGuid viewerGuid = ObjectGuid::Empty, GuidUnorderedSet* viewersList = nullptr, LivingWorldNpcTag const* livingWorldTag = nullptr);")
    change(header,"        bool IsGridLoaded(float x, float y) const;","        bool IsGridLoaded(float x, float y) const;\n        bool IsLivingWorldUpdateThread() const;")
    source="src/server/game/Maps/Map.cpp"
    change(source,"void Map::Update(const uint32 t_diff)\n{", """namespace {
thread_local Map const* lwActiveMap = nullptr;
struct LivingWorldMapScope
{
    Map const* previous;
    explicit LivingWorldMapScope(Map const* map) : previous(lwActiveMap) { lwActiveMap=map; }
    ~LivingWorldMapScope() { lwActiveMap=previous; }
};
}
bool Map::IsLivingWorldUpdateThread() const { return lwActiveMap==this; }
void Map::Update(const uint32 t_diff)
{
    LivingWorldMapScope lwScope(this);""")
    change(source,
        "GuidUnorderedSet* viewersList /*= NULL*/)\n{\n    if (summoner && entry",
        "GuidUnorderedSet* viewersList /*= NULL*/, LivingWorldNpcTag const* livingWorldTag)\n{\n    if (livingWorldTag && (!livingWorldTag->Valid() || properties || duration || summoner || !targetGuid.IsEmpty() || spellId || vehId || !viewerGuid.IsEmpty() || viewersList))\n        return nullptr;\n    if (summoner && entry")
    change(source,"    TempSummon* summon = nullptr;\n    switch (mask)",
        "    if (livingWorldTag && mask != UNIT_MASK_SUMMON)\n        return nullptr;\n    TempSummon* summon = nullptr;\n    switch (mask)")
    change(source,"    summon->InitStats(duration);\n\n    if (!viewerGuid.IsEmpty())",
        """    if (livingWorldTag && !summon->SetLivingWorldNpcTag(*livingWorldTag))
    {
        delete summon;
        return nullptr;
    }
    summon->InitStats(duration);
    if (livingWorldTag)
        summon->SetTempSummonType(TEMPSUMMON_MANUAL_DESPAWN);

    if (!viewerGuid.IsEmpty())""")
    # Validate all anchors before modifying any source.
    for p,data in files.items():p.write_bytes(data)

if __name__=="__main__":
    import sys
    install(sys.argv[1])
