#include "MapNpcCoordinator.h"
#include <cassert>
#include <thread>
using namespace demoncore::living;
int main(){
    NpcIdentity n{42,1000,7,{1,200,2,2},99,0,0};
    RuntimeGuid guid{123,456};
    MapNpcCoordinator c(7);
    auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    MapNpcCommand spawn{n,{},MapNpcOp::Spawn,0,0,0,0,deadline};
    assert(c.submit(spawn)&&!c.submit(spawn));
    assert(!c.take(1,0,true)&&!c.take(0,0,false)&&!c.take(0,1,true));
    std::thread map([&]{auto work=c.take(0,0,true);assert(work&&work->npc==n);assert(c.finishSpawn(n,guid,true));});
    map.join();
    auto result=c.receipt();assert(result&&result->success&&!result->removed);
    c.beginDrain();
    auto next=spawn;next.npc.id=43;assert(!c.submit(next));
    MapNpcCommand drain{n,guid,MapNpcOp::Drain,0,0,0,0,deadline};
    assert(c.submit(drain));
    assert(!c.nativeRemoved(0,0,n.id,n.attempt,n.epoch,guid,true)); // not in flight
    assert(c.take(0,0,true));
    assert(!c.idle());
    assert(!c.nativeRemoved(0,0,n.id,n.attempt,n.epoch,guid,false));
    assert(!c.nativeRemoved(0,0,n.id,n.attempt,n.epoch,{124,456},true));
    auto stale=n;stale.epoch=8;
    assert(!c.nativeRemoved(0,0,stale.id,stale.attempt,stale.epoch,guid,true));
    assert(c.nativeRemoved(0,0,n.id,n.attempt,n.epoch,guid,true));
    assert(!c.nativeRemoved(0,0,n.id,n.attempt,n.epoch,guid,true)&&!c.idle());
    result=c.receipt();assert(result&&result->removed&&result->success);
    assert(c.idle());
    c.stop();assert(!c.idle()&&!c.submit(drain));
    MapNpcCoordinator zones(7);
    auto z=n;z.id=50;z.map=1220;z.instance=100;
    auto other=z;other.id=51;other.instance=200;
    auto invalid=z;invalid.instance=0;
    assert(!invalid.valid());
    assert(!validWorldRoute(0,100)&&!validWorldRoute(1220,0)&&validWorldRoute(1669,200));
    auto zcmd=spawn;zcmd.npc=z;
    auto ocmd=spawn;ocmd.npc=other;
    assert(zones.requestProbe(zcmd));
    assert(!zones.takeProbe(1220,0,true)&&!zones.takeProbe(1220,200,true));
    assert(!zones.pollProbe(z));
    auto probe=zones.takeProbe(1220,100,true);assert(probe&&probe->npc==z);
    assert(!zones.completeProbe(other,true));
    assert(zones.completeProbe(z,true));
    assert(zones.pollProbe(z)==true);
    assert(!zones.take(1220,100,true)); // probe is never a spawn command
    assert(zones.submit(zcmd)&&zones.submit(ocmd));
    assert(!zones.take(1220,0,true)&&!zones.take(1220,300,true));
    auto selected=zones.take(1220,200,true);assert(selected&&selected->npc==other);
    assert(zones.finishSpawn(other,{1000,2000},true));
    selected=zones.take(1220,100,true);assert(selected&&selected->npc==z);
    assert(zones.finishSpawn(z,guid,true));
    assert(zones.receipt()&&zones.receipt());
    NpcDeathNotice notice{1220,100,z.id,z.attempt,z.epoch,guid};
    assert(zones.nativeDeath(notice));
    auto wrong=notice;wrong.instance=200;
    assert(!zones.nativeDeath(wrong));
    assert(zones.deathNotice()==notice);
    MapNpcCommand retire{z,guid,MapNpcOp::Retire,0,0,0,0,deadline};
    assert(zones.submit(retire)&&!zones.take(1220,200,true)&&zones.take(1220,100,true));
    assert(!zones.nativeRemoved(1220,200,z.id,z.attempt,z.epoch,guid,false));
    assert(zones.deferRemoval(retire)); // no effect was invoked
    assert(!zones.nativeRemoved(1220,100,z.id,z.attempt,z.epoch,guid,false));
    assert(zones.take(1220,100,true));
    assert(zones.nativeRemoved(1220,100,z.id,z.attempt,z.epoch,guid,false));
    assert(zones.receipt()->removed);
    MapNpcCoordinator expired(7);
    spawn.deadline=std::chrono::steady_clock::now()-std::chrono::seconds(1);
    assert(!expired.submit(spawn));
}
