#pragma once
#include "MapNpcCoordinator.h"
#include "LegionNpcAdapter.h"
#include <memory>
namespace demoncore::living {
// Only construct after an exclusive durable owner acquisition/readback.
// The caller must serialize stage changes against effect dispatch and persist
// every receipt; this class alone does not authorize gameplay or DB release.
class NativeMapNpcCoordinator {
public:
    explicit NativeMapNpcCoordinator(std::uint64_t epoch):epoch_(epoch),queue_(epoch){}
    MapNpcCoordinator& mailbox(){return queue_;}
    void onMapTick(Map& map) {
        if(!map.IsLivingWorldUpdateThread()||map.Instanceable()||!validWorldRoute(map.GetId(),map.GetInstanceId()))return;
        if(map.CanCreatedZone()&&!dynamic_cast<ZoneMap*>(&map))return;
        if(auto probe=queue_.takeProbe(map.GetId(),map.GetInstanceId(),true)) {
            Position pos;pos.Relocate(probe->x,probe->y,probe->z,probe->o);
            bool ready=contentAllowsSpawn(probe->npc)&&pos.IsPositionValid()&&map.IsGridLoaded(probe->x,probe->y)&&
                sObjectMgr->GetCreatureTemplate(probe->npc.entry)&&
                (!probe->npc.instance||map.GetZoneId(probe->x,probe->y,probe->z)==probe->npc.instance);
            queue_.completeProbe(probe->npc,ready);
        }
        auto cmd=queue_.take(map.GetId(),map.GetInstanceId(),true);
        if(!cmd)return;
        std::shared_ptr<LegionNpcAdapter> adapter;
        {
            std::lock_guard<std::mutex> g(registryLock_);
            auto it=adapters_.find(std::make_pair(map.GetId(),map.GetInstanceId()));
            if(it==adapters_.end()) {
                if(adapters_.size()>=64){queue_.stop();return;}
                it=adapters_.emplace(std::make_pair(map.GetId(),map.GetInstanceId()),Entry{&map,std::make_shared<LegionNpcAdapter>(map,epoch_)}).first;
            }
            // Never reuse an adapter for a replacement map; fail closed instead.
            if(it->second.map!=&map){queue_.stop();return;}
            adapter=it->second.adapter;
        }
        if(cmd->deadline<=std::chrono::steady_clock::now()){queue_.stop();return;}
        if(cmd->op==MapNpcOp::Spawn) {
            const bool ok=adapter->spawn(cmd->npc,cmd->x,cmd->y,cmd->z,cmd->o,true,true);
            const auto guid=adapter->boundGuid(cmd->npc);
            if(!queue_.finishSpawn(cmd->npc,guid.value_or(RuntimeGuid{}),ok&&guid.has_value()))queue_.stop();
            return;
        }
        auto actual=adapter->boundGuid(cmd->npc);
        if(!actual) {
            if(!adapter->adopt(cmd->npc,cmd->guid,true,true)){queue_.stop();return;}
            actual=adapter->boundGuid(cmd->npc);
        }
        if(!actual||!(*actual==cmd->guid)){queue_.stop();return;}
        const auto& n=cmd->npc;
        const bool died=queue_.knowsDeath({n.map,n.instance,n.id,n.attempt,n.epoch,cmd->guid});
        const auto result=adapter->cleanup(cmd->npc,true,true,cmd->op==MapNpcOp::Drain&&!died);
        if(result==CleanupResult::Deferred) {if(!queue_.deferRemoval(*cmd))queue_.stop();}
        else if(result!=CleanupResult::RemovalRequested)queue_.stop();
        // No success here; native post-delete callback is required.
    }
    void onDeath(const NpcDeathNotice& n) {
        if(n.epoch==epoch_&&!queue_.nativeDeath(n))queue_.stop();
    }
    void onRemoved(std::uint32_t map,std::uint32_t instance,std::uint64_t id,std::uint64_t attempt,std::uint64_t epoch,RuntimeGuid guid,bool wasAlive) {
        if(epoch!=epoch_)return;
        if(!queue_.nativeRemoved(map,instance,id,attempt,epoch,guid,wasAlive))queue_.stop();
    }
    void onMapDestroyed(Map& map) {
        std::lock_guard<std::mutex> g(registryLock_);
        auto it=adapters_.find(std::make_pair(map.GetId(),map.GetInstanceId()));
        if(it!=adapters_.end()&&it->second.map==&map){queue_.stop();adapters_.erase(it);}
    }
private:
    struct Entry {Map* map;std::shared_ptr<LegionNpcAdapter> adapter;};
    std::uint64_t epoch_;
    MapNpcCoordinator queue_;
    std::mutex registryLock_;
    std::map<std::pair<std::uint32_t,std::uint32_t>,Entry> adapters_;
};
}
