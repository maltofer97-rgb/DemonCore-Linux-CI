#include "NpcWorldFence.h"
#include <cassert>
using namespace demoncore::living;
int main(){
    NpcIdentity n{42,1000,7,{1,200,2,2},99,0,0};
    RuntimeGuid guid{123,456};
    NpcWorldFence f(7);
    assert(!f.begin(n,false,true,true));
    assert(!f.begin(n,true,false,true));
    assert(!f.begin(n,true,true,false));
    auto other=n;other.instance=1;assert(!f.begin(other,true,true,true));
    other=n;other.epoch=8;assert(!f.begin(other,true,true,true));
    assert(!f.bind(n,guid));
    assert(f.begin(n,true,true,true));
    assert(!f.begin(n,true,true,true));
    assert(f.bind(n,guid));
    assert(!f.bind(n,guid));
    other=n;other.id=43;other.attempt=1001;
    assert(f.begin(other,true,true,true));
    assert(!f.bind(other,guid));
    assert(f.bind(other,{124,456}));
    assert(!f.authorizesCleanup(n,guid,false,true,true));
    assert(!f.authorizesCleanup(n,guid,true,false,true));
    assert(!f.authorizesCleanup(n,guid,true,true,false));
    assert(!f.authorizesCleanup(n,{124,456},true,true,true));
    auto stale=n;stale.invasion.revision=1;
    assert(!f.authorizesCleanup(stale,guid,true,true,true));
    stale=n;stale.attempt=999;
    assert(!f.authorizesCleanup(stale,guid,true,true,true));
    assert(f.authorizesCleanup(n,guid,true,true,true));
    assert(f.markCleanup(n.id)&&!f.markCleanup(n.id));
    assert(!f.begin(n,true,true,true));
    NpcWorldFence reloaded(7);
    assert(!reloaded.adopt(n,guid,false,true,true));
    assert(!reloaded.adopt(n,guid,true,false,true));
    assert(reloaded.adopt(n,guid,true,true,true));
    assert(!reloaded.begin(n,true,true,true));
    assert(reloaded.authorizesCleanup(n,guid,true,true,true));
    NpcWorldFence restarted(8);
    assert(!restarted.begin(n,true,true,true));
    assert(!restarted.authorizesCleanup(n,guid,true,true,true));
    assert(!restarted.bind(n,guid));
    assert(!restarted.adopt(n,guid,true,true,true));
}
