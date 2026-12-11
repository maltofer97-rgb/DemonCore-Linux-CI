#pragma once
#include "DatabaseEnv.h"
#include "QueryCallback.h"
#include "RecoveryStatements.h"
#include "InvasionRecovery.h"
#include <optional>
#include <string>
namespace demoncore::living {
// Owned and polled only by WorldScript. No blocking DB work in OnUpdate.
// Read-only bounded snapshot; no schedule mutation or external game actions.
class AsyncEventStore {
public:
    void start(bool enabled,bool recover=false) { stop(); enabled_=enabled; recoveryPending_=enabled&&recover; }
    void stop() { enabled_=false; query_.reset(); elapsed_=0; recoveryPending_=false; readBudget_.reset(); snapshot_.clear(); }
    void update(std::uint32_t diff,std::uint64_t /*now*/) {
        if (!enabled_) return;
        if (query_) {
            // A stuck recovery read must not leave the owner waiting forever.
            // Do not invoke a late callback or retry after uncertainty.
            if (readBudget_.expired(diff)) { fail(); return; }
            if (query_->InvokeIfReady()) query_.reset();
            return;
        }
        elapsed_+=diff;
        if (elapsed_<1000) return;
        elapsed_=0;
        if (recoveryPending_) {
            recoveryPending_=false;
            readBudget_.reset();
            query_.emplace(CharacterDatabase.AsyncQuery(RecoverySelect).WithCallback([this](QueryResult result) {
                std::vector<RecoveryRow> rows;
                if (!result || !result->GetRowCount() || result->GetRowCount()>RecoveryLimit || result->GetFieldCount()!=13) { fail();return; }
                const auto expected=result->GetRowCount();
                do {
                    // Enforce the advertised limit while traversing, even if
                    // a malformed result exposes more rows than its metadata.
                    if (rows.size()>=expected) { fail();return; }
                    RecoveryRow r{};
                    if (!decodeRecoveryRow(result->Fetch(),r)) { fail();return; }
                    rows.push_back(r);
                } while(result->NextRow());
                if (rows.size()!=expected || !snapshot_.load(rows)) fail();
            }));
        } else {
            return; // native content remains authoritative; fixture state is preseeded
        }
    }
    bool healthy() const { return enabled_; }
    const RecoverySnapshot& recovery() const { return snapshot_; }
private:
    void fail(){enabled_=false;recoveryPending_=false;snapshot_.clear();}
    RecoveryReadBudget readBudget_;
    bool enabled_=false,recoveryPending_=false;
    RecoverySnapshot snapshot_;
    std::uint64_t elapsed_=0;
    std::optional<QueryCallback> query_;
};
}
