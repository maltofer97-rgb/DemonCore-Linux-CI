# DC-D88 Atlas

Unverified candidate findings from limited excerpts.

# Living-World Read-Only Audit — `GameEventMgr.cpp` (window 1773–1817)

**Scope:** Single pinned blob window only. Not a complete audit; no claim of full coverage of `GameEventMgr`, its callers, DB schema, or headers.

## 1. Evidence (native path/lines)

**Path:** `DemonCore-Legion/DemonCore/src/server/game/Events/GameEventMgr.cpp` @ `9b19a73e8ffc02bdf5f77e0c8f75425623ce5459`

- **L1773–1780** — Sets `mGameEvent[event_id].state = GAMEEVENT_WORLD_NEXTPHASE`; if `nextstart` is unset, computes `currenttime + length * 60` using `GameTime::GetGameTime()` (L1777–1778).
- **L1783–1797** — `SaveWorldEventStateToDB`: opens a character-DB transaction, appends `CHAR_DEL_GAME_EVENT_SAVE` keyed by `event_id` (L1787–1789), then `CHAR_INS_GAME_EVENT_SAVE` binding `state` as `uint8` (L1793) and `nextstart` explicitly cast to `uint32` (L1794), then commits (L1796).
- **L1799–1808** — `SendWorldStateUpdate`: iterates `mGameEvent[event_id].conditions` and calls `player->SendUpdateWorldState(...)` at L1804 and L1806 with no visible null check on `player`.
- **L1810–1817** — `AddActiveEvent` / `RemoveActiveEvent` insert/erase `event_id` in `m_ActiveEvents`.

## 2. Unverified hypotheses (NOT defects)

These require headers, call sites, or schema not in the window:

| ID | Hypothesis | Basis | Why unverified |
|---|---|---|---|
| H1 | `length * 60` may overflow or the `nextstart` arithmetic may wrap for large `length` | L1778 | `length` type not visible; no saturating check in window |
| H2 | `mGameEvent[event_id]` (L1793–1794, L1801) may be unchecked; if `operator[]` on a map, an out-of-range id could default-insert and persist a wrong `state` | L1793, L1794, L1801 | Container type and upstream bounds validation not visible |
| H3 | `uint32(nextstart)` truncates 64-bit `time_t` (Y2038-class narrowing) | L1794 | Storage intent (epoch vs. sentinel 0) not visible |
| H4 | `SendWorldStateUpdate` may dereference a null `Player*` | L1804, L1806 | Caller null-guarantees not visible |
| H5 | `m_ActiveEvents` mutation (L1812, L1817) may race if called from async/map-update threads | L1810–1817 | No locking in window; caller threading not visible |
| H6 | Delete-then-insert (L1787–1795) may drop unrelated columns if the save table is wider than the two bound fields | L1787–1795 | Table DDL not visible |

**No actual defect is asserted.** Each item above is a testable hypothesis only.

## 3. License metadata — uncertainty

No license header, SPDX tag, or NOTICE appears in the supplied window. License metadata (if present elsewhere) is **not clearance**. Provenance of this fork lineage and any upstream grant are **unresolved**; do not treat as licensed for redistribution based on this window alone.

## 4. Compatibility gaps

- **Core vintage:** Legion-era idioms — `GameTime::GetGameTime()`, `GameEventConditionMap` with legacy `const_iterator` style, `CharacterDatabasePreparedStatement` binding indices. Porting to newer/other cores (master, 3.3.5) risks API drift in time source, statement enums (`CHAR_DEL/INS_GAME_EVENT_SAVE`), and container types.
- **Width assumptions:** `uint16 event_id` (L1783, L1788, L1792, L1799, L1810) constrains event id space; any donor using wider ids will silently narrow.
- **State width:** `state` bound as `uint8` (L1793) — multi-phase constants beyond 255 would not round-trip.

## 5. Proposed isolated boundary tests (no native gameplay changes)

1. **Id-boundary save:** drive `SaveWorldEventStateToDB` with id `0`, max `uint16`, and one id beyond loaded range; assert row count and persisted `state`/`nextstart` (targets H2).
2. **Length overflow:** evaluate the L1778 expression at `length` extremes; assert no wrap and monotonic `nextstart` (targets H1).
3. **Epoch truncation:** set `nextstart` past 2038 and near `uint32` max; assert round-trip fidelity of L1794 (targets H3).
4. **Null player:** call `SendWorldStateUpdate` with null `player` under a test harness; assert defined behavior (targets H4).
5. **Concurrency:** hammer `AddActiveEvent`/`RemoveActiveEvent` from two threads under TSAN; assert set consistency (targets H5).
6. **Save completeness:** round-trip a pre-existing save row; assert unrelated columns survive the delete/insert (targets H6).

**Acceptance status:** Hypotheses and evidence cited from native lines only; no code reproduced; no retail behavior inferred; no gameplay changes proposed without full integration evidence.