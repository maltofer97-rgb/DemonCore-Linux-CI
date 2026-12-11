# DC-D11 Atlas

Unverified candidate findings from limited excerpts.

## Evidence Report: `CanBeActivate` (Legion world-quest activation gates)

**Source:** `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp`, blob `e3b70833795f68f556d42cb57f0f30cb6f491be2`, lines 3314–3368. Read-only review of the supplied excerpt only; **not a complete audit** (headers, callers, callers' data producers, and `A011` definitions are outside the supplied text).

### Native gates found (exact excerpt behavior)

1. **Null guard** — L3316–3317: `!qTemplate` → `false`.
2. **EventID gate** — L3322–3323: `if (questUpdate->EventID) return false;`
   This is the native EventID restriction: **any nonzero `EventID` unconditionally blocks activation**, before any QuestInfoID logic. No exemption path exists in this function.
3. **Shared world-state restriction (`VariableID == 12678`)** — L3325–3342:
   - Applies only when `questUpdate->VariableID == 12678` (L3328).
   - Iterates all live world quests in `_worldQuest` (L3331–3332).
   - Skips entries with `active.ResetTime <= now` (L3335–3336) — i.e., expired/overwritten entries do not block.
   - Returns `false` only if an active entry carries `state.first == 12678`, `state.second` truthy, and `state.second != questUpdate->Value` (L3338–3340).
   - Rationale in comment L3325–3327: single-zone visibility expression (Grey Shoals=1, Rockaway Coast=2, Vrekt=3); a second zone must not overwrite the still-active landing.
4. **Emissary peer-day cap** — L3344–3362: for `QUEST_INFO_EMISSARY_QUEST`, returns `false` if any active emissary WQ has `ResetTime >= now + WORLD_QUEST_2_DAY` (L3356–3359). `default:` (L3364–3365) adds nothing.
5. **Implicit shared-state restriction:** only `VariableID == 12678` is special-cased; every other `VariableID` passes with no cross-quest consistency check.

### A011 evaluation

- **`A011` does not appear anywhere in the supplied excerpt** (L3314–3368). It cannot be verified as present, absent from the function's callers, or wired to any gate.
- Evaluated strictly as a **standalone numeric stage predicate**: the excerpt contains no stage/phase counter, no comparison against a stage value, and no per-quest numeric allow/deny. The only numeric predicates are `EventID != 0` (L3322) and the `12678` state-value inequality (L3328, L3339).
- **No new gates were imposed on original quests:** `A011` was not introduced into `CanBeActivate`, no progression IDs were inferred or invented, and the Legion quests/branches in the excerpt were not altered. If `A011` is intended to gate something, it must be validated against data outside this excerpt.

### Required negative cases (tests)

| # | Case | Expected (per excerpt) |
|---|---|---|
| 1 | `qTemplate == nullptr` | `false` (L3316) |
| 2 | `EventID != 0` (any value) | `false` (L3322) |
| 3 | `EventID == 0`, `VariableID != 12678`, non-emissary | `true` (L3367) |
| 4 | `VariableID == 12678`, another active WQ holds `12678` = different nonzero value | `false` (L3339–3340) |
| 5 | `VariableID == 12678`, conflicting WQ has `ResetTime <= now` | `true` (conflict skipped, L3335) |
| 6 | `VariableID == 12678`, conflicting WQ state value is `0` | `true` (falsy `state.second`, L3339) |
| 7 | `VariableID == 12678`, matching value in active WQ | `true` (equality not a conflict) |
| 8 | Emissary quest, no peer emissary with `ResetTime >= now + WORLD_QUEST_2_DAY` | `true` |
| 9 | Emissary quest, peer emissary within 2-day window | `false` (L3358–3359) |
| 10 | `A011` as a numeric stage value | **Unspecified by this excerpt** — no code path consumes it; must not be assumed to gate anything |

### License uncertainty

- The excerpt contains **no license header, SPDX tag, or copyright notice**, and the blob hash cannot be resolved without tooling (not used here). Upstream lineage (e.g., TrinityCore-derived) is plausible from `TC_LOG_DEBUG` but **unconfirmed**; license terms for this file remain **uncertain** and must be verified before redistribution.

### Compatibility gaps

- **`A011` definition/consumers missing** — cannot confirm existence, type, or semantics.
- **`EventID` producer semantics unknown** — no evidence of what populates `questUpdate->EventID`; blanket rejection may be intentional or may silently disable event-tied Legion world quests.
- **API surface assumed:** `GameTime::GetGameTime()` (vs. older `sWorld->GetGameTime()`), `WorldQuest::ResetTime/State/QuestID`, `WorldQuestUpdate::{EventID,VariableID,Value,QuestID,quest}`, `Quest::IsEmissary()`, `QUEST_INFO_EMISSARY_QUEST`, `WORLD_QUEST_2_DAY` — none defined in the excerpt; type/format mismatches (e.g., `%u` vs. wider `ResetTime`) are unverified.
- **No `A011`/stage hook point** exists in this function; adding one would alter native Legion quest behavior, which is out of scope per the constraint.
- **Complexity:** nested `_worldQuest` scans per activation (L3331, L3348) — no index/caching shown; performance characteristics untested.
- **Debug log at L3320** repeats `QuestInfoID`/`QuestID` labels; arg/specifier count appears consistent but logging behavior was not exercised.

### Caveat

Findings derive solely from lines 3314–3368 of the named blob. Callers, `WorldQuestUpdate` construction, `A011` sources, and license files were not inspected; this is a scoped review, not a complete audit.