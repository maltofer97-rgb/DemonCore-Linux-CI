#pragma once
#include "DatabaseEnv.h"
#include "QueryCallback.h"
#include "NativeMapNpcCoordinator.h"
#include "NpcPumpQueries.h"
#include "NpcDeathStatements.h"
#include <atomic>
#include <chrono>
#include <cmath>
#include <functional>
#include <random>
#include <stdexcept>
namespace demoncore::living {
// World-thread only except atomic requestDrain and coordinator publication.
// One outstanding DB operation, at most one in-flight NPC command. No wait,
// retry, or inferred success. Losing any readback deliberately retains ownership.
class AsyncNpcOwnerPump {
public:
    using Coordinator=std::shared_ptr<NativeMapNpcCoordinator>;
    void start(bool enabled) {
        if (step_!=Step::Off || !enabled) return;
        try { token_=randomToken(); } catch (...) { fail(); return; }
        step_=Step::ReadOwner;
    }
    void requestDrain() { drainRequested_.store(true); }
    Coordinator coordinator() const { return std::atomic_load(&native_); }
    void stop() {
        if(auto c=coordinator()) c->mailbox().stop();
        std::atomic_store(&native_,Coordinator{});
        query_.reset(); tx_.reset();
        if(step_!=Step::Released) step_=Step::Failed;
    }
    bool released() const { return step_==Step::Released; }
    bool failed() const { return step_==Step::Failed; }
    void update() {
        if(step_==Step::Off||step_==Step::Failed||step_==Step::Released)return;
        if(auto c=coordinator(); c&&c->mailbox().stopped()) {fail();return;}
        if(query_||tx_) {
            if(Clock::now()>=dbDeadline_){fail();return;}
            if(query_&&query_->InvokeIfReady())query_.reset();
            else if(tx_&&tx_->InvokeIfReady())tx_.reset();
            return;
        }
        // Process death only after a spawned entity has been bound, and before
        // acknowledging removal or releasing ownership. Never replace cmd_.
        if(step_==Step::Poll||step_==Step::Ack||step_==Step::Release) {
            if(auto c=coordinator())if(auto n=c->mailbox().deathNotice()){
                death_=*n;resume_=step_;step_=Step::RecordDeath;
            }
        }
        switch(step_) {
        case Step::RecordDeath: write(recordNpcDeath(death_,token_),Step::CheckDeath);break;
        case Step::CheckDeath: read(readNpcDeath(death_,token_),[this](QueryResult r){
            if(!one(r,1)||r->Fetch()[0].IsNull()||r->Fetch()[0].GetUInt64()!=death_.id){fail();return;}
            step_=resume_;
        });break;
        case Step::ReadOwner: readOwner(false);break;
        case Step::Acquire:
            if(drainRequested_.load()){step_=Step::Off;break;}
            write(acquireOwner(epoch_-1,token_),Step::CheckAcquire);break;
        case Step::CheckAcquire: readOwner(true);break;
        case Step::Poll:
            if(drainRequested_.load()&&!draining_){step_=Step::BeginDrain;break;}
            if(Clock::now()>=pollAt_)step_=Step::SelectRemoval;
            break;
        case Step::SelectRemoval: readRemoval();break;
        case Step::SelectSpawn:
            if(drainRequested_.load()){step_=Step::BeginDrain;break;}
            readSpawn();break;
        case Step::Probe: {
            auto c=coordinator();
            if(!c){fail();break;}
            if(drainRequested_.load()){c->mailbox().cancelProbe();step_=Step::BeginDrain;break;}
            cmd_.deadline=Clock::now()+std::chrono::seconds(4);
            if(!c->mailbox().requestProbe(cmd_)){fail();break;}
            step_=Step::WaitProbe;break;
        }
        case Step::WaitProbe: {
            auto c=coordinator();
            if(!c){fail();break;}
            if(drainRequested_.load()){c->mailbox().cancelProbe();step_=Step::BeginDrain;break;}
            auto ready=c->mailbox().pollProbe(cmd_.npc);
            if(ready){if(*ready)step_=Step::Claim;else pollLater();}
            break;
        }
        case Step::Claim:
            if(drainRequested_.load()){step_=Step::BeginDrain;break;}
            write(claimOwnedNpc(cmd_.npc,token_),Step::CheckClaim);break;
        case Step::CheckClaim: checkAttempt("claimed","none",{},Step::Dispatch);break;
        case Step::RequestRemove:
            write(requestOwnedRemoval(cmd_.npc,token_,cmd_.guid,cmd_.op==MapNpcOp::Drain),Step::CheckRemove);break;
        case Step::CheckRemove: checkAttempt("removing",disposition(),cmd_.guid,Step::Dispatch);break;
        case Step::Dispatch: {
            auto c=coordinator();
            const bool spawn=cmd_.op==MapNpcOp::Spawn;
            cmd_.deadline=Clock::now()+std::chrono::seconds(spawn?4:180);
            if(!c||!c->mailbox().submit(cmd_)){fail();break;}
            effectDeadline_=Clock::now()+std::chrono::seconds(spawn?10:185);
            step_=Step::WaitReceipt;break;
        }
        case Step::WaitReceipt: receive();break;
        case Step::Bind: write(bindOwnedNpc(cmd_.npc,token_,cmd_.guid),Step::CheckBind);break;
        case Step::CheckBind: checkAttempt("live","none",cmd_.guid,Step::Poll);break;
        case Step::Ack: write(acknowledgeOwnedRemoval(cmd_.npc,token_,cmd_.guid),Step::CheckAck);break;
        case Step::CheckAck: checkAttempt("removed",disposition(),cmd_.guid,Step::Poll);break;
        case Step::BeginDrain:
            // No outstanding claim or receipt here. Finish each dispatched effect before drain.
            if(auto c=coordinator())c->mailbox().beginDrain();
            else {fail();break;}
            write(beginDrain(epoch_,token_),Step::CheckDrain);break;
        case Step::CheckDrain: readOwner(true);break;
        case Step::Release:
            if(auto c=coordinator(); !c||!c->mailbox().idle()){fail();break;}
            write(releaseOwner(epoch_,token_),Step::CheckRelease);break;
        case Step::CheckRelease: readOwner(true);break;
        default: fail();break;
        }
    }
private:
    using Clock=std::chrono::steady_clock;
    enum class Step {Off,ReadOwner,Acquire,CheckAcquire,Poll,SelectRemoval,SelectSpawn,
        Probe,WaitProbe,Claim,CheckClaim,RequestRemove,CheckRemove,Dispatch,WaitReceipt,Bind,CheckBind,
        Ack,CheckAck,BeginDrain,CheckDrain,Release,CheckRelease,RecordDeath,CheckDeath,Released,Failed};
    static std::uint64_t randomToken(){
        std::random_device rd;
        const auto n=(std::uint64_t(rd())<<32)|std::uint64_t(rd());
        if(!n)throw std::runtime_error("zero owner token");
        return n;
    }
    // Callback sets state only. Never replace an outstanding callback from within itself.
    void fail(){
        step_=Step::Failed;
        if(auto c=coordinator())c->mailbox().stop();
        std::atomic_store(&native_,Coordinator{});
        // Leave callbacks allocated until polling returns or stop() is invoked.
    }
    void pollLater(){pollAt_=Clock::now()+std::chrono::milliseconds(250);step_=Step::Poll;}
    void read(std::string sql,std::function<void(QueryResult)> cb){
        if(query_||tx_||sql.empty()){fail();return;}
        dbDeadline_=Clock::now()+std::chrono::seconds(30);
        query_.emplace(CharacterDatabase.AsyncQuery(sql.c_str()).WithCallback(
            [this,cb=std::move(cb)](QueryResult r){if(step_!=Step::Failed)cb(std::move(r));}));
    }
    void write(const Statements& statements,Step next){
        if(query_||tx_||statements.empty()){fail();return;}
        auto tx=CharacterDatabase.BeginTransaction();
        for(auto const& s:statements)tx->Append(s.c_str());
        dbDeadline_=Clock::now()+std::chrono::seconds(30);
        tx_.emplace(CharacterDatabase.AsyncCommitTransaction(tx));
        tx_->AfterComplete([this,next](bool ok){if(step_!=Step::Failed){if(ok)step_=next;else fail();}});
    }
    static bool one(const QueryResult& r,unsigned fields){
        return r&&r->GetRowCount()==1&&r->GetFieldCount()==fields;
    }
    static bool nonNull(Field* f,unsigned n){
        for(unsigned i=0;i<n;++i)if(f[i].IsNull())return false;
        return true;
    }
    void readOwner(bool verify){
        read(ReadNpcOwner,[this,verify](QueryResult r){
            if(!one(r,4)||!nonNull(r->Fetch(),4)){fail();return;}
            auto f=r->Fetch();
            auto epoch=f[0].GetUInt64(),token=f[2].GetUInt64();
            const auto state=f[1].GetString(),history=f[3].GetString();
            if(state!=history){fail();return;}
            if(!verify){
                if(state!="released"||(epoch==0)!=(token==0)||epoch==std::numeric_limits<std::uint64_t>::max()){fail();return;}
                epoch_=epoch+1;step_=Step::Acquire;return;
            }
            if(epoch!=epoch_||token!=token_){fail();return;}
            if(step_==Step::CheckAcquire&&state=="active"){
                std::atomic_store(&native_,std::make_shared<NativeMapNpcCoordinator>(epoch_));pollLater();
            } else if(step_==Step::CheckDrain&&state=="draining"){
                draining_=true;step_=Step::SelectRemoval;
            } else if(step_==Step::CheckRelease&&state=="released"){
                if(auto c=coordinator())c->mailbox().stop();
                std::atomic_store(&native_,Coordinator{});step_=Step::Released;
            } else fail();
        });
    }
    NpcIdentity identityFrom(Field* f,std::uint64_t attempt)const{
        return {f[0].GetUInt64(),attempt,epoch_,{f[1].GetUInt32(),f[2].GetUInt64(),f[3].GetUInt32(),f[4].GetUInt64()},
            f[5].GetUInt32(),f[6].GetUInt32(),f[11].GetUInt32()};
    }
    void readRemoval(){
        read(selectRemoval(epoch_,token_,draining_),[this](QueryResult r){
            if(!one(r,12)){fail();return;}
            auto f=r->Fetch();
            if(f[0].IsNull()){
                for(unsigned i=1;i<12;++i)if(!f[i].IsNull()){fail();return;}
                step_=draining_?Step::Release:Step::SelectSpawn;return;
            }
            if(!nonNull(f,12)){fail();return;}
            auto n=identityFrom(f,f[7].GetUInt64());
            RuntimeGuid g{f[8].GetUInt64(),f[9].GetUInt64()};
            const auto desired=f[10].GetString();
            if(!n.valid()||!g.valid()||(desired!="retired"&&(!draining_||desired!="present"))){fail();return;}
            cmd_={n,g,desired=="retired"?MapNpcOp::Retire:MapNpcOp::Drain,0,0,0,0,{}};
            step_=Step::RequestRemove;
        });
    }
    void readSpawn(){
        read(selectSpawn(epoch_,token_,spawnCursor_),[this](QueryResult r){
            if(!one(r,12)){fail();return;}
            auto f=r->Fetch();
            if(f[0].IsNull()){
                for(unsigned i=1;i<12;++i)if(!f[i].IsNull()){fail();return;}
                spawnCursor_=0;pollLater();return;
            }
            if(!nonNull(f,12)){fail();return;}
            std::uint64_t attempt=0;
            try {attempt=randomToken();}catch(...){fail();return;}
            auto n=identityFrom(f,attempt);
            double x=f[7].GetDouble(),y=f[8].GetDouble(),z=f[9].GetDouble(),o=f[10].GetDouble();
            if(!n.valid()||!std::isfinite(x)||!std::isfinite(y)||!std::isfinite(z)||!std::isfinite(o)||
                std::abs(x)>17000||std::abs(y)>17000||z< -2000||z>10000||o<0||o>=6.283186){fail();return;}
            cmd_={n,{},MapNpcOp::Spawn,float(x),float(y),float(z),float(o),{}};
            spawnCursor_=n.id;step_=Step::Probe;
        });
    }
    const char* disposition()const{return cmd_.op==MapNpcOp::Drain?"drain":"retire";}
    void checkAttempt(std::string state,std::string disp,RuntimeGuid guid,Step next){
        read(readAttempt(cmd_.npc,token_),[this,state=std::move(state),disp=std::move(disp),guid,next](QueryResult r){
            if(!one(r,4)){fail();return;}
            auto f=r->Fetch();
            if(f[0].IsNull()||f[1].IsNull()||f[0].GetString()!=state||f[1].GetString()!=disp){fail();return;}
            if(guid.valid()){
                if(f[2].IsNull()||f[3].IsNull()||!(RuntimeGuid{f[2].GetUInt64(),f[3].GetUInt64()}==guid)){fail();return;}
            } else if(!f[2].IsNull()||!f[3].IsNull()){fail();return;}
            if(next==Step::Poll)pollLater();else step_=next;
        });
    }
    void receive(){
        auto c=coordinator();
        if(!c||Clock::now()>=effectDeadline_){fail();return;}
        auto result=c->mailbox().receipt();
        if(!result)return;
        if(!result->success||!(result->npc==cmd_.npc)||result->op!=cmd_.op||!result->guid.valid()){fail();return;}
        if(cmd_.op==MapNpcOp::Spawn){
            if(result->removed){fail();return;}
            cmd_.guid=result->guid;step_=Step::Bind;
        } else {
            if(!result->removed||!(result->guid==cmd_.guid)){fail();return;}
            step_=Step::Ack;
        }
    }
    std::atomic<bool> drainRequested_{false};
    Coordinator native_;
    Step step_=Step::Off;
    bool draining_=false;
    std::uint64_t epoch_=0,token_=0,spawnCursor_=0;
    MapNpcCommand cmd_{};
    NpcDeathNotice death_{};
    Step resume_=Step::Poll;
    Clock::time_point pollAt_{},dbDeadline_{},effectDeadline_{};
    std::optional<QueryCallback> query_;
    std::optional<TransactionCallback> tx_;
};
}
