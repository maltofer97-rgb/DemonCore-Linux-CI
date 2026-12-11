#include "LivingWorldLifecycle.h"
#include <cassert>
#include <limits>
using namespace demoncore::living;
int main() {
    Lifecycle l;
    l.start(false);l.update(2000);assert(!l.running() && l.ticks()==0);
    l.start(true);l.update(999);assert(l.ticks()==0);
    l.update(1);assert(l.ticks()==1);
    l.update(std::numeric_limits<std::uint32_t>::max());assert(l.ticks()==2);
    assert(l.signals().emit(1,1,1)==EmitResult::Inserted);
    l.stop();l.update(1000);assert(!l.running() && !l.signals().has(1,1) && l.ticks()==2);
    l.start(true);assert(l.ticks()==0 && !l.signals().has(1,1));
}
