# DC-D05 Phantom

Unverified candidate findings from limited excerpts.

## Evidence report — ObjectAccessor map-scoped target resolution

**Pinned evidence**
- Path: `DemonCore-Legion/DemonCore/src/server/game/Globals/ObjectAccessor.cpp`
- Blob: `0bd0b4b8afc25023f8739ab0ff64a1974a78a0a0`
- Lines **217–225**: `ObjectAccessor::GetUnit` and `ObjectAccessor::GetCreature` both delegate to a map-scoped lookup using the supplied `WorldObject`’s map and a typed target. This confirms **map-scoped resolution relative to the caller’s map**, not a global GUID lookup.
- Lines **227–244** show the same pattern for `GetPet`, `GetPlayer`, `FindPlayer`, and `GetTransport`, which corroborates the design but is outside the requested pair.

**A007 standalone target GUID/map/epoch guard**
- **Not verified.** No A007 source or call-site evidence is supplied.
- The core snippet supports **map scoping only**. It does **not** evidence identity matching, epoch/staleness validation, or rejection of reused GUIDs beyond whatever `GetObjectInMap` implements. `GetObjectInMap` itself is not included, so type-mismatch, invalid-GUID, stale-GUID, and epoch behavior cannot be confirmed.
- Therefore: **map-scoped core resolution is confirmed; A007’s standalone GUID/map/epoch guard is not confirmed.**
- Actual bot call paths remain unverified. No claim of Playerbots integration.

**License uncertainty**
- No license, notice, provenance, or donor clearance text is supplied. Donor license clearance is **not established** and should not be claimed.

**Compatibility gaps**
- `GetObjectInMap` signature and semantics at the pinned Legion core are not shown.
- ObjectGUID epoch/version representation and reuse behavior are not evidenced.
- Map lifetime/unload behavior and typed mismatch behavior are not evidenced.
- Legion API compatibility with any A007 wrapper remains unverified.
- Playerbots call-site compatibility remains unverified.

**Recommended tests**
1. Same-map valid GUID resolves to the expected `Unit`/`Creature`.
2. GUID present only in a different map returns null when queried through `GetUnit`/`GetCreature` from the original map.
3. Same numeric GUID in two maps resolves only within the supplied map.
4. Type mismatch: creature GUID through `GetUnit`, and unit GUID through `GetCreature`, return null or the expected typed failure.
5. Stale GUID after despawn/removal returns null.
6. Epoch/identity mismatch: stale/reused GUID does not resolve to a new object unless explicitly intended, and the A007 guard rejects it.
7. Invalid/null GUID returns null.
8. A007 guard unit tests cover mismatched identity, map, and epoch independently.
9. Bot target-selection call-path tests remain explicitly pending until call sites are supplied.

This is a targeted review of supplied evidence only, not a complete audit.