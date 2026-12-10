# DC-D03 Titan

Unverified candidate findings from limited excerpts.

# Evidence-based review: `Creature::AddToWorld` / `RemoveFromWorld`

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Entities/Creature/Creature.cpp`, blob `1c32d4e2…`, lines 506–563 only. Excerpt is truncated after line 563 (remainder of `RemoveFromWorld` not supplied). **License uncertainty:** no LICENSE text supplied; cores of this TrinityCore lineage are typically GPL-2.0, but the fork's actual terms are unverified from the given data. **Not a complete audit**; no native crash is claimed or evidenced.

## Lookup registration ordering (506–537)
- Guid registration (511) occurs **before** the in-world state is set (via 512). Window W1: object is accessor-lookupable while `IsInWorld()` is still false.
- Idempotence: add is gated on `!IsInWorld()` (509); repeated adds are no-ops.
- Conditional behavior: vehicle-kit install and AI init only when not teleporting (514–519); zone-script dual callbacks (521–525); battleground callback (527–528); visibility-container add restricted by `MaxVisible`, non-summon status, and unit-type masks (531–533); rare-departure scheduling (535).

## Removal ordering and map-unload exception (539–563)
- Line 543 captures the entry defensively into a local; its purpose is undocumented in the excerpt — noted neutrally, no crash inference.
- **Map-unload exception (545):** when the map is unloading, zone-script and battleground removal callbacks and the visibility-container removal (547–557) are skipped — the comment states the map's own deletion autoclears them.
- Formation removal (560–561) and `Unit::RemoveFromWorld` (562) run regardless of unload state.
- Accessor deregistration (563) occurs **after** the in-world flag is cleared (562). Window W2: object remains guid-lookupable while no longer in-world.
- Net relation: **registration lifetime strictly contains in-world lifetime** — accessor state and in-world flag diverge in both W1 and W2.

## A010 as a standalone identity/epoch guard
- A010 is an **independent predicate**, not part of the native lifecycle: it must not assume the two state signals coincide. Implemented via `IsInWorld()` alone, it misclassifies W1/W2.
- GUID identity is insufficient in this lineage: spawn-guid creatures typically reuse GUIDs across respawn/map-reload cycles, and map unload destroys the objects (per 545's comment), invalidating pointer identity. A standalone A010 therefore needs an external epoch/token source to distinguish generations; none is evidenced in the excerpt — a gap for a truly standalone design.
- Independence limits: without lifecycle hooks, A010 cannot observe no-op calls (509/541) or the transition windows themselves; it can detect stale references and current registration, but cannot verify lifecycle order. The authoritative terminal signal is accessor removal (563), which lags the in-world transition — the guard must tolerate that lag and must not depend on script/bg/MaxVisible side effects, which are absent on the unload path.

## Negative tests (proposed)
1. W1: assert lookup succeeds while in-world flag is false during add.
2. W2: assert lookup succeeds after in-world flag clears, before accessor removal.
3. Unload path: assert zone/bg callbacks and MaxVisible removal are skipped while accessor removal still executes.
4. Idempotence: double add/remove produce no externally observable state change.
5. Teleport path: AI/vehicle init skipped; A010 must not read AI/vehicle state as identity evidence.
6. Respawn with reused GUID: GUID-only A010 fails to detect substitution; epoch-based variant passes only if an epoch source exists.

## Compatibility gaps
- Post-563 truncation: cannot confirm symmetric teardown of vehicle kit/AI installed at 516–518, nor any counterpart to 535's scheduling.
- Add-side `SearchFormation` (513) vs removal keyed on `m_formation` (560): formation may be unset at removal.
- Internals of `Unit::RemoveFromWorld` (562) unsupplied; lookups within it could observe the W2 half-state.
- MaxVisible membership (531) is conditional and unusable as a registration proxy for summons/guardians/pets/totems.