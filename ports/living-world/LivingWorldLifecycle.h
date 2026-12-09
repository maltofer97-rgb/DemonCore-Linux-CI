#pragma once
#include "RuntimeSignals.h"
#include "EventScheduler.h"
#include <cstdint>
namespace demoncore::living {
class Lifecycle {
public:
    void start(bool enabled) { signals_.reset(); scheduler_.clear(); pending_.clear(); elapsed_=0; ticks_=0; running_=enabled; }
    void update(std::uint32_t diff, std::uint64_t now=0) {
        if (!running_) return;
        // At most one maintenance tick per world tick; discard excessive catch-up.
        elapsed_+=diff;
        if (elapsed_>=1000) { elapsed_=0; ++ticks_; pending_=scheduler_.tick(now); }
    }
    void stop() { running_=false; elapsed_=0; signals_.reset(); scheduler_.clear(); pending_.clear(); }
    bool running() const { return running_; }
    std::uint64_t ticks() const { return ticks_; }
    EventScheduler& scheduler() { return scheduler_; }
    const std::vector<EventOccurrence>& pending() const { return pending_; }
    RuntimeSignals& signals() { return signals_; }
private:
    EventScheduler scheduler_;
    std::vector<EventOccurrence> pending_;
    RuntimeSignals signals_{128,64};
    std::uint64_t elapsed_=0,ticks_=0;
    bool running_=false;
};
}
