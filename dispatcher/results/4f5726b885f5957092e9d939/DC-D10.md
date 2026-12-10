# DC-D10 Atlas

Unverified candidate findings from limited excerpts.

# Report: `GameEventMgr::GameEventSpawn` — safety-contract review (A008/A012, standalone)

**Scope disclaimer:** Review is limited to the supplied excerpt (blob `9b19a73e…`, lines 1294–1344). No complete audit; no runtime execution, no recovery claims.

## 1. Ownership (A008 contract: native spawn owner)
- Spawn owner is confirmed as `GameEventMgr::GameEventSpawn` — `DemonCore-Legion/DemonCore/src/server/game/Events/GameEventMgr.cpp:1294`.
- The function both indexes the event's creature set (`:1308`) and drives grid registration (`:1319`) plus map insertion (`:1340`). No delegation of ownership to a scheduler/NPC module is present in the excerpt; any new schedules must not take this role.

## 2. Existing semantics observed
- **Indexing:** internal id derived from `mGameEvent.size() + event_id - 1` (`:1296`), bounds-checked against `mGameEventCreatureGuids` (`:1298–1303`), error log + early return.
- **Grid:** `sObjectMgr->AddCreatureToGrid(itr, data)` (`:1319`) is unconditional for non-pooled entries — grid membership is added even when the grid is not loaded.
- **Pool:** pooled entries are deferred into `NeedReSpawnPool` (`:1313–1316`) and skipped for direct spawn. The excerpt ends at `:1344` **without showing any consumer of `NeedReSpawnPool`** — pool re-spawn behavior is unevidenced here.
- **Map-thread:** construction happens on the world thread; `map->AddToMapWait(creature)` (`:1340`) defers insertion, per comment `:1335–1336`. Spawn only occurs when `!map->Instanceable() && map->IsGridLoaded(...)` (`:1331`).
- **Load:** `LoadCreatureFromDB(itr, map, false)` (`:1337`); failure path deletes the object (`:1338`).

## 3. Missing persistence evidence
- No DB write or state flag is present; `mGameEventCreatureGuids` and grid registration appear to be in-memory only.
- No evidence that a partially spawned event (early `continue` at `:1324`, `:1328`, or load failure at `:1338`) is recorded for later reconciliation.
- No evidence that event-active state survives reload/restart; persistence of "event spawned creature X" is not demonstrated.

## 4. Missing teardown evidence
- The counterpart (despawn/removal) is outside the excerpt; no evidence here of grid removal, `NeedReSpawnPool` draining, or deferred `AddToMapWait` cancellation if despawn races the deferred add.
- Race gap: `IsGridLoaded` (`:1331`) is checked before the deferred `AddToMapWait`; no evidence in the excerpt that the grid cannot unload in between.

## 5. Compatibility gaps
- `Instanceable()` guard (`:1331`) means event creatures on instanceable maps never spawn through this path — undocumented divergence.
- `entry->CanCreatedZone()` / `FindMap(mapid, zoneId)` vs `CreateBaseMap` (`:1326`) — zone-specific map lookup behavior not verifiable from the excerpt.
- License: **not supplied with the DATA**; file license and redistribution terms are unconfirmed — treat as license-uncertain pending the repository's LICENSE/header check.

## 6. Standalone tests (proposed, not implemented)
- **Cap (standalone):** event with N creature entries → assert spawn attempts ≤ N, and behavior at/below the configured cap is asserted independently of any scheduler.
- **Idempotent identity (standalone):** invoke `GameEventSpawn` twice for the same event → assert one logical instance per creature GUID. The excerpt shows no dedup guard between `:1308` and `:1340`; duplicate-GUID behavior is currently unevidenced.
- **Bounds:** out-of-range `event_id` exercises `:1298–1303`.
- **Deferred pool:** pooled entry exercises `:1313–1316` and asserts `NeedReSpawnPool` consumption (pending finding its definition site).
- **Loaded-grid gating:** unloaded grid → grid entry exists (`:1319`), no `Creature` allocated.