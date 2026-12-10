#pragma once
#include "DatabaseEnv.h"
#include "QueryCallback.h"
#include "EventStatements.h"
#include "NativeContentPolicy.h"
#include "RecoveryStatements.h"
#include "InvasionRecovery.h"
#include <optional>
#include <string>
namespace demoncore::living {
// Owned and polled only by WorldScript. No blocking DB work in OnUpdate.
// One outstanding query or transaction, no external game actions.
class AsyncEventStore {
public:
    void start(bool enabled,bool recover=false) { stop(); enabled_=enabled; recoveryPending_=enabled&&recover; }
    void stop() { enabled_=false; query_.reset(); tx_.reset(); elapsed_=0; cursor_=0; pendingPass_=false; recoveryPending_=false; snapshot_.clear(); }
    void update(std::uint32_t diff,std::uint64_t now) {
        if (!enabled_) return;
        if (query_) {
            if (query_->InvokeIfReady()) query_.reset();
            return;
        }
        if (tx_) {
            if (tx_->InvokeIfReady()) tx_.reset();
            return;
        }
        elapsed_+=diff;
        if (elapsed_<1000) return;
        elapsed_=0;
        if (recoveryPending_) {
            recoveryPending_=false;
            query_.emplace(CharacterDatabase.AsyncQuery(RecoverySelect).WithCallback([this](QueryResult result) {
                std::vector<RecoveryRow> rows;
                if (!result || result->GetRowCount()>RecoveryLimit || result->GetFieldCount()!=13) { enabled_=false;return; }
                do {
                    auto f=result->Fetch();
                    RecoveryRow r{};
                    if (!f[0].IsNull()) {
                        if (f[1].IsNull() || f[2].IsNull() || f[3].IsNull() || f[4].IsNull() || f[5].IsNull()) { enabled_=false;return; }
                        r.invasion={f[0].GetUInt32(),f[1].GetUInt64(),f[2].GetUInt32(),f[3].GetUInt64()};
                        r.stageCount=f[4].GetUInt32();r.markerRevision=f[5].GetUInt64();
                        if (!f[6].IsNull()) {
                            for (unsigned i=7;i<12;++i) if(f[i].IsNull()){enabled_=false;return;}
                            r.npcId=f[6].GetUInt64();r.slot=f[7].GetUInt32();r.entry=f[8].GetUInt32();r.map=f[9].GetUInt32();
                            const auto desired=f[10].GetString();
                            if(desired!="present"&&desired!="retired"){enabled_=false;return;}
                            r.retired=desired=="retired";r.npcRevision=f[11].GetUInt64();
                            if(!f[12].IsNull())r.attemptId=f[12].GetUInt64();
                        }
                    }
                    rows.push_back(r);
                } while(result->NextRow());
                if (!snapshot_.load(rows)) enabled_=false;
            }));
        } else if (!fixtureEnabled()) {
            return; // native content remains authoritative; production snapshot only
        } else if (pendingPass_) {
            pendingPass_=false;
            query_.emplace(CharacterDatabase.AsyncQuery(
                "SELECT event_id,due_at FROM lw_event_outbox WHERE status='pending' AND event_id=7 AND due_at=300 ORDER BY due_at,event_id LIMIT 1"
            ).WithCallback([this](QueryResult result) {
                if (!result) return;
                auto fields=result->Fetch();
                submit(materialize(fields[0].GetUInt32(),fields[1].GetUInt64()));
            }));
        } else {
            pendingPass_=true;
            const auto sql="SELECT event_id FROM lw_event_schedule WHERE enabled=1 AND event_id=7 AND event_id>"+std::to_string(cursor_)+" ORDER BY event_id LIMIT 1";
            query_.emplace(CharacterDatabase.AsyncQuery(sql.c_str()).WithCallback([this,now](QueryResult result) {
                if (!result) { cursor_=0;return; }
                cursor_=result->Fetch()[0].GetUInt32();
                if (cursor_) submit(admit(cursor_,now));
            }));
        }
    }
    bool healthy() const { return enabled_; }
    const RecoverySnapshot& recovery() const { return snapshot_; }
private:
    void submit(const Statements& statements) {
        if (statements.empty() || tx_) { enabled_=false;return; }
        auto transaction=CharacterDatabase.BeginTransaction();
        for (const auto& sql:statements) transaction->Append(sql.c_str());
        tx_.emplace(CharacterDatabase.AsyncCommitTransaction(transaction));
        tx_->AfterComplete([this](bool ok){ if (!ok) enabled_=false; });
    }
    bool enabled_=false,pendingPass_=false,recoveryPending_=false;
    RecoverySnapshot snapshot_;
    std::uint64_t elapsed_=0;
    std::uint32_t cursor_=0;
    std::optional<QueryCallback> query_;
    std::optional<TransactionCallback> tx_;
};
}
