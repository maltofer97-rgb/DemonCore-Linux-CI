#include "RuntimeSignals.h"
#include <cassert>
using namespace demoncore::living;
int main() {
    RuntimeSignals s(2, 2);
    assert(s.emit(0,1,1)==EmitResult::Invalid);
    assert(s.emit(1,0,1)==EmitResult::Invalid);
    assert(s.emit(1,2,10)==EmitResult::Inserted);
    assert(s.emit(1,2,99)==EmitResult::Duplicate);
    assert(s.emit(1,1,10)==EmitResult::Inserted);
    auto v=s.list(1);
    assert(v.size()==2 && v[0].id==1 && v[1].id==2 && v[1].emittedAt==10);
    assert(s.emit(1,3,12)==EmitResult::Capacity);
    assert(s.emit(2,1,20)==EmitResult::Inserted);
    assert(s.emit(3,1,20)==EmitResult::Capacity);
    assert(!s.has(2,2));
    s.clear(1);
    assert(s.list(1).empty() && s.has(2,1));
    assert(s.emit(3,1,20)==EmitResult::Inserted);
    s.reset();
    assert(!s.has(2,1) && !s.has(3,1));
    RuntimeSignals disabled(1,0);
    assert(disabled.emit(1,1,1)==EmitResult::Capacity);
}
