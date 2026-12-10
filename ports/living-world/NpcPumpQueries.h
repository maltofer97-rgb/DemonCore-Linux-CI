#pragma once
#include "NpcOwnerStatements.h"
namespace demoncore::living {
inline constexpr char ReadNpcOwner[] =
    "SELECT o.epoch,o.state,COALESCE(e.owner_token,0),COALESCE(e.state,'released') "
    "FROM lw_npc_owner o LEFT JOIN lw_npc_owner_epoch e ON e.epoch=o.epoch WHERE o.singleton=1";
inline std::string readAttempt(const NpcIdentity& n,std::uint64_t token) {
    // Deliberately require exact identity and current durable attempt, not a successful COMMIT alone.
    return "SELECT a.state,a.disposition,a.guid_hi,a.guid_lo FROM lw_npc_world_attempt a "
        "JOIN lw_invasion_npc n ON n.npc_id=a.npc_id AND n.attempt_id=a.attempt_id "
        "WHERE a.npc_id="+num(n.id)+" AND a.epoch="+num(n.epoch)+" AND a.attempt_id="+num(n.attempt)+
        " AND a.zone_id="+num(n.instance)+" AND n.event_id="+num(n.invasion.event)+" AND n.due_at="+num(n.invasion.due)+
        " AND n.stage="+num(n.invasion.stage)+" AND n.stage_revision="+num(n.invasion.revision)+
        " AND n.creature_entry="+num(n.entry)+" AND n.map_id="+num(n.map)+
        " AND ("+ownerMatch(n.epoch,token,"active")+" OR "+ownerMatch(n.epoch,token,"draining")+")";
}
inline std::string selectRemoval(std::uint64_t epoch,std::uint64_t token,bool draining) {
    // Explicit sentinel distinguishes no work from query error.
    auto match=ownerMatch(epoch,token,draining?"draining":"active");
    return "SELECT w.* FROM (SELECT 1) seed LEFT JOIN (SELECT n.npc_id,n.event_id,n.due_at,n.stage,n.stage_revision,n.creature_entry,n.map_id,a.attempt_id,a.guid_hi,a.guid_lo,n.desired,a.zone_id "
        "FROM lw_npc_world_attempt a JOIN lw_invasion_npc n ON n.npc_id=a.npc_id AND n.attempt_id=a.attempt_id "
        "WHERE a.epoch="+num(epoch)+" AND a.state='live' AND "+match+
        (draining?"":" AND n.desired='retired'")+
        " ORDER BY n.npc_id LIMIT 1) w ON 1=1";
}
inline std::string selectSpawn(std::uint64_t epoch,std::uint64_t token,std::uint64_t after=0) {
    return "SELECT w.* FROM (SELECT 1) seed LEFT JOIN (SELECT n.npc_id,n.event_id,n.due_at,n.stage,n.stage_revision,n.creature_entry,n.map_id,p.x,p.y,p.z,p.o,p.zone_id "
        "FROM lw_invasion_npc n JOIN lw_npc_placement p ON p.npc_id=n.npc_id "
        "JOIN lw_event_instance i ON i.event_id=n.event_id AND i.due_at=n.due_at AND i.stage=n.stage AND i.revision=n.stage_revision "
        "JOIN lw_invasion_stage_start s ON s.event_id=n.event_id AND s.due_at=n.due_at AND s.stage=n.stage AND s.revision=n.stage_revision "
        "WHERE n.npc_id>"+num(after)+" AND ((n.map_id IN (1220,1669) AND p.zone_id>0) OR (n.map_id NOT IN (1220,1669) AND p.zone_id=0)) AND n.desired='present' AND i.phase='running' AND "+ownerMatch(epoch,token,"active")+
        " AND NOT EXISTS(SELECT 1 FROM lw_npc_world_attempt a WHERE a.npc_id=n.npc_id AND a.epoch="+num(epoch)+")"
        " AND (n.attempt_id IS NULL OR EXISTS(SELECT 1 FROM lw_npc_world_attempt a JOIN lw_npc_owner_epoch e ON e.epoch=a.epoch "
        "WHERE a.npc_id=n.npc_id AND a.attempt_id=n.attempt_id AND a.epoch<"+num(epoch)+" AND a.zone_id=p.zone_id AND a.state='removed' AND a.disposition='drain' AND e.state='released'))"
        " ORDER BY n.npc_id LIMIT 1) w ON 1=1";
}
}
