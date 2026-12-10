#pragma once
#include "EventStatements.h"
namespace demoncore::living {
// One SELECT (consistent statement snapshot), with an explicit empty sentinel.
// The extra row allows the consumer to fail closed on truncation.
inline constexpr char RecoverySelect[] =
    "SELECT i.event_id,i.due_at,i.stage,i.revision,i.stage_count,s.revision,"
    "n.npc_id,n.slot,n.creature_entry,n.map_id,n.desired,n.stage_revision,n.attempt_id "
    "FROM (SELECT 1 AS marker) seed "
    "LEFT JOIN lw_event_instance i ON i.phase='running' "
    "LEFT JOIN lw_invasion_stage_start s ON s.event_id=i.event_id AND s.due_at=i.due_at AND s.stage=i.stage "
    "LEFT JOIN lw_invasion_npc n ON n.event_id=i.event_id AND n.due_at=i.due_at AND n.stage=i.stage "
    "ORDER BY i.event_id,i.due_at,n.slot LIMIT 1025";
inline std::string currentStage(std::uint32_t id,std::uint64_t due,std::uint32_t stage,std::uint64_t revision) {
    return identity(id,due)+" AND phase='running' AND stage="+std::to_string(stage)+" AND revision="+std::to_string(revision);
}
inline Statements reserveNpc(std::uint32_t id,std::uint64_t due,std::uint32_t stage,std::uint64_t revision,
                             std::uint32_t slot,std::uint32_t entry,std::uint32_t map) {
    if (!id || !stage || stage>64 || !revision || !slot || slot>128 || !entry) return {};
    const auto k=identity(id,due), s=std::to_string(stage), rev=std::to_string(revision), sl=std::to_string(slot);
    return {
        "UPDATE lw_event_instance SET revision=revision WHERE "+k,
        "INSERT INTO lw_invasion_npc(event_id,due_at,stage,slot,stage_revision,creature_entry,map_id) "
        "SELECT event_id,due_at,stage,"+sl+",revision,"+std::to_string(entry)+","+std::to_string(map)+
        " FROM lw_event_instance WHERE "+currentStage(id,due,stage,revision)+
        " AND EXISTS(SELECT 1 FROM lw_invasion_stage_start WHERE "+k+" AND stage="+s+" AND revision="+rev+")"+
        " AND NOT EXISTS(SELECT 1 FROM lw_invasion_npc WHERE "+k+" AND stage="+s+" AND slot="+sl+")"
    };
}
// Commit a single irreversible attempt BEFORE external world action. Never clear
// or replay an attempt after a crash. A successful transaction is not proof
// that the update affected a row; caller must reread and verify ownership.
inline Statements claimSpawn(std::uint32_t id,std::uint64_t due,std::uint32_t stage,std::uint64_t revision,std::uint64_t npc,std::uint64_t attempt) {
    if (!id || !stage || stage>64 || !revision || !npc || !attempt) return {};
    const auto k=identity(id,due);
    return {
        "UPDATE lw_event_instance SET revision=revision WHERE "+k,
        "UPDATE lw_invasion_npc SET attempt_id="+std::to_string(attempt)+" WHERE "+k+
        " AND stage="+std::to_string(stage)+" AND stage_revision="+std::to_string(revision)+
        " AND npc_id="+std::to_string(npc)+" AND desired='present' AND attempt_id IS NULL"+
        " AND EXISTS(SELECT 1 FROM lw_event_instance WHERE "+currentStage(id,due,stage,revision)+")"
    };
}
// Read explicit retirement for an exact owned NPC. No row / error never authorizes removal.
inline std::string cleanupRead(std::uint64_t npc) {
    if (!npc) return {};
    return "SELECT npc_id,event_id,due_at,stage,stage_revision,attempt_id,creature_entry,map_id FROM lw_invasion_npc WHERE desired='retired' AND npc_id="+std::to_string(npc);
}
inline Statements retireNpc(std::uint32_t id,std::uint64_t due,std::uint32_t stage,std::uint64_t revision,std::uint64_t npc) {
    if (!id || !stage || stage>64 || !revision || !npc) return {};
    const auto k=identity(id,due);
    return {
        "UPDATE lw_event_instance SET revision=revision WHERE "+k,
        "UPDATE lw_invasion_npc SET desired='retired' WHERE "+k+" AND stage="+std::to_string(stage)+
        " AND stage_revision="+std::to_string(revision)+" AND npc_id="+std::to_string(npc)+
        " AND EXISTS(SELECT 1 FROM lw_event_instance WHERE "+currentStage(id,due,stage,revision)+")"
    };
}
}
