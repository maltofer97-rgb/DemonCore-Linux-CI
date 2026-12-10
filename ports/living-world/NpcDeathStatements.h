#pragma once
#include "MapNpcCoordinator.h"
#include "NpcOwnerStatements.h"
namespace demoncore::living {
inline std::string deathIdentity(const NpcDeathNotice& n) {
    return "npc_id="+num(n.id)+" AND epoch="+num(n.epoch)+" AND attempt_id="+num(n.attempt)+
        " AND guid_hi="+num(n.guid.high)+" AND guid_lo="+num(n.guid.low)+" AND map_id="+num(n.map)+" AND zone_id="+num(n.instance);
}
inline Statements recordNpcDeath(const NpcDeathNotice& n,std::uint64_t token) {
    if(!n.valid()||!token)return {};
    const auto guard="("+ownerMatch(n.epoch,token,"active")+" OR "+ownerMatch(n.epoch,token,"draining")+")";
    return {OwnerLock,
        "INSERT INTO lw_npc_death(npc_id,epoch,attempt_id,guid_hi,guid_lo,map_id,zone_id) "
        "SELECT a.npc_id,a.epoch,a.attempt_id,a.guid_hi,a.guid_lo,n.map_id,a.zone_id FROM lw_npc_world_attempt a "
        "JOIN lw_invasion_npc n ON n.npc_id=a.npc_id AND n.attempt_id=a.attempt_id "
        "WHERE a.npc_id="+num(n.id)+" AND a.epoch="+num(n.epoch)+" AND a.attempt_id="+num(n.attempt)+
        " AND a.guid_hi="+num(n.guid.high)+" AND a.guid_lo="+num(n.guid.low)+" AND n.map_id="+num(n.map)+
        " AND a.zone_id="+num(n.instance)+" AND a.state IN ('live','removing') AND "+guard+
        " AND NOT EXISTS(SELECT 1 FROM lw_npc_death WHERE npc_id="+num(n.id)+")",
        "UPDATE lw_invasion_npc SET desired='retired' WHERE npc_id="+num(n.id)+" AND attempt_id="+num(n.attempt)+
        " AND "+guard+" AND EXISTS(SELECT 1 FROM lw_npc_death WHERE "+deathIdentity(n)+")"};
}
inline std::string readNpcDeath(const NpcDeathNotice& n,std::uint64_t token){
    if(!n.valid()||!token)return {};
    return "SELECT d.npc_id FROM lw_npc_death d WHERE "+deathIdentity(n)+
        " AND EXISTS(SELECT 1 FROM lw_invasion_npc n WHERE n.npc_id=d.npc_id AND n.attempt_id=d.attempt_id AND n.desired='retired')"
        " AND ("+ownerMatch(n.epoch,token,"active")+" OR "+ownerMatch(n.epoch,token,"draining")+")";
}
}
