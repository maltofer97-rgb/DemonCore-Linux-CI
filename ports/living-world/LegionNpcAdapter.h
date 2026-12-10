#pragma once
#include "NpcWorldFence.h"
#include "Map.h"
#include "TemporarySummon.h"
#include "ObjectMgr.h"
#include <cmath>
#include <thread>
namespace demoncore::living {
// Must be constructed and used only by the map's own update thread.
// No automatic activation: a trusted coordinator must provide a newly won
// durable claim, a current stage readback, exclusive ownership and reviewed
// coordinates. A previous process's attempt must never be passed as fresh.
class LegionNpcAdapter {
public:
    LegionNpcAdapter(Map& map,std::uint64_t processEpoch)
        : map_(map),thread_(std::this_thread::get_id()),fence_(processEpoch){}
    LegionNpcAdapter(const LegionNpcAdapter&)=delete;
    LegionNpcAdapter& operator=(const LegionNpcAdapter&)=delete;
    bool spawn(const NpcIdentity& n,float x,float y,float z,float o,bool freshClaim,bool exclusiveOwner) {
        if (!context(n)||!std::isfinite(x)||!std::isfinite(y)||!std::isfinite(z)||!std::isfinite(o)) return false;
        Position pos;
        pos.Relocate(x,y,z,o);
        if (!pos.IsPositionValid()||!map_.IsGridLoaded(x,y)||!sObjectMgr->GetCreatureTemplate(n.entry))return false;
        if (!fence_.begin(n,freshClaim,exclusiveOwner,true))return false;
        auto* summon=map_.SummonCreature(n.entry,pos);
        if (!summon || !summon->IsInWorld() || summon->IsPreDelete() || summon->GetMap()!=&map_ ||
            summon->GetEntry()!=n.entry || summon->GetDBTableGUIDLow() || !summon->GetSummonerGUID().IsEmpty())return false;
        summon->SetTempSummonType(TEMPSUMMON_MANUAL_DESPAWN);
        const auto& guid=summon->GetGUID();
        return fence_.bind(n,{guid.GetHighPart(),guid.GetLowPart()});
    }
    // Missing/unloaded entities are ambiguous. Never respawn or remove another
    // entity with the same entry, position or truncated GUID.
    bool observed(const NpcIdentity& n) {
        return context(n)&&resolve(n)!=nullptr;
    }
    CleanupResult cleanup(const NpcIdentity& n,bool durableRetired,bool freshRead) {
        if (!context(n)||!durableRetired||!freshRead)return CleanupResult::NotAuthorized;
        auto* item=fence_.owned(n.id);
        if (!item||!(item->identity==n))return CleanupResult::NotAuthorized;
        auto* c=resolve(n);
        if (!c)return CleanupResult::Deferred;
        const auto& guid=c->GetGUID();
        if(!fence_.authorizesCleanup(n,{guid.GetHighPart(),guid.GetLowPart()},true,true,true))return CleanupResult::NotAuthorized;
        if(!fence_.markCleanup(n.id))return CleanupResult::Uncertain;
        c->UnSummon();
        return CleanupResult::RemovalRequested; // removal requested, not synchronous confirmation
    }
private:
    bool context(const NpcIdentity& n)const {
        return std::this_thread::get_id()==thread_&&n.valid()&&map_.GetId()==n.map&&map_.GetInstanceId()==n.instance&&
            !map_.Instanceable()&&!map_.CanCreatedZone();
    }
    TempSummon* resolve(const NpcIdentity& n) {
        auto* owned=fence_.owned(n.id);
        if(!owned||!(owned->identity==n))return nullptr;
        ObjectGuid guid;guid.SetRawValue(owned->guid.high,owned->guid.low);
        auto* c=map_.GetCreature(guid);
        if(!c||!c->IsInWorld()||c->IsPreDelete()||c->IsDelete()||c->GetMap()!=&map_||
            c->GetEntry()!=n.entry||c->GetGUID()!=guid||c->GetDBTableGUIDLow())return nullptr;
        auto* summon=c->ToTempSummon();
        if(!summon||!summon->GetSummonerGUID().IsEmpty()||summon->GetSummonType()!=TEMPSUMMON_MANUAL_DESPAWN)return nullptr;
        return summon;
    }
    Map& map_;
    std::thread::id thread_;
    NpcWorldFence fence_;
};
}
