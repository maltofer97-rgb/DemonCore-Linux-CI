#include "EventScheduler.h"
#include <cassert>
#include <limits>
using namespace demoncore::living;
int main() {
    EventScheduler s;
    assert(!s.add({0,100,10,2}));
    assert(!s.add({1,100,0,0}));
    assert(!s.add({1,100,10,10}));
    assert(s.add({1,100,10,2}));
    assert(!s.add({1,100,10,2}));
    assert(s.tick(99).empty());
    auto a=s.tick(100);assert(a.size()==1 && a[0].dueAt==100);
    assert(s.tick(100).empty() && s.tick(90).empty());
    assert(s.tick(119).empty()); // expired occurrence 110 consumed
    assert(s.tick(110).empty());
    a=s.tick(121);assert(a.size()==1 && a[0].dueAt==120);
    auto cp=s.checkpoints();assert(cp.size()==1);
    EventScheduler restarted;assert(restarted.add({1,100,10,2}));
    assert(!restarted.restore({1,119}));
    assert(restarted.restore(cp[0]));
    assert(restarted.tick(121).empty());
    assert(!restarted.restore({1,110}));
    a=restarted.tick(1001);assert(a.size()==1 && a[0].dueAt==1000);
    EventScheduler busy;
    for (std::uint32_t i=1;i<=128;++i) assert(busy.add({i,10,100,1}));
    assert(!busy.add({129,10,100,1}));
    std::size_t count=0;
    for(int i=0;i<16;++i){a=busy.tick(10);assert(a.size()==8);count+=a.size();}
    assert(count==128 && busy.tick(10).empty());
    EventScheduler edge;
    const auto max=std::numeric_limits<std::uint64_t>::max();
    assert(edge.add({1,max-1,1,0}));
    a=edge.tick(max);assert(a.size()==1 && a[0].dueAt==max);
    assert(edge.tick(max).empty());
}
