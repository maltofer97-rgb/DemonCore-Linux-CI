#pragma once
#include <cstdint>
#include <string>
#include <vector>
namespace demoncore::living {
using Statements=std::vector<std::string>;
inline std::string identity(std::uint32_t id, std::uint64_t due) {
    return "event_id="+std::to_string(id)+" AND due_at="+std::to_string(due);
}
// Ordinary SQL statements executed together by native async transaction API.
// Lock via no-op UPDATE; no result sets or stored procedure CALL on pooled connection.
inline Statements admit(std::uint32_t id,std::uint64_t now) {
    const auto i=std::to_string(id), n=std::to_string(now);
    const auto due="("+n+"-MOD(GREATEST("+n+",first_at)-first_at,interval_sec))";
    const auto eligible="event_id="+i+" AND enabled=1 AND interval_sec>0 AND first_at<="+n+
        " AND (last_consumed IS NULL OR last_consumed<"+due+")";
    return {
        "UPDATE lw_event_schedule SET enabled=enabled WHERE event_id="+i,
        "INSERT INTO lw_event_outbox(event_id,due_at,admitted_at,stage_count) SELECT event_id,"+due+","+n+",stage_count FROM lw_event_schedule WHERE "+eligible+" AND "+n+"-"+due+"<=catchup_sec",
        "UPDATE lw_event_schedule SET last_consumed="+due+" WHERE "+eligible
    };
}
inline Statements materialize(std::uint32_t id,std::uint64_t due) {
    const auto where=identity(id,due);
    return {
        "UPDATE lw_event_outbox SET status=status WHERE "+where,
        "INSERT INTO lw_event_instance(event_id,due_at,stage_count) SELECT event_id,due_at,stage_count FROM lw_event_outbox WHERE "+where+" AND status='pending'",
        "UPDATE lw_event_outbox SET status='materialized' WHERE "+where+" AND status='pending'"
    };
}
enum class Transition { Start, Advance, Fail };
inline Statements transition(std::uint32_t id,std::uint64_t due,std::uint64_t revision,
                             std::uint32_t expectedStage,Transition action) {
    const auto where=identity(id,due)+" AND revision="+std::to_string(revision)+" AND stage="+std::to_string(expectedStage);
    const std::string update="UPDATE lw_event_instance SET ";
    const std::string guard=" WHERE "+where+" AND revision<18446744073709551615";
    switch(action) {
    case Transition::Start:
        return {update+"phase='running',stage=1,revision=revision+1"+guard+" AND phase='pending' AND stage=0"};
    case Transition::Advance:
        // phase assigned before stage; MySQL single-table assignments evaluate left to right.
        return {update+"phase=IF(stage=stage_count,'completed','running'),stage=LEAST(stage+1,stage_count),revision=revision+1"+guard+" AND phase='running' AND stage BETWEEN 1 AND stage_count"};
    case Transition::Fail:
        return {update+"phase='failed',revision=revision+1"+guard+" AND phase='running'"};
    }
    return {};
}
}
