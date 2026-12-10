#pragma once
#include "NpcWorldFence.h"
#include "NativeContentPolicy.h"
#include "Map.h"
#include "TemporarySummon.h"
#include "ObjectMgr.h"
#include <cmath>
#include <thread>
#include <optional>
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
        if (!contentAllowsSpawn(n)||!context(n)||!std::isfinite(x)||!std::isfinite(y)||!std::isfinite(z)||!std::isfinite(o)) return false;
        Position pos;
        pos.Relocate(x,y,z,o);
        if (!pos.IsPositionValid()||!map_.IsGridLoaded(x,y)||!sObjectMgr->GetCreatureTemplate(n.entry))return false;
        if(n.instance&&map_.GetZoneId(x,y,z)!=n.instance)return false;
        if (!fence_.begin(n,freshClaim,exclusiveOwner,true))return false;
        const LivingWorldNpcTag tag{n.id,n.attempt,n.epoch};
        auto* summon=map_.SummonCreature(n.entry,pos,nullptr,0,nullptr,ObjectGuid::Empty,0,0,ObjectGuid::Empty,nullptr,&tag);
        if (!summon || !summon->IsInWorld() || summon->IsPreDelete() || summon->GetMap()!=&map_ ||
            summon->GetEntry()!=n.entry || summon->GetDBTableGUIDLow() || !summon->GetSummonerGUID().IsEmpty())return false;
        if (!matchesTag(*summon,n)||summon->GetSummonType()!=TEMPSUMMON_MANUAL_DESPAWN)return false;
        const auto& guid=summon->GetGUID();
        return fence_.bind(n,{guid.GetHighPart(),guid.GetLowPart()});
    }
    // Missing/unloaded entities are ambiguous. Never respawn or remove another
    // entity with the same entry, position or truncated GUID.
    bool adopt(const NpcIdentity& n,RuntimeGuid guid,bool freshRead,bool exclusiveOwner) {
        if(!context(n)||!freshRead||!exclusiveOwner||!resolveExact(n,guid))return false;
        return fence_.adopt(n,guid,true,true,true);
    }
    std::optional<RuntimeGuid> boundGuid(const NpcIdentity& n) const {
        if(!context(n))return {};
        auto* item=fence_.owned(n.id);
        if(!item||!(item->identity==n))return {};
        return item->guid;
    }
    bool observed(const NpcIdentity& n) {
        return context(n)&&resolve(n)!=nullptr;
    }
    CleanupResult cleanup(const NpcIdentity& n,bool durableRetired,bool freshRead,bool drain=false) {
        if (!context(n)||!durableRetired||!freshRead)return CleanupResult::NotAuthorized;
        auto* item=fence_.owned(n.id);
        if (!item||!(item->identity==n))return CleanupResult::NotAuthorized;
        auto* c=resolve(n);
        if (!c)return CleanupResult::Deferred;
        // Preserve the native corpse/loot/skin lifecycle for both bots and players.
        // Wait for the core to transition CORPSE to DEAD; never expedite loot decay.
        if(!c->IsAlive()&&c->getDeathState()!=DEAD)return CleanupResult::Deferred;
        if(drain&&!c->IsAlive())return CleanupResult::Deferred; // never rearm a dead NPC as a clean drain
        const auto& guid=c->GetGUID();
        if(!fence_.authorizesCleanup(n,{guid.GetHighPart(),guid.GetLowPart()},true,true,true))return CleanupResult::NotAuthorized;
        if(!fence_.markCleanup(n.id))return CleanupResult::Uncertain;
        c->UnSummon();
        return CleanupResult::RemovalRequested; // removal requested, not synchronous confirmation
    }
private:
    bool context(const NpcIdentity& n)const {
        return std::this_thread::get_id()==thread_&&map_.IsLivingWorldUpdateThread()&&n.valid()&&map_.GetId()==n.map&&map_.GetInstanceId()==n.instance&&
            !map_.Instanceable()&& (n.instance?map_.CanCreatedZone()&&dynamic_cast<ZoneMap*>(&map_)!=nullptr:!map_.CanCreatedZone());
    }
    TempSummon* resolve(const NpcIdentity& n) {
        auto* owned=fence_.owned(n.id);
        if(!owned||!(owned->identity==n))return nullptr;
        return resolveExact(n,owned->guid);
    }
    static bool matchesTag(const TempSummon& summon,const NpcIdentity& n) {
        const auto& tag=summon.GetLivingWorldNpcTag();
        return tag.Valid()&&tag.logicalId==n.id&&tag.attempt==n.attempt&&tag.epoch==n.epoch;
    }
    TempSummon* resolveExact(const NpcIdentity& n,RuntimeGuid raw) {
        if(!raw.valid())return nullptr;
        ObjectGuid guid;guid.SetRawValue(raw.high,raw.low);
        auto* c=map_.GetCreature(guid);
        if(!c||!c->IsInWorld()||c->IsPreDelete()||c->IsDelete()||c->GetMap()!=&map_||
            c->GetEntry()!=n.entry||c->GetGUID()!=guid||c->GetDBTableGUIDLow())return nullptr;
        auto* summon=c->ToTempSummon();
        if(!summon||!matchesTag(*summon,n)||!summon->GetSummonerGUID().IsEmpty()||summon->GetSummonType()!=TEMPSUMMON_MANUAL_DESPAWN)return nullptr;
        return summon;
    }
    Map& map_;
    std::thread::id thread_;
    NpcWorldFence fence_;
};
}
