#pragma once

#include <cstdint>
#include <limits>

namespace demoncore::economy {

// Returns base scaled by adjustmentBps (clamped to [-5000, 5000] bps),
// computed in integer arithmetic with saturation at UINT64_MAX, then
// clamped into [floor, ceiling]. If floor > ceiling the range is invalid
// and 0 is returned.
inline std::uint64_t boundedPrice(std::uint64_t base,
                                   std::int32_t adjustmentBps,
                                   std::uint64_t floor,
                                   std::uint64_t ceiling) {
    if (floor > ceiling) {
        return 0;
    }

    constexpr std::uint64_t kMax = (std::numeric_limits<std::uint64_t>::max)();
    constexpr std::uint64_t kDivisor = 10000;

    std::int64_t adjustment = static_cast<std::int64_t>(adjustmentBps);
    if (adjustment > 5000) {
        adjustment = 5000;
    } else if (adjustment < -5000) {
        adjustment = -5000;
    }

    // adjustment is in [-5000, 5000], so factor is in [5000, 15000].
    const std::uint64_t factor =
        static_cast<std::uint64_t>(10000 + adjustment);

    // base * factor / 10000 == quotient * factor + remainder * factor / 10000,
    // which avoids ever forming base * factor (which can overflow).
    const std::uint64_t quotient = base / kDivisor;
    const std::uint64_t remainder = base % kDivisor;

    std::uint64_t scaled = 0;
    if (quotient > kMax / factor) {
        // quotient * factor already exceeds UINT64_MAX; saturate.
        scaled = kMax;
    } else {
        scaled = quotient * factor;
        // remainder <= 9999 and factor <= 15000, so this product fits.
        const std::uint64_t remPart = (remainder * factor) / kDivisor;
        if (scaled > kMax - remPart) {
            scaled = kMax;
        } else {
            scaled += remPart;
        }
    }

    if (scaled < floor) {
        return floor;
    }
    if (scaled > ceiling) {
        return ceiling;
    }
    return scaled;
}

}  // namespace demoncore::economy
