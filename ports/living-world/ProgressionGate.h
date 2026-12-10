#pragma once

#include <cstdint>

namespace demoncore {
namespace living {

inline bool progressionAllowed(std::uint32_t reached,
                               std::uint32_t required,
                               std::uint32_t maxStage,
                               bool enabled) {
    if (!enabled) {
        return false;
    }
    if (maxStage == 0u) {
        return false;
    }
    if (required < 1u) {
        return false;
    }
    if (reached < required) {
        return false;
    }
    if (reached > maxStage) {
        return false;
    }
    return true;
}

}  // namespace living
}  // namespace demoncore
