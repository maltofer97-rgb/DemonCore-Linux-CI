#pragma once
#include "InvasionRecovery.h"
#include <map>
#include <set>
#include <tuple>
namespace demoncore::living {
struct RuntimeGuid {
    std::uint64_t high=0,low=0;
    bool valid()const{return high||low;}
    auto key()const{return std::tie(high,low);}
    bool operator==(const RuntimeGuid& g)const{return key()==g.key();}
    bool operator<(const RuntimeGuid& g)const{return key()<g.key();}
};
inline bool validWorldRoute(std::uint32_t map,std::uint32_t zone){return (map==1220||map==1669)?zone!=0:zone==0;}
struct NpcIdentity {
    std::uint64_t id=0,attempt=0,epoch=0;
    InvasionKey invasion;
    std::uint32_t entry=0,map=0,instance=0;
    bool valid()const{return id&&attempt&&epoch&&invasion.event&&invasion.stage&&invasion.stage<=64&&invasion.revision&&entry&&validWorldRoute(map,instance);}
    auto key()const{return std::make_tuple(id,attempt,epoch,invasion.event,invasion.due,invasion.stage,invasion.revision,entry,map,instance);}
    bool operator==(const NpcIdentity& n)const{return key()==n.key();}
};
struct OwnedNpc {NpcIdentity identity;RuntimeGuid guid;};
enum class CleanupResult { NotAuthorized, Deferred, RemovalRequested, Uncertain };
// Map-thread-owned ledger. Never treats absence from a snapshot as retirement.
// A failed or uncertain spawn consumes the attempt for the whole process.
class NpcWorldFence {
public:
    explicit NpcWorldFence(std::uint64_t epoch):epoch_(epoch){}
    bool begin(const NpcIdentity& n,bool freshClaim,bool exclusiveOwner,bool onMapThread) {
        if(!n.valid()||n.epoch!=epoch_||!freshClaim||!exclusiveOwner||!onMapThread||attempted_.size()>=RecoveryLimit)return false;
        return attempted_.emplace(n.id,n).second;
    }
    bool bind(const NpcIdentity& n,RuntimeGuid guid) {
        auto it=attempted_.find(n.id);
        if(it==attempted_.end()||!(it->second==n)||!guid.valid()||owned_.count(n.id)||guids_.count(guid))return false;
        owned_.emplace(n.id,OwnedNpc{n,guid});guids_.insert(guid);return true;
    }
    // Adopt only a verified native tag in this process; never authorize new spawn.
    bool adopt(const NpcIdentity& n,RuntimeGuid guid,bool freshRead,bool exclusiveOwner,bool onMapThread) {
        if(!n.valid()||n.epoch!=epoch_||!freshRead||!exclusiveOwner||!onMapThread||!guid.valid()||attempted_.size()>=RecoveryLimit)return false;
        if(attempted_.count(n.id)||owned_.count(n.id)||guids_.count(guid))return false;
        attempted_.emplace(n.id,n);
        return bind(n,guid);
    }
    const OwnedNpc* owned(std::uint64_t id)const {
        auto it=owned_.find(id);return it==owned_.end()?nullptr:&it->second;
    }
    bool authorizesCleanup(const NpcIdentity& durable,RuntimeGuid actual,bool retired,bool onMapThread,bool freshRead)const {
        auto item=owned(durable.id);
        return retired&&onMapThread&&freshRead&&item&&durable.epoch==epoch_&&item->identity==durable&&item->guid==actual&&actual.valid();
    }
    // Retain the consumed ID and GUID, even after removal was requested.
    bool markCleanup(std::uint64_t id){return owned_.count(id)&&cleanup_.insert(id).second;}
private:
    std::uint64_t epoch_;
    std::map<std::uint64_t,NpcIdentity> attempted_;
    std::map<std::uint64_t,OwnedNpc> owned_;
    std::set<RuntimeGuid> guids_;
    std::set<std::uint64_t> cleanup_;
};
}
