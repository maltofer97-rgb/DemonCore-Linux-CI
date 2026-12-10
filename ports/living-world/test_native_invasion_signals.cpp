#include "NativeInvasionSignals.h"
#include <cassert>
#include <thread>
#include <array>
using namespace demoncore::living;
int main(){
    NativeQuestSignals quests;NativeEventSignals events;
    assert(!quests.consume()&&!events.consume());
    quests.mark(NativeQuestSignals::Save);quests.mark(NativeQuestSignals::Save);
    quests.mark(NativeQuestSignals::Reset);
    assert(quests.consume()==5&&!quests.consume());
    events.mark(0);events.mark(899);events.mark(924);events.mark(179);events.mark(192);events.mark(225);events.mark(232);
    assert(!events.consume());
    std::array<std::thread,3> producers{
        std::thread([&]{for(unsigned i=900;i<=923;++i){events.mark(i);events.mark(i);}quests.mark(NativeQuestSignals::Save);}),
        std::thread([&]{for(unsigned i=180;i<=191;++i)events.mark(i);quests.mark(NativeQuestSignals::Expiry);}),
        std::thread([&]{for(unsigned i=226;i<=231;++i)events.mark(i);quests.mark(NativeQuestSignals::Clear);})
    };
    for(auto& t:producers)t.join();
    assert(events.consume()==((std::uint64_t{1}<<42)-1));
    assert(quests.consume()==11);
    assert(!events.consume()&&!quests.consume());
    events.mark(900);events.mark(231);
    assert(events.consume()==(std::uint64_t{1}|(std::uint64_t{1}<<41)));
}
