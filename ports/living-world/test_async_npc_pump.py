"""Compile the unchanged production pump against test-only async DB/map seams."""
import pathlib
import shutil
import subprocess
import tempfile

src=pathlib.Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    p=pathlib.Path(tmp)
    shutil.copyfile(src/"AsyncNpcOwnerPump.h",p/"AsyncNpcOwnerPump.h")
    (p/"NativeMapNpcCoordinator.h").write_text(r'''#pragma once
#include "MapNpcCoordinator.h"
#include <memory>
namespace demoncore::living {
class NativeMapNpcCoordinator {
public:
    explicit NativeMapNpcCoordinator(std::uint64_t epoch):queue_(epoch){}
    MapNpcCoordinator& mailbox(){return queue_;}
private: MapNpcCoordinator queue_;
};
}
''')
    (p/"DatabaseEnv.h").write_text(r'''#pragma once
#include <cassert>
#include <cstdint>
#include <deque>
#include <functional>
#include <memory>
#include <optional>
#include <string>
#include <vector>
struct Field {
    std::optional<std::string> value;
    bool IsNull()const{return !value;}
    std::uint64_t GetUInt64()const{return std::stoull(*value);}
    std::uint32_t GetUInt32()const{return static_cast<std::uint32_t>(GetUInt64());}
    double GetDouble()const{return std::stod(*value);}
    std::string GetString()const{return *value;}
};
struct Result {
    std::vector<Field> fields;
    unsigned GetRowCount()const{return 1;}
    unsigned GetFieldCount()const{return fields.size();}
    Field* Fetch(){return fields.data();}
};
using QueryResult=std::shared_ptr<Result>;
inline QueryResult row(std::initializer_list<std::optional<std::string>> values){
    auto r=std::make_shared<Result>();
    for(auto const& v:values)r->fields.push_back({v});
    return r;
}
struct QueryCallback {
    QueryResult result;
    bool* busy;
    std::function<void(QueryResult)> cb;
    unsigned ticks=0;
    QueryCallback&& WithCallback(std::function<void(QueryResult)> f){cb=std::move(f);return std::move(*this);}
    bool InvokeIfReady(){if(++ticks<2)return false;*busy=false;cb(result);return true;}
};
struct Transaction {
    std::string sql;
    void Append(const char* s){sql+=s;sql+="\n";}
};
struct TransactionCallback {
    bool result;bool* busy;
    std::function<void(bool)> cb;
    unsigned ticks=0;
    void AfterComplete(std::function<void(bool)> f){cb=std::move(f);}
    bool InvokeIfReady(){if(++ticks<2)return false;*busy=false;cb(result);return true;}
};
struct FakeDb {
    struct Expected {
        bool tx;std::string needle;
        std::function<QueryResult(std::string const&)> result;
        bool ok;
    };
    std::deque<Expected> expected;
    bool busy=false;
    void q(std::string needle,std::function<QueryResult(std::string const&)> f){
        expected.push_back({false,std::move(needle),std::move(f),true});
    }
    void q(std::string needle,QueryResult r){q(std::move(needle),[r](auto const&){return r;});}
    void tx(std::string needle,std::function<void(std::string const&)> f=[](auto const&){},bool ok=true){
        expected.push_back({true,std::move(needle),[f](auto const& s){f(s);return QueryResult{};},ok});
    }
    Expected pop(bool tx,std::string const& sql){
        assert(!busy&&!expected.empty());
        auto e=std::move(expected.front());expected.pop_front();
        assert(e.tx==tx&&sql.find(e.needle)!=std::string::npos);
        busy=true;return e;
    }
    QueryCallback AsyncQuery(const char* sql){auto e=pop(false,sql);return {e.result(sql),&busy,{},0};}
    std::shared_ptr<Transaction> BeginTransaction(){return std::make_shared<Transaction>();}
    TransactionCallback AsyncCommitTransaction(std::shared_ptr<Transaction> t){
        auto e=pop(true,t->sql);e.result(t->sql);return {e.ok,&busy,{},0};
    }
};
inline FakeDb CharacterDatabase;
''')
    (p/"QueryCallback.h").write_text('#pragma once\n#include "DatabaseEnv.h"\n')
    (p/"test.cpp").write_text(r'''#include "AsyncNpcOwnerPump.h"
#include <thread>
#include <iostream>
using namespace demoncore::living;
auto& db=CharacterDatabase;
template<class F> void drive(AsyncNpcOwnerPump& pump,F done){
    for(unsigned i=0;i<2500;++i){
        if(done())return;
        pump.update();
        if(auto c=pump.coordinator())if(auto probe=c->mailbox().takeProbe(0,0,true))
            assert(c->mailbox().completeProbe(probe->npc,true));
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    assert(false && "pump stalled");
}
void settle(AsyncNpcOwnerPump& pump){drive(pump,[]{return db.expected.empty()&&!db.busy;});}
std::string tokenFrom(std::string const& sql,std::string const& prefix){
    auto pos=sql.find(prefix);assert(pos!=std::string::npos);
    return std::to_string(std::stoull(sql.substr(pos+prefix.size())));
}
void acquire(AsyncNpcOwnerPump& pump,std::string& token,std::string prev="0",std::string epoch="1"){
    db.q("FROM lw_npc_owner o",row({prev,"released",prev=="0"?"0":"777","released"}));
    db.tx("INSERT INTO lw_npc_owner_epoch",[&](auto const& s){token=tokenFrom(s,"SELECT "+epoch+",");});
    db.q("FROM lw_npc_owner o",[&](auto const&){return row({epoch,"active",token,"active"});});
    pump.start(true);drive(pump,[&]{return bool(pump.coordinator());});
    assert(db.expected.empty()&&!db.busy);
}
QueryResult emptyWork(){return row({{},{},{},{},{},{},{},{},{},{},{},{}});}
void claim(AsyncNpcOwnerPump& pump,std::string& attempt,bool good=true){
    db.q("a.state='live'",emptyWork());
    db.q("JOIN lw_npc_placement",row({"42","7","300","1","1","100","0","1","2","3","0","0"}));
    db.tx("INSERT INTO lw_npc_world_attempt",[&](auto const& s){
        auto pos=s.find("SELECT n.npc_id,");assert(pos!=std::string::npos);
        pos=s.find(',',pos+16);assert(pos!=std::string::npos);
        attempt=std::to_string(std::stoull(s.substr(pos+1)));
    });
    db.q("SELECT a.state",good?row({"claimed","none",{}, {}}):QueryResult{});
    settle(pump);
}
int main(){
    {
        AsyncNpcOwnerPump pump;std::string token,attempt;
        acquire(pump,token);
        claim(pump,attempt);
        auto c=pump.coordinator();
        assert(c&&!c->mailbox().take(0,0,true)); // readback alone is not a dispatch
        pump.update();
        auto cmd=c->mailbox().take(0,0,true);assert(cmd&&cmd->op==MapNpcOp::Spawn);
        assert(cmd->npc.id==42&&cmd->npc.attempt==std::stoull(attempt));
        RuntimeGuid guid{123,456};
        pump.requestDrain(); // must finish the current spawn before transitioning owner
        assert(c->mailbox().finishSpawn(cmd->npc,guid,true));
        db.tx("SET state='live'");
        db.q("SELECT a.state",row({"live","none","123","456"}));
        db.tx("o.state='draining'");
        db.q("FROM lw_npc_owner o",[&](auto const&){return row({"1","draining",token,"draining"});});
        db.q("a.state='live'",[&](auto const&){return row({"42","7","300","1","1","100","0",attempt,"123","456","present","0"});});
        db.tx("SET state='removing'");
        db.q("SELECT a.state",row({"removing","drain","123","456"}));
        settle(pump);pump.update();
        auto removal=c->mailbox().take(0,0,true);
        assert(removal&&removal->op==MapNpcOp::Drain&&removal->npc==cmd->npc);
        assert(!c->mailbox().nativeRemoved(0,0,42,cmd->npc.attempt,1,{124,456},true));
        assert(!c->mailbox().nativeRemoved(0,0,42,cmd->npc.attempt,1,guid,false));
        NpcDeathNotice death{0,0,42,cmd->npc.attempt,1,guid};
        assert(c->mailbox().nativeDeath(death)&&c->mailbox().nativeDeath(death));
        assert(c->mailbox().nativeRemoved(0,0,42,cmd->npc.attempt,1,guid,false));
        db.tx("INSERT INTO lw_npc_death");
        db.q("SELECT d.npc_id",row({"42"}));
        db.tx("SET state='removed'");
        db.q("SELECT a.state",row({"removed","drain","123","456"}));
        db.q("a.state='live'",emptyWork());
        db.tx("o.state='released'");
        db.q("FROM lw_npc_owner o",[&](auto const&){return row({"1","released",token,"released"});});
        drive(pump,[&]{return pump.released();});
        assert(!pump.coordinator()&&db.expected.empty()&&!db.busy);
        std::cout<<"PASS asynchronous acquire/claim/readback/spawn/bind/drain/delete/ack/release\n";
    }
    {
        AsyncNpcOwnerPump pump;std::string token,attempt;
        acquire(pump,token,"1","2");
        claim(pump,attempt,false);
        assert(pump.failed()&&!pump.coordinator()&&db.expected.empty());
        std::cout<<"PASS lost claim readback blocks dispatch and release\n";
    }
    {
        AsyncNpcOwnerPump pump;
        db.q("FROM lw_npc_owner o",row({"2","draining","777","draining"}));
        pump.start(true);drive(pump,[&]{return pump.failed();});
        assert(!pump.coordinator()&&db.expected.empty());
        std::cout<<"PASS ambiguous old owner blocks acquisition\n";
    }
}
''')
    exe=p/"test"
    subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-pthread",
                    "-fsanitize=undefined","-fno-sanitize-recover=all","-I",str(p),"-I",str(src),
                    str(p/"test.cpp"),"-o",str(exe)],check=True,timeout=60)
    subprocess.run([str(exe)],check=True,timeout=20)
