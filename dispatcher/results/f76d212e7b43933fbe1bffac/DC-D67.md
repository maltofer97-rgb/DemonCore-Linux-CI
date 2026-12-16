# DC-D67 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Audit Report — GameEventMgr.cpp @ 9b19a73e (lines 1373–1417)

**Scope:** Single pinned blob window only. Not a complete audit. No code reproduced; no retail/fork gameplay behavior inferred.

## 1. Evidence (path @ commit `9b19a73e8ffc02bdf5f77e0c8f75425623ce5459`)

| Lines | Observation |
|---|---|
| 1374–1375 | Unspawn uses current coords; gated on `!map->Instanceable() && map->IsGridLoaded(...)`. `map` nullity not visible in this window. |
| 1377–1381 | Allocation of `StaticTransport`/`GameObject` followed by DB load; failure path deletes the object. |
| 1379 | Inline TODO: "find out when it is add to map" — lifecycle explicitly unresolved by the author. |
| 1384–1386 | On success, `AddToMapWait` is called **only** if `isSpawnedByDefault()`; the non-default success branch is absent from the window. |
| 1391–1396 | Defensive range guard on `internal_event_id` vs `mGameEventPoolIds.size()`, logs and returns — present and correct for this index use. |
| 1398–1402 | Pool spawn loops follow the guard. |
| 1405–1409 | `AddEventSpawn` acquires `_eventSpawnsLock` before mutating the map. |
| 1411–1417 | `TakeEventSpawns` acquires the same lock; window truncates before the find-result handling/erase logic. |

## 2. Hypotheses (unverified — NOT established defects)

- **H1 — Object lifetime gap (lines 1384–1386):** if `LoadGameObjectFromDB` succeeds but `isSpawnedByDefault()` is false, no `delete` and no `AddToMapWait` appears in this window. If no other owner exists (not visible here), this is a leak. **Requires:** the missing else-branch or caller-side ownership outside lines 1373–1417.
- **H2 — Guard ordering (line 1391):** the range check executes *after* the preceding loops in the same function. If any earlier loop indexes by `internal_event_id` without its own guard, an OOB read precedes the log. **Requires:** lines <1373, not supplied.
- **H3 — Diagnostic format mismatch (line 1393):** `%u` for a signed `internal_event_id` can print negatives as large unsigned values. Cosmetic/logging defect class only.
- **H4 — Take/erase semantics (line 1417+):** truncation prevents confirming whether spawns are erased on take (double-take/duplication risk) or merely read. Unverifiable in-window.

**Actual in-window defect found:** none. The visible guard (1391–1396) and lock usage (1407, 1414) are present as written.

## 3. License metadata — uncertainty

- No license header, LICENSE file, or COPYING appears in this supplied window.
- Provenance pattern (TrinityCore-style APIs) is circumstantial only; fork naming does not establish GPL-3.0-or-later (or any) terms.
- **License metadata ≠ clearance.** No redistribution, incorporation, or derivative-use conclusion can be drawn from this window alone.

## 4. Compatibility gaps

- Fork-specific surface: `AddToMapWait`, `sPoolMgr->SpawnPool`, `IsStaticTransport`, `LoadGameObjectFromDB(itr, map, false)` signatures — upstream parity **unverified**; may not compile against stock TrinityCore/AzerothCore of any era.
- `ObjectGuidList` / `GameEventObjectGuidMap` / `_eventSpawnsLock` (std::mutex) types are not defined in-window.
- No test harness, CI config, or build manifest supplied → buildability unconfirmed.

## 5. Proposed isolated boundary tests (no native gameplay changes)

1. **Grid/instance matrix:** instanceable map × loaded/unloaded grid × valid/invalid DB row — assert no allocation survives without ownership (targets H1).
2. **Non-default spawn object:** DB row whose template is non-default-spawn — assert object is either added, deleted, or provably owned (targets H1).
3. **Pool-id boundaries:** `internal_event_id` = −1, 0, `size−1`, `size` — assert the guard returns before any pool iteration (targets H2).
4. **Concurrency:** N threads issuing `AddEventSpawn`/`TakeEventSpawns` on one `eventId` — assert each guid is taken exactly once, no data race under TSan (targets H4; requires lines >1417).
5. **Logging correctness:** negative id through the error path — assert no unsigned wrap in captured log (targets H3).

**Acceptance status:** native file/line citations provided; hypotheses labeled unverified; no gameplay change recommended without full integration evidence.