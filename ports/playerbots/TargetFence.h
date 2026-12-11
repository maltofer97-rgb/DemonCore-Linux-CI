#pragma once
#include <cstdint>

namespace demoncore::bots
{
    inline bool sameTarget(std::uint64_t expectedGuid,
                           std::uint64_t actualGuid,
                           std::uint32_t expectedMap,
                           std::uint32_t actualMap,
                           std::uint64_t expectedEpoch,
                           std::uint64_t actualEpoch,
                           bool inWorld)
    {
        return inWorld
            && expectedGuid != 0
            && actualGuid == expectedGuid
            && expectedMap == actualMap
            && expectedEpoch != 0
            && actualEpoch == expectedEpoch;
    }
}
