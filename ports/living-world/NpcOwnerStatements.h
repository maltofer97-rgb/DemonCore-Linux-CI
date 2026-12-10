#pragma once
#include "NpcWorldFence.h"
#include "RecoveryStatements.h"
#include <limits>
namespace demoncore::living {
inline std::string num(std::uint64_t n){return std::to_string(n);}
inline constexpr char OwnerLock[]="UPDATE lw_npc_owner SET epoch=epoch WHERE singleton=1";
inline std::string ownerMatch(std::uint64_t epoch,std::uint64_t token,const char* state) {
    return "EXISTS(SELECT 1 FROM lw_npc_owner o JOIN lw_npc_owner_epoch e ON e.epoch=o.epoch WHERE o.singleton=1 AND o.epoch="+num(epoch)+" AND e.owner_token="+num(token)+" AND o.state='"+state+"' AND e.state=o.state)";
}
inline Statements acquireOwner(std::uint64_t previous,std::uint64_t token) {
    if(!token||previous==std::numeric_limits<std::uint64_t>::max())return {};
    auto next=num(previous+1),old=num(previous),t=num(token);
    return {OwnerLock,
        "INSERT INTO lw_npc_owner_epoch(epoch,owner_token,state) SELECT "+next+","+t+",'active' FROM lw_npc_owner WHERE singleton=1 AND epoch="+old+" AND state='released'",
        "UPDATE lw_npc_owner SET epoch="+next+",state='active' WHERE singleton=1 AND epoch="+old+" AND state='released' AND EXISTS(SELECT 1 FROM lw_npc_owner_epoch WHERE epoch="+next+" AND owner_token="+t+" AND state='active')"};
}
inline Statements beginDrain(std::uint64_t epoch,std::uint64_t token) {
    if(!epoch||!token)return {};
    auto k="epoch="+num(epoch);
    return {OwnerLock,"UPDATE lw_npc_owner o JOIN lw_npc_owner_epoch e ON e.epoch=o.epoch SET o.state='draining',e.state='draining' WHERE o.singleton=1 AND o."+k+" AND e.owner_token="+num(token)+" AND o.state='active' AND e.state='active'"};
}
inline Statements releaseOwner(std::uint64_t epoch,std::uint64_t token) {
    if(!epoch||!token)return {};
    return {OwnerLock,"UPDATE lw_npc_owner o JOIN lw_npc_owner_epoch e ON e.epoch=o.epoch SET o.state='released',e.state='released' WHERE o.singleton=1 AND o.epoch="+num(epoch)+" AND e.owner_token="+num(token)+" AND o.state='draining' AND e.state='draining' AND NOT EXISTS(SELECT 1 FROM lw_npc_world_attempt a WHERE a.epoch=o.epoch AND a.state<>'removed')"};
}
inline std::string attemptKey(const NpcIdentity& n) {
    return "npc_id="+num(n.id)+" AND epoch="+num(n.epoch)+" AND attempt_id="+num(n.attempt)+" AND zone_id="+num(n.instance);
}
inline Statements claimOwnedNpc(const NpcIdentity& n,std::uint64_t token) {
    if(!n.valid()||!token)return {};
    auto k=identity(n.invasion.event,n.invasion.due);
    auto stage=currentStage(n.invasion.event,n.invasion.due,n.invasion.stage,n.invasion.revision);
    auto owned=ownerMatch(n.epoch,token,"active");
    auto npc="npc_id="+num(n.id)+" AND "+k+" AND stage="+num(n.invasion.stage)+" AND stage_revision="+num(n.invasion.revision)+" AND creature_entry="+num(n.entry)+" AND map_id="+num(n.map)+" AND desired='present'";
    return {OwnerLock,"UPDATE lw_event_instance SET revision=revision WHERE "+k,
        "INSERT INTO lw_npc_world_attempt(npc_id,epoch,attempt_id,zone_id) SELECT n.npc_id,"+num(n.epoch)+","+num(n.attempt)+","+num(n.instance)+" FROM lw_invasion_npc n WHERE "+npc+" AND "+owned+
        " AND EXISTS(SELECT 1 FROM lw_event_instance WHERE "+stage+") AND EXISTS(SELECT 1 FROM lw_invasion_stage_start s WHERE s.event_id=n.event_id AND s.due_at=n.due_at AND s.stage=n.stage AND s.revision=n.stage_revision) AND EXISTS(SELECT 1 FROM lw_npc_placement p WHERE p.npc_id=n.npc_id AND p.zone_id="+num(n.instance)+") AND NOT EXISTS(SELECT 1 FROM lw_npc_world_attempt WHERE npc_id=n.npc_id AND epoch="+num(n.epoch)+")"
        " AND (n.attempt_id IS NULL OR EXISTS(SELECT 1 FROM lw_npc_world_attempt a JOIN lw_npc_owner_epoch e ON e.epoch=a.epoch WHERE a.npc_id=n.npc_id AND a.attempt_id=n.attempt_id AND a.epoch<"+num(n.epoch)+" AND a.zone_id="+num(n.instance)+" AND a.state='removed' AND a.disposition='drain' AND e.state='released'))",
        "UPDATE lw_invasion_npc SET attempt_id="+num(n.attempt)+" WHERE "+npc+" AND "+owned+" AND EXISTS(SELECT 1 FROM lw_npc_world_attempt WHERE "+attemptKey(n)+")"};
}
inline Statements bindOwnedNpc(const NpcIdentity& n,std::uint64_t token,RuntimeGuid g) {
    if(!n.valid()||!token||!g.valid())return {};
    return {OwnerLock,"UPDATE lw_npc_world_attempt SET state='live',guid_hi="+num(g.high)+",guid_lo="+num(g.low)+" WHERE "+attemptKey(n)+" AND state='claimed' AND "+ownerMatch(n.epoch,token,"active")};
}
inline Statements requestOwnedRemoval(const NpcIdentity& n,std::uint64_t token,RuntimeGuid g,bool drain) {
    if(!n.valid()||!token||!g.valid())return {};
    auto guard=drain?ownerMatch(n.epoch,token,"draining"):
        "("+ownerMatch(n.epoch,token,"active")+" OR "+ownerMatch(n.epoch,token,"draining")+") AND EXISTS(SELECT 1 FROM lw_invasion_npc WHERE npc_id="+num(n.id)+" AND desired='retired' AND attempt_id="+num(n.attempt)+")";
    return {OwnerLock,"UPDATE lw_npc_world_attempt SET state='removing',disposition='"+std::string(drain?"drain":"retire")+"' WHERE "+attemptKey(n)+" AND state='live' AND guid_hi="+num(g.high)+" AND guid_lo="+num(g.low)+" AND "+guard};
}
inline Statements acknowledgeOwnedRemoval(const NpcIdentity& n,std::uint64_t token,RuntimeGuid g) {
    if(!n.valid()||!token||!g.valid())return {};
    return {OwnerLock,"UPDATE lw_npc_world_attempt SET state='removed' WHERE "+attemptKey(n)+" AND state='removing' AND guid_hi="+num(g.high)+" AND guid_lo="+num(g.low)+" AND ("+ownerMatch(n.epoch,token,"active")+" OR "+ownerMatch(n.epoch,token,"draining")+")"};
}
}
