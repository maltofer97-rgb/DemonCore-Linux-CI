#pragma once
#include <algorithm>
#include <cstdint>
#include <map>
#include <set>
#include <tuple>
#include <vector>
#include <utility>
#include <cstddef>
#include <string>
namespace demoncore::living {
constexpr std::size_t RecoveryLimit=1024;
struct InvasionKey {
    std::uint32_t event=0;
    std::uint64_t due=0;
    std::uint32_t stage=0;
    std::uint64_t revision=0;
    auto key() const { return std::tie(event,due,stage,revision); }
};
struct RecoveryRow {
    InvasionKey invasion;
    std::uint32_t stageCount=0;
    std::uint64_t markerRevision=0,npcId=0,npcRevision=0,attemptId=0;
    std::uint32_t slot=0,entry=0,map=0;
    bool retired=false;
};
// Decode the exact LEFT JOIN shape; a partially populated NULL sentinel
// must never authorize recovery. Use the native Field API (portable fake in tests).
template<class Field>
bool decodeRecoveryRow(Field* f, RecoveryRow& out) {
    RecoveryRow r{};
    if (f[0].IsNull()) {
        for (unsigned i=1;i<13;++i) if (!f[i].IsNull()) return false;
        out=r; return true;
    }
    for (unsigned i=1;i<6;++i) if (f[i].IsNull()) return false;
    r.invasion={f[0].GetUInt32(),f[1].GetUInt64(),f[2].GetUInt32(),f[3].GetUInt64()};
    if (!r.invasion.event) return false;
    r.stageCount=f[4].GetUInt32(); r.markerRevision=f[5].GetUInt64();
    if (f[6].IsNull()) {
        for (unsigned i=7;i<13;++i) if (!f[i].IsNull()) return false;
    } else {
        for (unsigned i=7;i<12;++i) if (f[i].IsNull()) return false;
        r.npcId=f[6].GetUInt64(); r.slot=f[7].GetUInt32();
        r.entry=f[8].GetUInt32(); r.map=f[9].GetUInt32();
        if (!r.npcId) return false;
        const auto desired=f[10].GetString();
        if (desired!="present" && desired!="retired") return false;
        r.retired=desired=="retired"; r.npcRevision=f[11].GetUInt64();
        if (!f[12].IsNull()) {
            r.attemptId=f[12].GetUInt64();
            if (!r.attemptId) return false;
        }
    }
    out=r; return true;
}
// World-update elapsed time only; saturating arithmetic and no retry.
class RecoveryReadBudget {
public:
    static constexpr std::uint32_t LimitMs=30000;
    void reset(){elapsed_=0;}
    bool expired(std::uint32_t diff){
        if(diff>=LimitMs-elapsed_) elapsed_=LimitMs;
        else elapsed_+=diff;
        return elapsed_==LimitMs;
    }
private:
    std::uint32_t elapsed_=0;
};
class RecoverySnapshot {
public:
    // A complete single-query snapshot only; a partial/error result cannot authorize work.
    bool load(const std::vector<RecoveryRow>& rows) {
        clear();
        if (rows.empty() || rows.size()>RecoveryLimit) return false;
        struct EventShape { InvasionKey key; std::uint32_t stageCount; bool hasNpc; };
        std::map<std::pair<std::uint32_t,std::uint64_t>,EventShape> events;
        std::set<std::tuple<std::uint32_t,std::uint64_t,std::uint32_t,std::uint32_t>> slots;
        std::set<std::uint64_t> ids;
        for (const auto& r:rows) {
            const auto& k=r.invasion;
            if (!k.event) {
                if (rows.size()!=1 || k.due || k.stage || k.revision || r.stageCount || r.markerRevision || r.npcId || r.npcRevision || r.attemptId || r.slot || r.entry || r.map || r.retired) return false;
                continue;
            }
            if (!k.stage || k.stage>r.stageCount || r.stageCount>64 || !k.revision || r.markerRevision!=k.revision) return false;
            const bool hasNpc=r.npcId!=0;
            auto pair=events.emplace(std::make_pair(k.event,k.due),EventShape{k,r.stageCount,hasNpc});
            if (!pair.second) {
                const auto& prior=pair.first->second;
                // The exact LEFT JOIN yields either one empty NPC row or
                // one or more distinct NPC rows, never both. Event metadata
                // is from the same parent row and must agree throughout.
                if (prior.key.key()!=k.key() || prior.stageCount!=r.stageCount ||
                    !prior.hasNpc || !hasNpc) return false;
            }
            if (!r.npcId) {
                if (r.npcRevision || r.attemptId || r.slot || r.entry || r.map || r.retired) return false;
                continue;
            }
            if (r.npcRevision!=k.revision || !r.slot || r.slot>128 || !r.entry || !ids.insert(r.npcId).second ||
                !slots.emplace(k.event,k.due,k.stage,r.slot).second) return false;
        }
        rows_=rows;ready_=true;return true;
    }
    void clear(){ready_=false;rows_.clear();}
    bool ready()const{return ready_;}
    const std::vector<RecoveryRow>& rows()const{return rows_;}
private:
    bool ready_=false;
    std::vector<RecoveryRow> rows_;
};
// Runtime tokens are opaque to this portable planner. The world adapter must bind a
// stable logical NPC identity to the actual entity, never derive it from a runtime GUID.
struct ObservedNpc { std::uint64_t npcId=0,runtimeToken=0; std::uint32_t entry=0,map=0; };
enum class RecoveryAction { Adopt, RequestSpawn, RetainRetired };
struct RecoveryWork {std::uint64_t npcId=0,runtimeToken=0;RecoveryAction action=RecoveryAction::Adopt;};
class Reconciler {
public:
    // No side effects. A missing or uncertain inventory, conflicting live entity,
    // stale snapshot or duplicate identity stops the entire batch.
    bool plan(const RecoverySnapshot& snapshot,const std::vector<ObservedNpc>& observed,bool authoritative,
              std::vector<RecoveryWork>& work) {
        work.clear(); authorized_.clear(); adopted_.clear();
        if (!snapshot.ready() || !authoritative || observed.size()>RecoveryLimit) return false;
        std::map<std::uint64_t,ObservedNpc> live;
        std::set<std::uint64_t> tokens;
        for (const auto& n:observed)
            if (!n.npcId || !n.runtimeToken || !tokens.insert(n.runtimeToken).second || !live.emplace(n.npcId,n).second) return false;
        std::vector<RecoveryWork> next;
        for (const auto& r:snapshot.rows()) {
            if (!r.npcId) continue;
            auto it=live.find(r.npcId);
            if (it!=live.end()) {
                if (r.retired || !r.attemptId || it->second.entry!=r.entry || it->second.map!=r.map) return false;
                next.push_back({r.npcId,it->second.runtimeToken,RecoveryAction::Adopt});
                live.erase(it);
            } else if (r.retired) next.push_back({r.npcId,0,RecoveryAction::RetainRetired});
            else if (!r.attemptId && !uncertain_.count(r.npcId)) next.push_back({r.npcId,0,RecoveryAction::RequestSpawn});
        }
        if (!live.empty()) return false; // orphan or stale stage; no automatic destructive cleanup
        for(const auto& item:next) {
            if(item.action==RecoveryAction::RequestSpawn) authorized_.insert(item.npcId);
            if(item.action==RecoveryAction::Adopt) adopted_.insert(item.npcId);
        }
        work=std::move(next);return true;
    }
    // Must be called before external spawn. One attempt per ID in this process;
    // a persisted attempt never authorizes a second spawn, even after restart.
    bool beginSpawn(std::uint64_t id){
        if(!id || !authorized_.erase(id) || uncertain_.size()>=RecoveryLimit) return false;
        return uncertain_.insert(id).second;
    }
    bool confirmObserved(std::uint64_t id){return adopted_.erase(id)==1 && uncertain_.count(id)==1;}
private:
    std::set<std::uint64_t> uncertain_,authorized_,adopted_;
};
}
