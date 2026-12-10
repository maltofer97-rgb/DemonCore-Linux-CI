# DC-D11 Atlas

Unverified candidate findings from limited excerpts.

# Audit report — mod-individual-progression (partial, read-only)

**Scope actually examined:** one truncated blob, `src/IndividualProgression.cpp` @ `865560587f0ebb202c4d73852f68358a3f398aeb`, lines 1–100 (file ends mid-statement at L100). Nothing else was supplied. This is **not a complete audit**.

## 1. Acceptance status

| Criterion | Status | Evidence |
|---|---|---|
| Legion 7.3.5 IDs verified | **Not evidenced** | No ID table, enum values, or DB2/SQL dump in blob. Quest IDs are computed at L23, L62, L86, L93 as base `66000 + index`. `66000+` lies outside the Legion 7.3.5 retail quest-ID space, so these are custom IDs requiring an injected quest definition (SQL not supplied). `PROGRESSION_MOLTEN_CORE` / `PROGRESSION_WOTLK_TIER_5` values come from `IndividualProgression.h` — **not supplied**. |
| Migration reversible | **Not evidenced** | No migration SQL in blob. In-code, `UpdateProgressionState` (L49–73) is forward-only grant/reward; only `ForceUpdateProgressionState` (L75–101) removes and re-grants (L84–89, L91+), which is a resync, not a migration down-path. |

## 2. License uncertainty

- L1–3: header declares **AGPLv3**, copyright `2016+ AzerothCore`, pointing at `azerothcore-wotlk/blob/master/LICENSE-AGPL3`.
- Uncertainties: (a) the fork's own `LICENSE` file was not supplied; (b) upstream module licensing has historically varied between GPL/AGPL across AzerothCore releases — only the header claim is verifiable here; (c) no third-party notices present in this file. Treat as **claimed but unverified**.

## 3. Compatibility gaps (vs. stated Legion 7.3.5 target)

- L2 + L6–7 target **AzerothCore WotLK 3.3.5**: `#include "naxxramas_40.h"`, `ReputationMgr.h`, `sObjectMgr`, `QUEST_STATUS_REWARDED`, `Player::AddQuest(quest, nullptr)`, `RemoveRewardedQuest`, `GetQuestStatus`. Legion 7.3.5 cores differ in these APIs/signatures (`ObjectMgr::GetQuestTemplate`, quest reward flow, `WorldSession` plumbing).
- L38 and L46 call through the `sIndividualProgression` singleton macro from inside member functions rather than `this` — depends on a macro defined in the missing header.
- Member state `enabled`, `progressionLimit` (L32, L35, L51, L54) and the progression enum are undefined in this blob; header drift cannot be checked.
- Magic offset `66000` duplicated at L23/L62/L86/L93 with no single source of truth — a rename/rebase of ID base silently desynchronizes four sites.

## 4. Content-gate / logic findings (line-cited)

1. **Gate bypass:** `ForceUpdateProgressionState` (L75–101) ignores both `enabled` and `progressionLimit` checks that `hasPassedProgression` (L32–36) and `UpdateProgressionState` (L51–55) enforce.
2. **Inconsistent gate:** `isBeforeProgression` (L41–47) does not test `enabled`, unlike `hasPassedProgression`.
3. **Non-contiguous state accepted:** `GetPlayerProgressionFromQuests` (L20–27) returns the highest rewarded index without requiring all lower indices rewarded.
4. **Off-by-one:** `UpdateProgressionState` loop starts at `currentState` (L60), re-processing the already-satisfied step instead of `currentState + 1`.
5. **Silent gap:** missing quest template → `continue` (L65–66, L96–97) leaves holes with no warning; combined with #3, state can be misreported.
6. **Unchecked bounds:** `i <= PROGRESSION_WOTLK_TIER_5` (L21, L84, L91) assumes a contiguous, ascending enum; `uint8` arithmetic at L23/L62/L86/L93.
7. **Truncation:** file cut at L100 (`player->CompleteQuest(...)`), so the second loop's reward/cleanup path is unverifiable.

## 5. Tests

**None supplied.** Recommended before acceptance:
- Resolve every `66000+i` ID against Legion 7.3.5 quest data (existence, quest type, level, reward wiring); assert enum contiguity.
- Round-trip test: apply `ForceUpdateProgressionState` to N, then to a lower value, assert quest log/DB equals baseline (reversibility).
- Gate tests: `enabled=false`, `progressionLimit` below requested state, `ForceUpdate` bypass behavior (expected vs. desired).
- Missing-template and non-contiguous-quest-log tests; idempotency of repeated `UpdateProgressionState`.
- Up/down migration SQL verification against a 7.3.5 schema.

## 6. Unresolved / needs input

`IndividualProgression.h`, the SQL/quest-definition files, repository `LICENSE`, full length of this file, and the test directory were not provided; the 7.3.5 ID claim and migration reversibility both hinge on them.