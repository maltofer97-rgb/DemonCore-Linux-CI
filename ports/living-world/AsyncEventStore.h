#pragma once
#include "DatabaseEnv.h"
#include "QueryCallback.h"
#include "EventStatements.h"
#include <optional>
#include <string>
namespace demoncore::living {
// Owned and polled only by WorldScript. No blocking DB work in OnUpdate.
// One outstanding query or transaction, no external game actions.
class AsyncEventStore {
public:
    void start(bool enabled) { stop(); enabled_=enabled; }
    void stop() { enabled_=false; query_.reset(); tx_.reset(); elapsed_=0; cursor_=0; pendingPass_=false; }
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
        if (pendingPass_) {
            pendingPass_=false;
            query_.emplace(CharacterDatabase.AsyncQuery(
                "SELECT event_id,due_at FROM lw_event_outbox WHERE status='pending' ORDER BY due_at,event_id LIMIT 1"
            ).WithCallback([this](QueryResult result) {
                if (!result) return;
                auto fields=result->Fetch();
                submit(materialize(fields[0].Get<uint32>(),fields[1].Get<uint64>()));
            }));
        } else {
            pendingPass_=true;
            const auto sql="SELECT event_id FROM lw_event_schedule WHERE enabled=1 AND event_id>"+std::to_string(cursor_)+" ORDER BY event_id LIMIT 1";
            query_.emplace(CharacterDatabase.AsyncQuery(sql.c_str()).WithCallback([this,now](QueryResult result) {
                if (!result) { cursor_=0;return; }
                cursor_=result->Fetch()[0].Get<uint32>();
                if (cursor_) submit(admit(cursor_,now));
            }));
        }
    }
    bool healthy() const { return enabled_; }
private:
    void submit(const Statements& statements) {
        if (statements.empty() || tx_) { enabled_=false;return; }
        auto transaction=CharacterDatabase.BeginTransaction();
        for (const auto& sql:statements) transaction->Append(sql.c_str());
        tx_.emplace(CharacterDatabase.AsyncCommitTransaction(transaction));
        tx_->AfterComplete([this](bool ok){ if (!ok) enabled_=false; });
    }
    bool enabled_=false,pendingPass_=false;
    std::uint64_t elapsed_=0;
    std::uint32_t cursor_=0;
    std::optional<QueryCallback> query_;
    std::optional<TransactionCallback> tx_;
};
}
