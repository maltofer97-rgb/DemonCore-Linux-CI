#pragma once
#include <atomic>
#include <cstdint>
namespace demoncore::living {
// Producers may run in native manager contexts; the sole consumer is WorldScript.
// These coalesced hints describe mutations/submitted writes, not committed DB state.
class NativeQuestSignals {
public:
    enum Reason : std::uint32_t { Save=1, Expiry=2, Reset=4, Clear=8 };
    void mark(Reason reason) noexcept { pending_.fetch_or(reason,std::memory_order_relaxed); }
    std::uint32_t consume() noexcept { return pending_.exchange(0,std::memory_order_relaxed); }
private:
    std::atomic<std::uint32_t> pending_{0};
};
class NativeEventSignals {
public:
    static constexpr int index(std::uint32_t event) noexcept {
        return event>=900&&event<=923?int(event-900):
            event>=180&&event<=191?int(event-180+24):
            event>=226&&event<=231?int(event-226+36):-1;
    }
    void mark(std::uint32_t event) noexcept {
        const auto i=index(event);
        if(i>=0)pending_.fetch_or(std::uint64_t{1}<<i,std::memory_order_relaxed);
    }
    std::uint64_t consume() noexcept {return pending_.exchange(0,std::memory_order_relaxed);}
private:
    std::atomic<std::uint64_t> pending_{0};
};
}
