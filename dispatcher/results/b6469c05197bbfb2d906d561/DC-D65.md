# DC-D65 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Audit Report — GameEventMgr.cpp (partial window)

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Events/GameEventMgr.cpp` @ blob `9b19a73e8ffc02bdf5f77e0c8f75425623ce5459`, lines 204–248 only. This is not a complete audit; the function containing lines 204–238 is not fully shown (its signature and the preceding `if` branch are outside the window), and `LoadFromDB` is truncated at line 248.

## Evidence (native, in-window)

1. **World-event stop path (L205–227):** When `serverwide_evt` is set and `overwrite || data.state != GAMEEVENT_WORLD_FINISHED`, the code resets `data.nextstart`/`data.state` (L211–212), clears per-condition `done` flags (L213–214), then deletes saved event/condition rows via prepared statements inside a `CharacterDatabaseTransaction` (L216–225).
2. **Hardcoded event-308 branch (L229–237):** If `event_id == 308`, the function performs two direct `WorldDatabase.PExecute` UPDATEs against `game_event`, rewriting `end_time` for entries 309–312 and `start_time` for 308 to dates derived from `localtime` of current game time plus one year (L231–236). This branch executes *unconditionally* with respect to the `overwrite`/`GAMEEVENT_WORLD_FINISHED` guard above — it sits after the `else if (serverwide_evt)` block closes at L227.
3. **`localtime` usage (L231–232):** `time_t` from `GameTime::GetGameTime()` passed to `localtime` — no explicit timezone handling visible in-window; behavior depends on host/local settings (unverified which timezone semantics the server expects).
4. **`LoadFromDB` start (L240–248):** Reads `game_event` with `UNIX_TIMESTAMP(start_time/end_time)` and `world_event` column (L245); empty result clears `mGameEvent` (L246–248). No further evidence in-window.

## Specific reproducible safety hypotheses (unverified, not defects)

- **H1 — Guard bypass on stop path:** A call that stops event 308 while `data.state == GAMEEVENT_WORLD_FINISHED` and `overwrite == false` will skip the DB-save cleanup (L208–226) yet still trigger the L229–237 world-DB date rewrites, producing state divergence between character-side save rows and world-side `game_event` schedule. *Requires confirming call sites and the missing first branch — not established from this window.*
- **H2 — Unconditional schedule mutation:** Any code path reaching line 229 mutates `game_event` rows 308–312 regardless of whether the event was actually stopped, reset, or even started by this invocation. Whether that is intended micro-holiday bookkeeping or an ordering bug cannot be determined without surrounding control flow.
- **H3 — Timezone/year rollover edge:** Near year boundary or with non-UTC host TZ, `localtime`-derived `new_year` may produce start/end dates that are inverted or out of expected window for entries 309–312 (L233–236).

## License uncertainty

- No license header or `LICENSE`/`COPYING` metadata appears in the supplied window. "DemonCore" / Legion-era emulator lineage is typically GPL-2.0-family, but **license metadata is not clearance** and is unverified here. Derivative use requires independent verification of the upstream license at the pinned blob and of any donor README (none supplied in this data).

## Compatibility gaps

- Missing: function signature and preceding `if` branch (before L204) — cannot confirm which path leads into L205.
- Missing: `GAMEEVENT_WORLD_FINISHED`/`GAMEEVENT_WORLD_INACTIVE` enum definitions, `CHAR_DEL_*` prepared-statement definitions, and the `conditions` container type.
- Missing: rest of `LoadFromDB` (L248 truncated) — column/parse compatibility with the `game_event` schema is unverified.
- SQL string building at L235–236 uses formatted literals (not bound parameters) — schema/column-name compatibility with the pinned DB dump is untested.

## Proposed isolated boundary tests (no native gameplay changes)

1. **T1 (guard boundary):** In an isolated test harness, invoke the stop routine for event 308 with state ∈ {INACTIVE, WORLD_FINISHED} × overwrite ∈ {false, true}; assert whether character-save rows are deleted and whether L235–236 execute in each combination (verifies H1/H2).
2. **T2 (transaction atomicity):** Force a failure on the second prepared statement (L221–223) in a test DB and assert rollback leaves both save rows intact (L216–225).
3. **T3 (date derivation):** Feed fixed `GameTime` values at year boundary and with TZ set to UTC vs. a non-UTC zone; assert the resulting `new_year` and that computed start (L236) precedes computed end (L235) for 309–312 (verifies H3).
4. **T4 (non-308 path):** Invoke with `event_id != 308` and assert no `WorldDatabase` writes occur (regression for the hardcoded branch).

**Status:** All three hypotheses are unverified; no actual defect is established from this window alone. No native gameplay changes are proposed without full integration evidence.