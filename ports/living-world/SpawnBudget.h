#pragma once

#include <cstdint>

namespace demoncore::living {

// Computes how many new entities may be spawned on the current tick.
// The allowance is capped by three independent constraints:
//   1. the number of spawns actually requested,
//   2. the per-tick spawn budget, and
//   3. the remaining capacity below the population limit.
// If the live population has already reached (or exceeded) the limit,
// no spawns are permitted at all.
inline std::uint32_t spawnAllowance(std::uint32_t live,
                                    std::uint32_t limit,
                                    std::uint32_t requested,
                                    std::uint32_t tickBudget) noexcept
{
    if (live >= limit)
    {
        return 0U;
    }

    // Safe: live < limit, so this unsigned subtraction cannot wrap around.
    const std::uint32_t headroom = limit - live;

    std::uint32_t allowance = (requested < tickBudget) ? requested : tickBudget;
    if (headroom < allowance)
    {
        allowance = headroom;
    }
    return allowance;
}

}  // namespace demoncore::living
