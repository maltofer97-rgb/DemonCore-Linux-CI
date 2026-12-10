#pragma once
#include "NpcWorldFence.h"
namespace demoncore::living {
// No production content has passed a full world DB + phase + ownership audit.
// Only the isolated fixture installer may change this constant in its local copy.
// Never make it a config switch or derive it from database contents.
inline constexpr std::uint32_t FixtureEntry = 0;
inline constexpr bool nativeEventReserved(std::uint32_t id) {
    return id>=900&&id<=923;
}
inline constexpr bool nativeEntryReserved(std::uint32_t entry) {
    return entry>=900001&&entry<=900099;
}
inline constexpr bool fixtureEnabled(){return FixtureEntry!=0&&!nativeEntryReserved(FixtureEntry);}
inline bool contentAllowsSpawn(const NpcIdentity& n){
    return fixtureEnabled()&&n.valid()&&n.invasion.event==7&&n.invasion.due==300&&
        n.invasion.stage==1&&n.invasion.revision==1&&n.map==0&&n.instance==0&&
        n.entry==FixtureEntry&&!nativeEventReserved(n.invasion.event)&&!nativeEntryReserved(n.entry);
}
}
