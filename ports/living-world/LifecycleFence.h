#pragma once

// LifecycleFence.h — DemonCore Legion (original component)
// Standalone C++17 header, no external dependencies, no I/O.
//
// Provides a strict lifecycle validity gate for demoncore::living.
// A lifecycle is considered valid if and only if:
//   1. it is flagged active,
//   2. the expected and actual instance IDs match and are nonzero,
//   3. the expected and actual epoch counters match and are nonzero.
// Zero-valued IDs or epochs are rejected even when both sides agree,
// so freshly-initialized, cleared, or tombstoned slots never pass.

#include <cstdint>

namespace demoncore::living {

inline bool validLifecycle(std::uint64_t expected,
                           std::uint64_t actual,
                           std::uint64_t expectedEpoch,
                           std::uint64_t actualEpoch,
                           bool active) noexcept
{
    // IDs must match exactly and must not be the reserved zero value.
    const bool idsMatch = (expected == actual) && (expected != 0u);

    // Epochs must match exactly and must not be the reserved zero value.
    const bool epochsMatch = (expectedEpoch == actualEpoch) && (expectedEpoch != 0u);

    // All three conditions must hold simultaneously.
    return active && idsMatch && epochsMatch;
}

} // namespace demoncore::living
