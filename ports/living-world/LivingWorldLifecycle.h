#pragma once
#include "RuntimeSignals.h"
#include <cstdint>
namespace demoncore::living {
class Lifecycle {
public:
    void start(bool enabled) { signals_.reset(); elapsed_=0; ticks_=0; running_=enabled; }
    void update(std::uint32_t diff) {
        if (!running_) return;
        // At most one maintenance tick per world tick; discard excessive catch-up.
        elapsed_+=diff;
        if (elapsed_>=1000) { elapsed_=0; ++ticks_; }
    }
    void stop() { running_=false; elapsed_=0; signals_.reset(); }
    bool running() const { return running_; }
    std::uint64_t ticks() const { return ticks_; }
    RuntimeSignals& signals() { return signals_; }
private:
    RuntimeSignals signals_{128,64};
    std::uint64_t elapsed_=0,ticks_=0;
    bool running_=false;
};
}
