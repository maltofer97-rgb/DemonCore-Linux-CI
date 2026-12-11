# DC-D92 Atlas

Unverified candidate findings from limited excerpts.

# Reforged Nov-14 Demon Invasion SQL vs. Native GameEventMgr — Preliminary Read-Only Report

**Scope note:** This is a partial review of supplied excerpts only. Not a complete audit; not a complete entry inventory. Long SQL lines in source are clipped in the supplied data. No execution performed.

---

## 1. Artifacts Reviewed

| Artifact | Path / Ref | Lines cited |
|---|---|---|
| Native event spawn logic | `DemonCore-Legion/DemonCore/src/server/game/Events/GameEventMgr.cpp` @ `9b19a73e…` | 1294–1343 |
| Marker/condition hotfix | `Titans-Project/LegionCore-Reforged/sql/updates/hotfixes/2026_11_14_05_demon_invasion_map_conditions.sql` @ `575542f7…` | 1–35 |
| World update | `Titans-Project/LegionCore-Reforged/sql/updates/world/2026_11_14_10_demon_invasion.sql` @ `116c4369…` | 1–35 (clipped) |

Both SQL files are **pre-patch demon invasion** content, distinct from the four Broken Isles assault events. Entries labeled `(custom)` are treated as non-retail and not evidence of retail fidelity.

---

## 2. Exact Table / ID Collisions

### 2.1 Zone correction (Barrens)
- `world/…_10` line 4: updates `outdoorpvp_template` for `TypeId = 17`, `ScriptName = 'outdoorpvp_demon_invasion_kal'`, setting `ZoneList` to zones `16 17 440`.
- Comment at line 3 states zone 17 = Northern Barrens, zone 10 = Duskwood.
- **Collision risk:** This overwrites any existing `ZoneList` for `TypeId 17` unconditionally (no prior-value guard). Must verify no other `outdoorpvp_template` row shares `TypeId 17`, and that script `outdoorpvp_demon_invasion_kal` exists in this core.

### 2.2 Marker world states 19701–19706
- `world/…_10` lines 7–14: `DELETE` + `INSERT` into `worldstate_template` for `VariableID` 19701–19706 (`Type=1`, `Flags=65536`, `DefaultValue=0`).
- **Collision risk:** These IDs must be checked against retail-derived `worldstate_template` rows already present in the DB (pre-patch vs. Broken Isles assault worldstates). `DELETE … BETWEEN` will silently destroy pre-existing rows with those IDs.

### 2.3 Expression IDs 24590–24595
- `hotfix/…_05` lines 2–9: `DELETE`/`INSERT` `world_state_expression` IDs 24590–24595 (expressions encode world states `0x4C00`–`0x4C05` per the clipped strings).
- **Collision risk:** Same-range overwrite of any native expressions. Range adjacency to nearby expression IDs in the base hotfix set is unverified.

### 2.4 Player conditions 65001–65006
- `hotfix/…_05` lines 11–18: `DELETE`/`INSERT` `player_condition` 65001–65006, each bound to `WorldStateExpressionID` 24590–24595 respectively; `Flags=1`, `Min/MaxExpansionLevel=-1`.
- **Collision risk:** Range overwrite of native conditions; also cross-table dependency — if conditions survive but expressions are rolled back (or vice versa), dangling `WorldStateExpressionID` references result.

### 2.5 hotfix_data 9100205–9100216
- `hotfix/…_05` lines 20–33: 12 rows keyed to the expression/condition pairs above (`TableHash` values 492039028 and 3108775943).
- **Collision risk:** Fixed `Id` block may collide with other hotfixes; `Timestamp = 0` and hardcoded hashes should be checked against the client/hotfix schema this core expects.

### 2.6 Cache version bump — DO NOT ADOPT
- `hotfix/…_05` line 35: `UPDATE world_legion.version SET hotfix_cache_id = 571`.
- This mutates shared DB version state. It must not be adopted automatically; it can invalidate other teams' hotfix caches and is outside PR #9's stated scope.

### 2.7 Creature roles / custom table
- `world/…_10` lines 17–33: creates `demon_invasion_creature` (`entry` PK, `role` 1–5) and seeds entries 900001–900020 (lines clipped after line 35).
- **Collision risk:** Custom creature entries 900001+ must be verified as non-conflicting with retail `creature_template` ranges used by this core. The `DELETE … BETWEEN 900001 AND 900099` (line 24) implies a wider reserved block than what is shown — **the visible INSERT list is not a complete inventory** (clipped).

---

## 3. Duplication Risk vs. Native GameEventMgr

Native path (`GameEventMgr.cpp` 1294–1343):
- `GameEventSpawn` (1294) resolves an internal index from `mGameEvent.size() + event_id - 1` (1296), range-checks `mGameEventCreatureGuids` (1298–1303), then per-GUID loads `CreatureData` (1311), defers pooled spawns (1313–1317), adds to grid (1319), resolves map via `CanCreatedZone()`/`CreateBaseMap` (1322–1228), and spawns only on loaded non-instanceable grids, using `AddToMapWait` on the world thread (1331–1341).

**Findings:**
1. **Schedules:** The supplied SQL excerpts contain no `game_event` / `game_event_creature` / `game_event_pool` inserts in visible lines — but the world file is clipped at line 35, so **absence of schedule duplication cannot be confirmed**. A full-file read is required before merge.
2. **NPCs:** Creature content is routed through a custom `demon_invasion_creature` table plus (presumably) `creature`/`creature_template` rows not shown. Any GUIDs placed into `game_event_creature` would spawn natively via the path above; entries also referenced by the custom table risk **double ownership** (native event spawn + custom script spawn).
3. **Markers:** Worldstates 19701–19706 are set only via `worldstate_template` defaults (`DefaultValue=0`). Native game events can also drive worldstates; if any overlapping native event writes 19701–19706, marker state would be contended. Conditional linkage: markers are gated by `player_condition` 65001–65006 → `world_state_expression` 24590–24595 → states 19701–19706, so any native writer of those states bypasses the condition chain.
4. **Rewards:** No reward tables appear in the visible excerpt (file clipped). Reward duplication vs. native event reward tables is **unverified**.
5. **Threading note:** Lines 1335–1340 document that map insertion must occur via `AddToMapWait` on the world thread. Custom script spawning introduced by PR #9 must not bypass this with direct `map->AddToMap`.

---

## 4. License Uncertainty

- No `LICENSE` file, header, or SPDX marker appears in any supplied excerpt.
- Two distinct upstream trees are involved (`DemonCore-Legion/DemonCore` and `Titans-Project/LegionCore-Reforged`), plus Blizzard-derived DB/hotfix data (`worldstate_template`, `player_condition`, `hotfix_data`, `world_state_expression`).
- **Unresolved:** whether DemonCore and LegionCore-Reforged share a compatible license, whether the custom `demon_invasion_creature` table and 9000xx entries are original work, and what terms cover the extracted hotfix records. A `COPYING`/`LICENSE` check on both trees is required before adoption.

---

## 5. Compatibility Gaps

1. **Schema dependency:** Hotfix file writes `world_legion.version` (line 35) — assumes this exact schema name; incompatible with cores using a different version table.
2. **Column set:** `player_condition` insert (line 12) hardcodes a specific column list including `ChrSpecializationIndex/Role`, `PowerType` — column drift in the target core breaks the statement.
3. **`worldstate_template` columns** (line 8: `ConditionID`, `Flags`, `LinkedID`, `Comment`) — must exist in target.
4. **`outdoorpvp_template`** and script `outdoorpvp_demon_invasion_kal` — script registration not shown; if absent, the zone correction is inert or errors at load.
5. **Hotfix hashes:** `TableHash` values 492039028 / 3108775943 and `hotfix_cache_id = 571` are client-build-specific; wrong build = silent hotfix miss.
6. **Custom scaling / level data** referenced in file line 1 ("level scaling") appears only after the clipped region — non-retail, must not be adopted as retail-equivalent.
7. **Non-retail entries:** 900001–900020 and the role semantics (1–5) are custom; do not present as retail data.
8. **No Broken Isles assault overlap claimed:** none of the visible IDs intersect the four assault events, but the clipped remainder of the world file must still be checked for assault-related IDs.

---

## 6. Required Tests (not executed)

1. **Disposable DB replay:** apply base schema → run `2026_11_14_05` then `2026_11_14_10` → assert row counts for ranges 19701–19706, 24590–24595, 65001–65006, 9100205–9100216, and `demon_invasion_creature` 900001–900099.
2. **Pre-collision check:** snapshot rows occupying those ranges *before* replay; confirm none were native retail rows (the `DELETE` statements destroy them silently).
3. **Rollback:** reverse both scripts in the same disposable DB; assert byte-identical restoration of any pre-existing rows (requires capturing pre-state first — the scripts themselves cannot restore what they delete).
4. **Native lifecycle:** start/stop the corresponding `game_event` id(s) natively; confirm `GameEventSpawn`/`GameEventDespawn` do not double-spawn creature GUIDs also driven by custom scripts; confirm grid/cell cleanup on event end.
5. **Marker chain:** set worldstates 19701–19706 → verify map markers appear only when expression/condition chain resolves; verify `DefaultValue=0` hides markers when no event is active.
6. **Zone list:** load `TypeId 17` → verify zones 16/17/440 accepted, no Duskwood (10) leakage, no other `TypeId 17` consumer broken.
7. **No-op guard for cache:** confirm PR #9 does **not** carry line 35 (`hotfix_cache_id = 571`).
8. **Full-file diff:** obtain unclipped versions of both SQL files to rule out schedule/NPC/reward duplication beyond line 35.

---

## 7. Limitations

- Source excerpts are clipped; no claim of a complete entry inventory or a complete audit.
- No execution, no database access, no tool use.
- Native `GameEventMgr` behavior beyond lines 1294–1343 (event registration, worldstate sync, reward dispatch) was not supplied and is therefore unassessed.