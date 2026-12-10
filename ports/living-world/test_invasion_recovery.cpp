#include "InvasionRecovery.h"
#include <cassert>
using namespace demoncore::living;
int main(){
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
