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
    # Only actual deletion, not absence or a queued removal, produces a receipt.
    change(source,"void Map::RemoveFromMap(T *obj, bool remove)\n{\n    if (Creature* creature = obj->ToCreature())",
        """void Map::RemoveFromMap(T *obj, bool remove)
{
    LivingWorldNpcTag lwRemovedTag{};
    ObjectGuid lwRemovedGuid;
    bool lwWasAlive=false;
    if (remove)
        if (Creature* creature = obj->ToCreature())
            if (TempSummon* summon = creature->ToTempSummon())
            {
                lwRemovedTag = summon->GetLivingWorldNpcTag();
                lwRemovedGuid = summon->GetGUID();
                lwWasAlive = summon->IsAlive();
            }
    if (Creature* creature = obj->ToCreature())""")
    change(source,"        DeleteFromWorld(obj);\n    }\n}\n\ntemplate<>\nvoid Map::RemoveFromMap(Transport* obj, bool remove)",
        """        DeleteFromWorld(obj);
        if (lwRemovedTag.Valid())
            sScriptMgr->OnLivingWorldNpcRemoved(GetId(), GetInstanceId(), lwRemovedTag.logicalId, lwRemovedTag.attempt,
                lwRemovedTag.epoch, lwRemovedGuid.GetHighPart(), lwRemovedGuid.GetLowPart(), lwWasAlive);
    }
}

template<>
void Map::RemoveFromMap(Transport* obj, bool remove)""")
    change(source,"    m_Functions.Update(t_diff);\n\n    _dynamicTree.update(t_diff);",
        "    sScriptMgr->OnLivingWorldMapUpdate(this);\n    m_Functions.Update(t_diff);\n\n    _dynamicTree.update(t_diff);")
    script_h="src/server/game/Scripting/ScriptMgr.h"
    change(script_h,"        virtual void OnUpdate(uint32 /*diff*/) { }\n\n        // Called when the world is started.",
        """        virtual void OnUpdate(uint32 /*diff*/) { }
        virtual void OnLivingWorldMapUpdate(Map*) { }
        virtual void OnLivingWorldNpcRemoved(uint32, uint32, uint64, uint64, uint64, uint64, uint64, bool) { }
        virtual void OnLivingWorldMapDestroyed(Map*) { }

        // Called when the world is started.""")
    change(script_h,"        void OnWorldUpdate(uint32 diff);",
        """        void OnWorldUpdate(uint32 diff);
        void OnLivingWorldMapUpdate(Map* map);
        void OnLivingWorldNpcRemoved(uint32 map, uint32 instance, uint64 id, uint64 attempt, uint64 epoch, uint64 high, uint64 low, bool wasAlive);
        void OnLivingWorldMapDestroyed(Map* map);""")
    script_cpp="src/server/game/Scripting/ScriptMgr.cpp"
    change(script_cpp,"void ScriptMgr::OnWorldUpdate(uint32 diff)\n{",
        """void ScriptMgr::OnLivingWorldMapUpdate(Map* map)
{
    FOREACH_SCRIPT(WorldScript)->OnLivingWorldMapUpdate(map);
}
void ScriptMgr::OnLivingWorldNpcRemoved(uint32 map, uint32 instance, uint64 id, uint64 attempt, uint64 epoch, uint64 high, uint64 low, bool wasAlive)
{
    FOREACH_SCRIPT(WorldScript)->OnLivingWorldNpcRemoved(map, instance, id, attempt, epoch, high, low, wasAlive);
}
void ScriptMgr::OnLivingWorldMapDestroyed(Map* map)
{
    FOREACH_SCRIPT(WorldScript)->OnLivingWorldMapDestroyed(map);
}
void ScriptMgr::OnWorldUpdate(uint32 diff)
{""")
    change(source,"Map::~Map()\n{\n    sScriptMgr->OnDestroyMap(this);",
        "Map::~Map()\n{\n    sScriptMgr->OnLivingWorldMapDestroyed(this);\n    sScriptMgr->OnDestroyMap(this);")
    creature="src/server/game/Entities/Creature/Creature.cpp"
    change(creature,'#include "Creature.h"','#include "Creature.h"\n#include "TemporarySummon.h"\n#include "ScriptMgr.h"')
    change(creature,"void Creature::setDeathState(DeathState s)\n{\n    Unit::setDeathState(s);",
        """void Creature::setDeathState(DeathState s)
{
    Unit::setDeathState(s);
    if (s == JUST_DIED)
        if (auto* summon = ToTempSummon())
        {
            auto const& tag = summon->GetLivingWorldNpcTag();
            if (tag.Valid())
                sScriptMgr->OnLivingWorldNpcDeath(GetMapId(), GetInstanceId(), tag.logicalId, tag.attempt, tag.epoch,
                    GetGUID().GetHighPart(), GetGUID().GetLowPart());
        }""")
    change(creature,"void Creature::Respawn(bool force, uint32 timer /*= 3*/)\n{",
        """void Creature::Respawn(bool force, uint32 timer /*= 3*/)
{
    if (auto* summon = ToTempSummon())
        if (summon->GetLivingWorldNpcTag().Valid())
            return;""")
    # Keep a dead tagged summon available for explicitly authorized cleanup.
    # Do not suppress normal corpse AI or loot processing before DEAD.
    change("src/server/game/Entities/Creature/TemporarySummon.cpp",
        "    Creature::Update(diff);\n\n    if (m_deathState == DEAD)\n    {",
        """    if (_livingWorldNpcTag.Valid() && m_deathState == DEAD)
        return;
    Creature::Update(diff);

    if (m_deathState == DEAD)
    {
        if (_livingWorldNpcTag.Valid())
            return;""")
    change(script_h,"        virtual void OnLivingWorldNpcRemoved(uint32, uint32, uint64, uint64, uint64, uint64, uint64, bool) { }",
        "        virtual void OnLivingWorldNpcRemoved(uint32, uint32, uint64, uint64, uint64, uint64, uint64, bool) { }\n        virtual void OnLivingWorldNpcDeath(uint32, uint32, uint64, uint64, uint64, uint64, uint64) { }")
    change(script_h,"        void OnLivingWorldMapDestroyed(Map* map);",
        "        void OnLivingWorldMapDestroyed(Map* map);\n        void OnLivingWorldNpcDeath(uint32 map, uint32 instance, uint64 id, uint64 attempt, uint64 epoch, uint64 high, uint64 low);")
    change(script_cpp,"void ScriptMgr::OnLivingWorldMapDestroyed(Map* map)",
        """void ScriptMgr::OnLivingWorldNpcDeath(uint32 map, uint32 instance, uint64 id, uint64 attempt, uint64 epoch, uint64 high, uint64 low)
{
    FOREACH_SCRIPT(WorldScript)->OnLivingWorldNpcDeath(map, instance, id, attempt, epoch, high, low);
}
void ScriptMgr::OnLivingWorldMapDestroyed(Map* map)""")
    # Atomic coalesced hints in native managers; no script calls or pointers.
    # No interpretation as completion, no rewards and no additional schedules.
    signals=root/"src/server/game/Globals/NativeInvasionSignals.h"
    if signals.exists():raise ValueError("Unexpected existing native signal header")
    files[signals]=pathlib.Path(__file__).with_name("NativeInvasionSignals.h").read_bytes()
    quest_h="src/server/game/Globals/QuestData.h"
    change(quest_h,"#define _QuestDataStoreh_","#define _QuestDataStoreh_\n#include \"NativeInvasionSignals.h\"")
    change(quest_h,"    std::atomic<bool> needWait;",
        "    std::atomic<bool> needWait;\n    uint32 ConsumeLivingWorldQuestSignals() noexcept { return _lwQuestSignals.consume(); }")
    change(quest_h,"private:\n    void LoadAreaQuestRelations();",
        "private:\n    demoncore::living::NativeQuestSignals _lwQuestSignals;\n    void LoadAreaQuestRelations();")
    quest_cpp="src/server/game/Globals/QuestData.cpp"
    change(quest_cpp,"    CharacterDatabase.CommitTransaction(trans);\n}\n\nvoid QuestDataStoreMgr::CleanupExpiredWorldQuestStates()",
        """    CharacterDatabase.CommitTransaction(trans);
    _lwQuestSignals.mark(demoncore::living::NativeQuestSignals::Save);
}

void QuestDataStoreMgr::CleanupExpiredWorldQuestStates()""")
    change(quest_cpp,"                if (worldQuest->quest && worldQuest->quest->IsLegionInvasion())\n                    WorldLegionInvasionZoneID = 0;",
        """                if (worldQuest->quest && worldQuest->quest->IsLegionInvasion())
                {
                    if (WorldLegionInvasionZoneID != 0)
                        _lwQuestSignals.mark(demoncore::living::NativeQuestSignals::Expiry);
                    WorldLegionInvasionZoneID = 0;
                }""")
    change(quest_cpp,"    needWait = false;\n}\n\nvoid QuestDataStoreMgr::SetQuestObjectiveBuggedState",
        "    needWait = false;\n    _lwQuestSignals.mark(demoncore::living::NativeQuestSignals::Reset);\n}\n\nvoid QuestDataStoreMgr::SetQuestObjectiveBuggedState")
    change(quest_cpp,"    }\n}\n\nvoid QuestDataStoreMgr::ForceStartLegionAssault",
        "    }\n    _lwQuestSignals.mark(demoncore::living::NativeQuestSignals::Clear);\n}\n\nvoid QuestDataStoreMgr::ForceStartLegionAssault")
    change(quest_cpp,"    needWait = false;\n}\n\nuint32 QuestDataStoreMgr::GetWorldQuestFactionAnalog",
        "    needWait = false;\n    _lwQuestSignals.mark(demoncore::living::NativeQuestSignals::Reset);\n}\n\nuint32 QuestDataStoreMgr::GetWorldQuestFactionAnalog")
    event_h="src/server/game/Events/GameEventMgr.h"
    change(event_h,'#include "SharedDefines.h"','#include "SharedDefines.h"\n#include "NativeInvasionSignals.h"')
    change(event_h,"    uint32 GetCountOfRepeatEvent(uint32 event) const;\nprivate:",
        """    uint32 GetCountOfRepeatEvent(uint32 event) const;
    uint64 ConsumeLivingWorldEventSignals() noexcept { return _lwEventSignals.consume(); }
private:
    demoncore::living::NativeEventSignals _lwEventSignals;""")
    event_cpp="src/server/game/Events/GameEventMgr.cpp"
    change(event_cpp,"        sOutdoorPvPMgr->HandleGameEventStart(event_id);\n        return false;",
        "        sOutdoorPvPMgr->HandleGameEventStart(event_id);\n        _lwEventSignals.mark(event_id);\n        return false;")
    change(event_cpp,"    sOutdoorPvPMgr->HandleGameEventStart(event_id);\n\n    return conditions_met;",
        "    sOutdoorPvPMgr->HandleGameEventStart(event_id);\n    _lwEventSignals.mark(event_id);\n\n    return conditions_met;")
    change(event_cpp,"}\n\nvoid GameEventMgr::LoadFromDB()",
        "    _lwEventSignals.mark(event_id);\n}\n\nvoid GameEventMgr::LoadFromDB()")
    # Validate all anchors before modifying any source.
    for p,data in files.items():p.write_bytes(data)

if __name__=="__main__":
    import sys
    install(sys.argv[1])
