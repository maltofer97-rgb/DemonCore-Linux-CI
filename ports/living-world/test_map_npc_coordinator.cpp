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
    MapNpcCoordinator expired(7);
    spawn.deadline=std::chrono::steady_clock::now()-std::chrono::seconds(1);
    assert(!expired.submit(spawn));
}
