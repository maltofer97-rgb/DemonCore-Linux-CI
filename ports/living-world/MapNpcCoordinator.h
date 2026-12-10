#pragma once
#include "NpcWorldFence.h"
#include <chrono>
#include <deque>
#include <mutex>
#include <optional>
namespace demoncore::living {
enum class MapNpcOp { Spawn, Retire, Drain };
struct MapNpcCommand {
    NpcIdentity npc;
    RuntimeGuid guid;
    MapNpcOp op=MapNpcOp::Spawn;
    float x=0,y=0,z=0,o=0;
    std::chrono::steady_clock::time_point deadline;
};
struct NpcDeathNotice {
    std::uint32_t map=0,instance=0;
    std::uint64_t id=0,attempt=0,epoch=0;
    RuntimeGuid guid;
    bool valid()const{return validWorldRoute(map,instance)&&id&&attempt&&epoch&&guid.valid();}
    bool operator==(const NpcDeathNotice& n)const {
        return map==n.map&&instance==n.instance&&id==n.id&&attempt==n.attempt&&epoch==n.epoch&&guid==n.guid;
    }
};
struct MapNpcReceipt {
    NpcIdentity npc;
    RuntimeGuid guid;
    MapNpcOp op;
    bool removed=false,success=false;
};
// Only a trusted DB owner coordinator may submit verified readbacks.
// Map callbacks never carry pointers across threads. All operations bounded.
class MapNpcCoordinator {
public:
    explicit MapNpcCoordinator(std::uint64_t epoch):epoch_(epoch){}
    // Readiness probe never grants permission to mutate the world.
    bool requestProbe(const MapNpcCommand& c) {
        std::lock_guard<std::mutex> g(lock_);
        if(stopped_||draining_||probe_||!c.npc.valid()||c.npc.epoch!=epoch_||c.op!=MapNpcOp::Spawn||
            c.guid.valid()||c.deadline<=Clock::now()||c.deadline>Clock::now()+std::chrono::seconds(5))return false;
        probe_=c;probeResult_.reset();return true;
    }
    std::optional<MapNpcCommand> takeProbe(std::uint32_t map,std::uint32_t zone,bool onMapThread) {
        std::lock_guard<std::mutex> g(lock_);
        if(!onMapThread||stopped_||draining_||!probe_||probeTaken_||probe_->deadline<=Clock::now()||
            probe_->npc.map!=map||probe_->npc.instance!=zone)return {};
        probeTaken_=true;return probe_;
    }
    bool completeProbe(const NpcIdentity& n,bool ready) {
        std::lock_guard<std::mutex> g(lock_);
        if(!probe_||!probeTaken_||probeResult_||!(probe_->npc==n)||probe_->deadline<=Clock::now())return false;
        probeResult_=ready;return true;
    }
    std::optional<bool> pollProbe(const NpcIdentity& n) {
        std::lock_guard<std::mutex> g(lock_);
        if(!probe_||!(probe_->npc==n))return false;
        if(!probeResult_&&probe_->deadline>Clock::now())return {};
        bool ready=probeResult_.value_or(false)&&probe_->deadline>Clock::now();
        probe_.reset();probeResult_.reset();probeTaken_=false;return ready;
    }
    void cancelProbe() {
        std::lock_guard<std::mutex> g(lock_);
        probe_.reset();probeResult_.reset();probeTaken_=false;
    }
    bool submit(const MapNpcCommand& c) {
        std::lock_guard<std::mutex> g(lock_);
        if(!c.npc.valid()||c.npc.epoch!=epoch_||c.deadline<=Clock::now()||c.deadline>Clock::now()+std::chrono::seconds(c.op==MapNpcOp::Spawn?5:181)||
            stopped_||(draining_&&c.op==MapNpcOp::Spawn)||(c.op==MapNpcOp::Spawn?c.guid.valid():!c.guid.valid())||
            seen_.size()>=RecoveryLimit*3||pending_.size()+inflight_.size()+receipts_.size()>=RecoveryLimit||!seen_.emplace(c.npc.id,c.op).second)return false;
        pending_.push_back(c);return true;
    }
    std::optional<MapNpcCommand> take(std::uint32_t map,std::uint32_t instance,bool onMapThread) {
        std::lock_guard<std::mutex> g(lock_);
        if(!onMapThread||!validWorldRoute(map,instance)||stopped_)return {};
        for(auto it=pending_.begin();it!=pending_.end();++it) {
            if(it->npc.map!=map||it->npc.instance!=instance)continue;
            auto c=*it;pending_.erase(it);
            if(c.deadline<=Clock::now()||(draining_&&c.op==MapNpcOp::Spawn)){
                receipts_.push_back({c.npc,c.guid,c.op,false,false});return {};
            }
            if(!inflight_.emplace(c.npc.id,c).second) {
                stopped_=true;return {};
            }
            return c;
        }
        return {};
    }
    // Requeue only before any world effect, e.g. waiting for native corpse decay.
    bool deferRemoval(const MapNpcCommand& c) {
        std::lock_guard<std::mutex> g(lock_);
        auto it=inflight_.find(c.npc.id);
        if(stopped_||c.op==MapNpcOp::Spawn||it==inflight_.end()||
            !(it->second.npc==c.npc)||it->second.op!=c.op||!(it->second.guid==c.guid)||
            it->second.deadline!=c.deadline||c.deadline<=Clock::now())return false;
        pending_.push_back(it->second);inflight_.erase(it);return true;
    }
    bool finishSpawn(const NpcIdentity& n,RuntimeGuid guid,bool success) {
        std::lock_guard<std::mutex> g(lock_);
        auto it=inflight_.find(n.id);
        if(it==inflight_.end()||!(it->second.npc==n)||it->second.op!=MapNpcOp::Spawn)return false;
        if(success&&!guid.valid())return false;
        receipts_.push_back({n,guid,MapNpcOp::Spawn,false,success});
        inflight_.erase(it);return true;
    }
    // Native JUST_DIED notifications are immutable values, never Creature pointers.
    bool nativeDeath(const NpcDeathNotice& n) {
        std::lock_guard<std::mutex> g(lock_);
        if(stopped_||!n.valid()||n.epoch!=epoch_)return false;
        auto it=deaths_.find(n.id);
        if(it!=deaths_.end())return it->second==n;
        if(deaths_.size()>=RecoveryLimit)return false;
        deaths_.emplace(n.id,n);pendingDeaths_.push_back(n);return true;
    }
    bool knowsDeath(const NpcDeathNotice& n) {
        std::lock_guard<std::mutex> g(lock_);
        auto it=deaths_.find(n.id);return it!=deaths_.end()&&it->second==n;
    }
    std::optional<NpcDeathNotice> deathNotice() {
        std::lock_guard<std::mutex> g(lock_);
        if(pendingDeaths_.empty())return {};
        auto n=pendingDeaths_.front();pendingDeaths_.pop_front();return n;
    }
    // A removal request is NOT a receipt. Only the native final removal hook
    // may confirm the exact tag and full GUID; no absent-object heuristic.
    bool nativeRemoved(std::uint32_t map,std::uint32_t instance,std::uint64_t id,std::uint64_t attempt,std::uint64_t epoch,RuntimeGuid guid,bool wasAlive) {
        std::lock_guard<std::mutex> g(lock_);
        auto it=inflight_.find(id);
        if(it==inflight_.end())return false;
        const auto& c=it->second;
        if(c.op==MapNpcOp::Spawn||c.npc.map!=map||c.npc.instance!=instance||c.npc.attempt!=attempt||c.npc.epoch!=epoch||!(c.guid==guid))return false;
        if(c.op==MapNpcOp::Drain&&!wasAlive){
            auto death=deaths_.find(id);
            if(death==deaths_.end()||!(death->second==NpcDeathNotice{map,instance,id,attempt,epoch,guid}))return false;
        }
        receipts_.push_back({c.npc,guid,c.op,true,true});
        inflight_.erase(it);return true;
    }
    std::optional<MapNpcReceipt> receipt() {
        std::lock_guard<std::mutex> g(lock_);
        if(receipts_.empty())return {};
        auto r=receipts_.front();receipts_.pop_front();return r;
    }
    void beginDrain() {
        std::lock_guard<std::mutex> g(lock_);draining_=true;
        for(auto it=pending_.begin();it!=pending_.end();) {
            if(it->op==MapNpcOp::Spawn){receipts_.push_back({it->npc,it->guid,it->op,false,false});it=pending_.erase(it);}
            else ++it;
        }
    }
    // A clean database release additionally requires every durable attempt
    // removed and every receipt persisted; this condition alone is insufficient.
    bool idle() {
        std::lock_guard<std::mutex> g(lock_);
        return draining_&&!stopped_&&pending_.empty()&&inflight_.empty()&&receipts_.empty()&&pendingDeaths_.empty();
    }
    bool stopped(){std::lock_guard<std::mutex> g(lock_);return stopped_;}
    void stop(){std::lock_guard<std::mutex> g(lock_);stopped_=true;}
private:
    using Clock=std::chrono::steady_clock;
    std::uint64_t epoch_;
    std::mutex lock_;
    bool draining_=false,stopped_=false;
    std::deque<MapNpcCommand> pending_;
    std::map<std::uint64_t,MapNpcCommand> inflight_;
    std::deque<MapNpcReceipt> receipts_;
    std::set<std::pair<std::uint64_t,MapNpcOp>> seen_;
    std::map<std::uint64_t,NpcDeathNotice> deaths_;
    std::deque<NpcDeathNotice> pendingDeaths_;
    std::optional<MapNpcCommand> probe_;
    std::optional<bool> probeResult_;
    bool probeTaken_=false;
};
}
