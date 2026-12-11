#include "NativeAssaultObservation.h"
#include <cassert>
#include <iostream>
#include <string>
using namespace demoncore::living;
int main(int argc,char** argv){
    if(argc==2&&std::string(argv[1])=="--sql"){std::cout<<NativeAssaultSelect<<";\n";return 0;}
    const NativeAssaultRow az{45838,146,7334,100,200,13002,1};
    const NativeAssaultRow hm{45840,146,7503,100,200,13003,1};
    using S=AssaultObservationState;
    assert(observeAssaults({},150).state==S::NoCurrentPersistedWrapper);
    auto a=observeAssaults({az},150);
    assert(a.state==S::PersistedWrapper&&a.quest==45838&&a.zone==7334&&a.start==100&&a.reset==200);
    assert(observeAssaults({az},200).state==S::NoCurrentPersistedWrapper);
    assert(observeAssaults({az},99).state==S::Unknown);
    assert(observeAssaults({az,hm},150).state==S::Unknown);
    assert(observeAssaults({az,az},150).state==S::Unknown);
    assert(observeAssaults({az,hm,az,hm,az},150).state==S::Unknown);
    auto bad=az;bad.quest=999999;assert(observeAssaults({bad},150).state==S::Unknown);
    bad=az;bad.info=139;assert(observeAssaults({bad},150).state==S::Unknown);
    bad=az;bad.zone=7503;assert(observeAssaults({bad},150).state==S::Unknown);
    bad=az;bad.variable=13003;assert(observeAssaults({bad},150).state==S::Unknown);
    bad=az;bad.value=0;assert(observeAssaults({bad},150).state==S::Unknown);
    bad=az;bad.reset=100;assert(observeAssaults({bad},150).state==S::Unknown);
    bad=az;bad.start=0;assert(observeAssaults({bad},150).state==S::Unknown);
    assert(observeAssaults({az},0).state==S::Unknown);
    auto next=hm;next.start=201;next.reset=300;
    assert(observeAssaults({az,next},250).quest==45840);
    assert(observeAssaultSnapshot({},1,true,150).state==S::NoCurrentPersistedWrapper);
    assert(observeAssaultSnapshot({},0,true,150).state==S::Unknown);
    assert(observeAssaultSnapshot({},1,false,150).state==S::Unknown);
    assert(observeAssaultSnapshot({az},2,false,150).state==S::Unknown);
    assert(observeAssaultSnapshot({az},1,true,150).state==S::Unknown);
    assert(observeAssaultSnapshot({},2,true,150).state==S::Unknown);
    assert(observeAssaultSnapshot({az},5,false,150).state==S::Unknown);
    assert(observeAssaultSnapshot({az},1,false,150)==a);
    NativeAssaultReadFence fence;
    assert(!fence.finish());
    fence.invalidate();fence.begin();assert(fence.finish()&&!fence.finish());
    fence.begin();fence.invalidate();fence.invalidate();assert(!fence.finish());
    fence.begin();assert(fence.finish()); // a fresh read can restore telemetry
    fence.begin();fence.reset();assert(!fence.finish()); // stopped process cannot publish
    NativeAssaultObservation obs;
    assert(obs.accept(a)&&!obs.accept(a));
    // A native hint invalidates already-published telemetry; stale in-flight
    // completion may not restore it even if it would otherwise be valid.
    fence.begin();fence.invalidate();
    assert(obs.accept({})&&!obs.accept({}));
    if(fence.finish())obs.accept(a);
    assert(obs.last().state==S::Unknown);
    fence.begin();assert(fence.finish());
    assert(obs.accept(a));
    obs.reset(); // new process re-observes existing native occurrence, no action replay
    assert(obs.accept(a)&&!obs.accept(a));
    assert(obs.last()==a);
    std::cout<<"PASS native assault observation: exact identity, expiry, conflict, unknown, dedup, restart, stale read invalidation and incomplete snapshot rejection\n";
}
