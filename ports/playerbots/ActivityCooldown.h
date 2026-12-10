#pragma once

#include <cstdint>

namespace demoncore::bots {

inline bool activityReady(std::uint64_t now, std::uint64_t last, std::uint64_t cooldown) {
    if (now < last) {
        return false;
    }
    return now - last >= cooldown;
}

} // namespace demoncore::bots
