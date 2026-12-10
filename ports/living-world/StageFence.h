#pragma once

#include <cstdint>
#include <limits>

namespace demoncore::living {

// StageFence gate predicate (original component for DemonCore Legion).
//
// canAdvance() reports whether a staged cursor may move forward. It
// returns true only when every fence condition holds:
//   1. the worker is running;
//   2. the stage window is sane: 1 <= stage <= count <= 64;
//   3. the observed stage equals the expected stage;
//   4. the observed revision equals the expected revision;
//   5. the revision is not saturated (revision < UINT64_MAX).
//
// Pure computation only: no I/O, no global state, no dependencies
// beyond the standard <cstdint> and <limits> headers.

[[nodiscard]] inline bool canAdvance(std::uint32_t stage,
                                     std::uint32_t count,
                                     std::uint64_t revision,
                                     std::uint32_t expectedStage,
                                     std::uint64_t expectedRevision,
                                     bool running) noexcept
{
    // The gate stays closed unless the worker is live.
    if (!running) {
        return false;
    }

    // A zero-length or oversized window admits no stage at all.
    if (count == 0u || count > 64u) {
        return false;
    }

    // The stage must lie inside the window [1, count].
    if (stage == 0u || stage > count) {
        return false;
    }

    // The cursor must be parked exactly on the expected stage.
    if (stage != expectedStage) {
        return false;
    }

    // The revision must match the expected one exactly.
    if (revision != expectedRevision) {
        return false;
    }

    // A saturated revision has nowhere left to advance.
    constexpr std::uint64_t maxRevision =
        std::numeric_limits<std::uint64_t>::max();
    if (revision >= maxRevision) {
        return false;
    }

    return true;
}

} // namespace demoncore::living
