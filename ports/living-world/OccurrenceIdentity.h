#pragma once

#include <cstdint>

namespace demoncore::living {

struct OccurrenceIdentity
{
    std::uint32_t eventId;
    std::uint64_t dueAt;
    std::uint32_t stage;
    std::uint32_t slot;
};

inline bool valid(const OccurrenceIdentity& identity)
{
    return identity.eventId > 0u
        && identity.stage >= 1u && identity.stage <= 64u
        && identity.slot >= 1u && identity.slot <= 128u;
}

inline bool operator==(const OccurrenceIdentity& lhs, const OccurrenceIdentity& rhs)
{
    return lhs.eventId == rhs.eventId
        && lhs.dueAt == rhs.dueAt
        && lhs.stage == rhs.stage
        && lhs.slot == rhs.slot;
}

inline bool operator<(const OccurrenceIdentity& lhs, const OccurrenceIdentity& rhs)
{
    if (lhs.eventId != rhs.eventId)
    {
        return lhs.eventId < rhs.eventId;
    }
    if (lhs.dueAt != rhs.dueAt)
    {
        return lhs.dueAt < rhs.dueAt;
    }
    if (lhs.stage != rhs.stage)
    {
        return lhs.stage < rhs.stage;
    }
    return lhs.slot < rhs.slot;
}

} // namespace demoncore::living
