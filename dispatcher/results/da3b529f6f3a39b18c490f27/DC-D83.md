# DC-D83 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Living-World Audit — GameEventMgr.cpp (pinned window)

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Events/GameEventMgr.cpp` @ `9b19a73e8ffc02bdf5f77e0c8f75425623ce5459`, lines 1728–1772 only. This is a partial window, not a complete audit. No donor README was supplied, so no comparative context exists. License metadata has not been verified; presence of any license file is not clearance to reuse.

## Observed native evidence (file/line)

- **L1728–1730:** condition lookup in `mGameEvent[event_id].conditions` with iterator comparison; early-out if not registered.
- **L1733–1738:** increments `done` only while `done < reqNum`, then clamps `done` to `reqNum`. In-memory state is capped.
- **L1740–1752:** persistence via delete-then-insert prepared statements inside a single transaction (`CHAR_DEL_GAME_EVENT_CONDITION_SAVE`, `CHAR_INS_GAME_EVENT_CONDITION_SAVE`), with `done` bound as float (L1750) while the in-memory compare uses integer semantics.
- **L1754–1760:** if `CheckOneGameEventConditions` passes, world state is saved and a forced event update is triggered.
- **L1766–1771:** `CheckOneGameEventConditions` iterates all conditions and returns false on the first `done < reqNum`.

## Unverified hypotheses (not defects)

1. **H1 — Numeric representation drift:** `setFloat(2, citr->second.done)` (L1750) persists a value whose in-memory type is not visible in this window. If `done`/`reqNum` are integral and `reqNum` exceeds float-integer precision ranges, round-trip fidelity is untested. *Hypothesis only; requires type declarations outside the supplied window.*
2. **H2 — Off-by-one/partial update:** `done += num` (L1735) can exceed `reqNum` before clamping (L1737–1738); clamping means overshoot is not persisted, which appears intentional but is unverified against intended semantics.
3. **H3 — Concurrency:** two threads updating the same `event_id` between L1733 and L1752 could interleave transactions; the window shows no locking. Whether the caller serializes is unknown (caller not in window).
4. **H4 — Check-before-commit ordering:** `CheckOneGameEventConditions` (L1754) runs against in-memory state after commit; if the transaction fails, memory and DB may diverge — transaction failure handling is not visible here.

## Compatibility gaps

- No adjacent lines (callers, `num` origin, `event_id` bounds checks, locking) are in the window — `mGameEvent[event_id]` indexing (L1728, L1768) is unguarded *within this view*; bounds behavior is unknown.
- Float vs. integer semantics of `done` cannot be reconciled without the struct definition.
- `CHAR_DEL/INS_GAME_EVENT_CONDITION_SAVE` schema and prepared-statement registration are outside the window.
- No donor README supplied → no cross-tree behavioral comparison performed.

## Proposed isolated boundary tests (no native gameplay changes)

1. **T1 (H1):** unit-level round-trip of `done` at `0`, `reqNum-1`, `reqNum`, and a large `reqNum` near float precision limits; assert DB read-back equals clamped in-memory value.
2. **T2 (H2):** call the increment path with `num` spanning `0`, `1`, and `num > remaining`; assert final `done == reqNum` and persistence matches.
3. **T3 (H3):** concurrent increments on one `event_id` under a test harness; assert final `done` equals `reqNum` and no torn delete/insert pairs.
4. **T4 (H4):** injected commit failure; assert memory and DB states, and that `CheckOneGameEventConditions` does not fire `ForceGameEventUpdate` on an uncommitted state.
5. **T5:** `event_id` at boundary values (0, max, out-of-range) against `mGameEvent` indexing — *only after the container's bounds behavior is read from surrounding source*.

## Defects

None established. Every item above is a hypothesis requiring integration evidence (full file context, schema, caller analysis) before any change could be justified.

**Not a complete audit:** only 45 lines of one file at one pin were examined.