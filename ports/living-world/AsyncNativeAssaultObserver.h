#pragma once
#include "DatabaseEnv.h"
#include "QueryCallback.h"
#include "Log.h"
#include "NativeAssaultObservation.h"
#include <chrono>
#include <algorithm>
#include <optional>
namespace demoncore::living {
// World-thread only. Polling telemetry is not a schedule. No write API,
// no native quest-manager pointers and no gameplay side effects.
class AsyncNativeAssaultObserver {
public:
    void start(bool enabled){stop();enabled_=enabled;}
    void stop(){enabled_=false;query_.reset();state_.reset();next_={};lastStart_={};nextHintLog_={};questHints_=0;eventHints_=0;readFence_.reset();}
    void hint(std::uint32_t quests,std::uint64_t events){
        if(!enabled_)return;
        questHints_|=quests;eventHints_|=events;
        if(!quests)return;
        readFence_.invalidate();
        publish({}); // old persisted telemetry is no longer current, not a completion signal
        const auto earliest=std::max(Clock::now()+std::chrono::seconds(2),lastStart_+std::chrono::seconds(5));
        if(next_>earliest)next_=earliest;
    }
    void update(std::uint64_t now){
        if(!enabled_)return;
        now_=now;
        if((questHints_||eventHints_)&&Clock::now()>=nextHintLog_){
            TC_LOG_INFO("server.worldserver","Living World native lifecycle hints: questMask=%u eventMask=%llu (not completion or commit)",questHints_,static_cast<unsigned long long>(eventHints_));
            questHints_=0;eventHints_=0;nextHintLog_=Clock::now()+std::chrono::seconds(5);
        }
        if(query_){
            if(Clock::now()>=deadline_){
                // No retry after a stuck callback; do not retain stale state.
                publish({});readFence_.reset();enabled_=false;return;
            }
            if(query_->InvokeIfReady())query_.reset();
            return;
        }
        if(Clock::now()<next_)return;
        lastStart_=Clock::now();readFence_.begin();
        next_=lastStart_+std::chrono::seconds(30);
        deadline_=Clock::now()+std::chrono::seconds(10);
        query_.emplace(CharacterDatabase.AsyncQuery(NativeAssaultSelect).WithCallback(
            [this](QueryResult result){
                if(!readFence_.finish())return; // newer native mutation arrived; never publish stale snapshot
                if(!result||result->GetFieldCount()!=7||result->GetRowCount()==0||result->GetRowCount()>4){
                    publish({});return;
                }
                std::vector<NativeAssaultRow> rows;
                bool emptySentinel=false;
                do {
                    auto f=result->Fetch();
                    if(f[0].IsNull()){
                        if(result->GetRowCount()!=1){publish({});return;}
                        for(unsigned i=1;i<7;++i)if(!f[i].IsNull()){publish({});return;}
                        emptySentinel=true;break;
                    }
                    for(unsigned i=1;i<7;++i)if(f[i].IsNull()){publish({});return;}
                    if(f[2].GetInt32()<=0||f[3].GetInt32()<=0||f[4].GetInt32()<=0||
                        f[5].GetInt32()<=0||f[6].GetInt32()!=1){publish({});return;}
                    rows.push_back({f[0].GetUInt32(),f[1].GetUInt32(),f[2].GetUInt32(),
                        f[3].GetUInt32(),f[4].GetUInt32(),f[5].GetUInt32(),f[6].GetUInt32()});
                } while(result->NextRow());
                publish(observeAssaultSnapshot(rows,result->GetRowCount(),emptySentinel,now_));
            }));
    }
private:
    using Clock=std::chrono::steady_clock;
    void publish(AssaultObservation next){
        if(!state_.accept(next))return;
        switch(next.state){
        case AssaultObservationState::Unknown:
            TC_LOG_INFO("server.worldserver","Living World native assault observation: unknown (not a gameplay decision)");break;
        case AssaultObservationState::NoCurrentPersistedWrapper:
            TC_LOG_INFO("server.worldserver","Living World native assault observation: no current persisted wrapper (not proof of completion)");break;
        case AssaultObservationState::PersistedWrapper:
            TC_LOG_INFO("server.worldserver","Living World native assault observation: quest=%u zone=%u start=%u reset=%u (persisted telemetry only)",
                next.quest,next.zone,next.start,next.reset);break;
        }
    }
    bool enabled_=false;
    std::uint64_t now_=0;
    NativeAssaultObservation state_;
    Clock::time_point next_{},deadline_{},lastStart_{},nextHintLog_{};
    std::uint32_t questHints_=0;
    std::uint64_t eventHints_=0;
    NativeAssaultReadFence readFence_;
    std::optional<QueryCallback> query_;
};
}
