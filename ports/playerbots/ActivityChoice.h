#pragma once
#include <array>
#include <cstddef>
#include <cstdint>

namespace demoncore::bots {

inline int choose(const std::array<std::uint32_t, 8>& weights,
                  const std::array<bool, 8>& available,
                  std::uint64_t ticket) {
    std::uint64_t total = 0;
    for (std::size_t i = 0; i < weights.size(); ++i) {
        if (available[i]) {
            total += weights[i];
        }
    }

    if (total == 0) {
        return -1;
    }

    const std::uint64_t target = ticket % total;
    std::uint64_t cumulative = 0;

    for (std::size_t i = 0; i < weights.size(); ++i) {
        if (!available[i]) {
            continue;
        }

        cumulative += weights[i];
        if (target < cumulative) {
            return static_cast<int>(i);
        }
    }

    return -1;
}

} // namespace demoncore::bots
