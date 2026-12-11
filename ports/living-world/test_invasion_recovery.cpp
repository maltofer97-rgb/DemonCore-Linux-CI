#include "InvasionRecovery.h"
#include <cassert>
#include <array>
#include <limits>
using namespace demoncore::living;
namespace {
struct FakeField {
    bool null=true;
    std::uint64_t number=0;
    std::string value;
    bool IsNull()const{return null;}
    std::uint32_t GetUInt32()const{return static_cast<std::uint32_t>(number);}
    std::uint64_t GetUInt64()const{return number;}
    std::string GetString()const{return value;}
};
void snapshotConsistency(){
    RecoveryRow r{{7,100,2,3},4,3,42,3,0,1,99,0,false};
    RecoveryRow other=r;other.npcId=43;other.slot=2;
    RecoveryRow empty=r;empty.npcId=0;empty.npcRevision=0;empty.slot=0;empty.entry=0;
    RecoverySnapshot s;
    Reconciler planner;
    std::vector<RecoveryWork> work;
    assert(s.load({r,other})&&s.ready());
    assert(planner.plan(s,{},true,work)&&work.size()==2);
    other.stageCount=5;
    assert(!s.load({r,other})&&!s.ready()&&s.rows().empty());
    assert(!planner.plan(s,{},true,work)&&work.empty()&&!planner.beginSpawn(42));
    other.stageCount=4;
    assert(!s.load({r,empty})&&!s.ready());
    assert(!s.load({empty,r})&&!s.ready());
    assert(!s.load({empty,empty})&&!s.ready());
    assert(s.load({empty})&&s.ready());
    assert(planner.plan(s,{},true,work)&&work.empty());
    // An empty stage for a different event/occurrence is not a conflict.
    empty.invasion.due=200;
    assert(s.load({r,other,empty})&&s.ready());
    assert(planner.plan(s,{},true,work)&&work.size()==2);
}
void readGuards(){
    std::array<FakeField,13> f{};
    RecoveryRow r{};
    RecoverySnapshot s;
    assert(decodeRecoveryRow(f.data(),r)&&s.load({r}));
    for(unsigned i=1;i<13;++i){
        f[i].null=false;
        assert(!decodeRecoveryRow(f.data(),r));
        f[i].null=true;
    }
    const std::uint64_t fields[]={7,100,2,3,4,3,42,1,99,0,0,3,1000};
    for(unsigned i=0;i<13;++i) f[i]={false,fields[i],""};
    f[10].value="present";
    assert(decodeRecoveryRow(f.data(),r)&&s.load({r})&&r.npcId==42&&r.attemptId==1000);
    for(unsigned i=1;i<12;++i){
        f[i].null=true;
        assert(!decodeRecoveryRow(f.data(),r));
        f[i].null=false;
    }
    f[12].null=true; assert(decodeRecoveryRow(f.data(),r)&&s.load({r})&&!r.attemptId);
    f[12]={false,0,""};assert(!decodeRecoveryRow(f.data(),r));
    f[12].null=true;
    f[6].number=0;assert(!decodeRecoveryRow(f.data(),r));f[6].number=42;
    f[0].number=0;assert(!decodeRecoveryRow(f.data(),r));f[0].number=7;
    f[10].value="unknown";assert(!decodeRecoveryRow(f.data(),r));f[10].value="present";
    for(unsigned i=6;i<13;++i)f[i].null=true;
    assert(decodeRecoveryRow(f.data(),r)&&s.load({r})&&!r.npcId);
    for(unsigned i=7;i<13;++i){
        f[i].null=false;assert(!decodeRecoveryRow(f.data(),r));f[i].null=true;
    }
    RecoveryReadBudget b;
    assert(!b.expired(29999)&&b.expired(1)&&b.expired(0));
    b.reset();assert(!b.expired(0)&&b.expired(std::numeric_limits<std::uint32_t>::max()));
}
}
int main(){
    readGuards();
    snapshotConsistency();
    RecoveryRow r{{7,100,2,3},4,3,42,3,0,1,99,0,false};
    RecoverySnapshot s;
    Reconciler a;
    std::vector<RecoveryWork> w;
    assert(!a.plan(s,{},true,w));
    assert(s.load({r}));
    assert(!a.plan(s,{},false,w));
    assert(a.plan(s,{},true,w)&&w.size()==1&&w[0].action==RecoveryAction::RequestSpawn);
    assert(a.beginSpawn(42)&&!a.beginSpawn(42));
    assert(a.plan(s,{},true,w)&&w.empty()); // uncertain spawn: no repeat
    assert(!a.plan(s,{{42,500,99,0}},true,w)); // no durable attempt
    r.attemptId=1000;
    assert(s.load({r}));
    assert(a.plan(s,{{42,500,99,0}},true,w)&&w.size()==1&&w[0].action==RecoveryAction::Adopt);
    assert(a.confirmObserved(42));
    Reconciler afterRestart;
    assert(afterRestart.plan(s,{},true,w)&&w.empty()); // persisted ambiguous attempt
    assert(!afterRestart.beginSpawn(42));
    assert(afterRestart.plan(s,{{42,700,99,0}},true,w)&&w.size()==1&&w[0].runtimeToken==700);
    assert(!afterRestart.plan(s,{{42,700,99,0},{42,701,99,0}},true,w)&&w.empty());
    assert(!afterRestart.plan(s,{{42,700,98,0}},true,w)&&w.empty());
    assert(!afterRestart.plan(s,{{43,700,99,0}},true,w)&&w.empty());
    auto other=r;other.npcId=43;
    assert(!s.load({r,other}));
    other=r;other.markerRevision=2;
    assert(!s.load({other}));
    other=r;other.npcRevision=2;
    assert(!s.load({other}));
    assert(!s.load(std::vector<RecoveryRow>(RecoveryLimit+1,r)));
    r.retired=true;
    assert(s.load({r}));
    assert(afterRestart.plan(s,{},true,w)&&w.size()==1&&w[0].action==RecoveryAction::RetainRetired);
    assert(!afterRestart.plan(s,{{42,700,99,0}},true,w));
    assert(s.load({RecoveryRow{}}));
    assert(afterRestart.plan(s,{},true,w)&&w.empty());
    assert(!s.load({}));
}
