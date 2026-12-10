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
    NativeAssaultObservation obs;
    assert(obs.accept(a)&&!obs.accept(a));
    assert(obs.accept({})&&!obs.accept({}));
    assert(obs.accept(a));
    obs.reset(); // new process re-observes existing native occurrence, no action replay
    assert(obs.accept(a)&&!obs.accept(a));
    assert(obs.last()==a);
    std::cout<<"PASS native assault observation: exact identity, expiry, conflict, unknown, dedup and restart\n";
}
