#pragma once
#include <cstdint>

namespace demoncore {
namespace generated {
namespace classes {

inline bool indexAllowed(std::uint32_t index, std::uint32_t count, bool loaded) {
    return (loaded && index < count);
}

} // namespace classes
} // namespace generated
} // namespace demoncore
