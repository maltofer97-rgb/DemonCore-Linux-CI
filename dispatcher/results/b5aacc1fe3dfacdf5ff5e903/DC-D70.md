# DC-D70 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Living-World Audit — GameEventMgr.cpp (pinned window)

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Events/GameEventMgr.cpp` @ `9b19a73e8ffc02bdf5f77e0c8f75425623ce5459`, lines 1442–1486 only. Window-limited; this is not a complete audit. No code was reproduced, no build/run commands issued.

## 1. What the window actually shows

- **Creature teardown (1442–1456):** loop over creature spawn IDs; `CreatureData` looked up (1443); pooled entries are diverted to a respawn-pool set and skipped (1445–1449); non-pooled entries are removed from grid (1451), then a world lookup (1453) schedules a delayed removal ~10 ticks later (1454).
- **Event-spawn creature teardown (1458–1466):** gated on `event_id > 0`, consumes event spawn entries (1460), world lookup by stored identifier directly (1463), same delayed-removal pattern (1464).
- **Bounds guard (1468–1473):** validates `internal_event_id` against `mGameEventGameobjectGuids` size; logs and **returns early** on violation (1472).
- **Gameobject teardown (1475–1486):** cross-event retention check via `hasGameObjectActiveEventExcept` (1478); pooled GOs diverted (1483–1486); non-pooled GO path begins at 1481 (continues past window).

## 2. Specific reproducible safety hypothesis (primary)

**H-A — asymmetric mid-teardown early return:** the guard at 1468–1473 returns at 1472 *after* creature teardown (1442–1466) has already mutated grid/world state, but *before* any gameobject teardown runs. If `internal_event_id` can be out of range (negative, or ≥ vector size), the event ends half-unspawned: creatures removed, gameobjects retained.
- Reproducibility: drive unspawn with `internal_event_id` at `-1` and at `size()`, then assert creature-removal count > 0 while gameobject-removal count == 0.
- **Status: unverified hypothesis.** The guard is defensive; whether the range can be reached at runtime depends on callers above/below this window. No defect claimed.

## 3. Secondary hypotheses (all unverified)

- **H-B — raw-pointer delayed capture (1454, 1464):** lambda captures a raw `Creature*`; the `if (creature)` test is a null check, not a liveness check. Safety depends entirely on whether the delayed-event queue is flushed before object destruction — semantics not visible in this window.
- **H-C — state divergence window (1451 vs 1454):** grid removal is immediate, world destruction is deferred ~10 ticks; a respawn or query landing in that interval observes inconsistent state.
- **H-D — cross-event check asymmetry:** gameobjects have an explicit other-active-event retention check (1478); no analogous check is visible for creatures (1443–1455). The creature loop header lies **above line 1442**, so such a check may exist outside the window — cannot be confirmed here.
- **H-E — double-scheduling:** the two creature paths (1454 and 1464) use identical delayed-removal patterns; a creature present in both grid data and event-spawn data could be scheduled twice. Idempotence of the removal list is outside the window.
- **H-F — identifier-form mismatch:** path 1453 reconstructs a GUID from `mapid`/`id`/`itr`, while path 1463 uses `itr` directly. Correctness hinges on container element types defined elsewhere.

None of H-A…H-F is an actual defect without integration evidence.

## 4. License

No license text, header, or file is present in the supplied data for this path. TrinityCore-derived trees are commonly GPL-3.0-family with attribution exceptions, but **license metadata is not clearance** and cannot be verified from this window. Redistribution or derivative use is **unresolved** pending upstream license-file review at the pinned commit.

## 5. Compatibility gaps

API surface assumed but not verifiable from this window: templated `ObjectAccessor::GetObjectInWorld` with a null-sentinel overload (1453, 1463); `ObjectGuid::Create<HighGuid::Creature>` (1453); `Creature::AddDelayedEvent` with lambda payload (1454, 1464); `TakeEventSpawns` container semantics (1460); `RemoveCreatureFromGrid` / `GetGOData` / `hasGameObjectActiveEventExcept`; respawn-pool set consumption (out of window). A port to a different core revision may not satisfy these signatures or lifetimes. Fork provenance ("DemonCore-Legion") is itself unverified.

## 6. Donor README

**Not supplied** in the provided data. No donor-context comparison was performed; nothing in this report relies on one.

## 7. Proposed isolated boundary tests (test design only — no native gameplay changes)

1. **Range edges:** `internal_event_id = -1` and `= mGameEventGameobjectGuids.size()` → expect logged error + early return; assert gameobject vector untouched and record whether creature teardown already executed (H-A).
2. **Pool diversion:** pooled creature → assert respawn-pool set gains the pool ID, grid entry retained, no delayed removal scheduled (1445–1449).
3. **Non-pooled creature:** present in world → assert grid removal occurred and exactly one delayed removal scheduled (H-E).
4. **GUID reconstruction:** world object whose GUID differs from the 1453 construction → assert lookup misses without crash (H-F).
5. **Cross-event GO retention:** same GO GUID owned by active events A and B; unspawn A → assert GO retained (1478).
6. **Cross-event creature:** same creature owned by A and B; unspawn A → assert whether creature survives; result resolves H-D depending on pre-1442 code.
7. **Delayed-event lifetime:** destroy object before the 10-tick delay elapses under a controlled clock → assert no dereference (H-B).
8. **Interval query:** query/respawn during the 10-tick gap → assert documented or observed state (H-C).

**Bottom line:** one concrete, testable safety hypothesis (H-A, partial teardown on early return at 1472) plus five secondary hypotheses; zero confirmed defects; license status unresolved; compatibility contingent on fork-specific APIs outside the window.