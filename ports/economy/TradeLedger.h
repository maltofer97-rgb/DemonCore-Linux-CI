#pragma once

#include <cstdint>
#include <limits>

namespace demoncore::economy {

inline bool transfer(std::uint64_t& buyer, std::uint64_t& seller, std::uint64_t amount) noexcept {
    if (&buyer == &seller) {
        return false;
    }
    if (buyer < amount) {
        return false;
    }
    if (seller > (std::numeric_limits<std::uint64_t>::max)() - amount) {
        return false;
    }
    buyer -= amount;
    seller += amount;
    return true;
}

}  // namespace demoncore::economy
