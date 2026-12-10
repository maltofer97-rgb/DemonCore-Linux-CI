#include "NativeContentPolicy.h"
#include <cassert>
using namespace demoncore::living;
int main(){
    static_assert(!fixtureEnabled());
    static_assert(nativeEventReserved(900)&&nativeEventReserved(923)&&!nativeEventReserved(924));
    static_assert(nativeEntryReserved(900001)&&nativeEntryReserved(900099)&&!nativeEntryReserved(900100));
    NpcIdentity n{42,1000,7,{7,300,1,1},100,0,0};
    assert(n.valid()&&!contentAllowsSpawn(n));
    n.map=1220;n.instance=100;n.entry=119515;
    assert(n.valid()&&!contentAllowsSpawn(n));
    n.map=1669;assert(n.valid()&&!contentAllowsSpawn(n));
    n.map=1;n.instance=0;n.invasion.event=900;n.entry=900001;
    assert(n.valid()&&!contentAllowsSpawn(n));
    n.invasion.event=50000;n.entry=999999;
    assert(n.valid()&&!contentAllowsSpawn(n)); // unknown custom is not reviewed
}
