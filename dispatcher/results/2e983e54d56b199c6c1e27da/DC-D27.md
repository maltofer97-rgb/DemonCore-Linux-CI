# DC-D27 Atlas

Unverified candidate findings from limited excerpts.

# Read-only audit report — pinned source windows (not a complete audit)

## Scope & evidence base
- **Native A:** `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp` @ `e3b7083…`, lines 916–960 (validation switch inside `LoadQuests()` objective loop).
- **Context only:** `buildthehomelab/wow-mod-era-events/README.md` @ `98e4d79…`, lines 1–80. Donor docs describe a **different core and branch** (see compatibility gaps).

---

## 1. Specific reproducible safety hypotheses (unverified — none confirmed as defects)

**H1 — Validation side effect precedes reference check (AREATRIGGER).**
At lines 935–936 the quest's special flag is set via `const_cast` *before* the ObjectID is validated (937–940). A row with a nonexistent areatrigger ID still receives `QUEST_SPECIAL_FLAGS_EXPLORATION_OR_EVENT`; only the log (940) reflects the bad data. Reproducible hypothesis: **invalid areatrigger objective ⇒ quest classified as exploration/event quest anyway.** Status: unverified; downstream effect of that flag is outside this window.

**H2 — Silent `continue` on missing creature (PET_TRAINER_DEFEAT).**
Lines 953–956: missing creature template causes `continue`, not a log + `break`. Every other missing-reference branch logs (921, 930, 940, 948). Also `continue` skips whatever remains of the loop body after the switch — content unknown from lines 916–960 alone. Hypothesis: **asymmetric failure handling and possible skipped per-objective work.** Unverified.

**H3 — Unvalidated objective types accept any data.**
`QUEST_OBJECTIVE_MONEY` / battle-pet types (942–945) and `QUEST_OBJECTIVE_TASK_IN_ZONE` (950–952) perform no ObjectID/Amount checks; `TASK_IN_ZONE` sets `QUEST_SPECIAL_FLAGS_AUTO_REWARD` unconditionally from raw row data. Hypothesis: **bogus TASK_IN_ZONE row forces auto-reward without any referential gate.** Unverified (no defect claim).

**H4 — Remediation deliberately disabled.**
DB `delete` statements are commented out at lines 922 and 931. Effect: invalid rows persist and re-log every startup. Observation, not a runtime defect.

**H5 (minor) — Log channel / format.**
Validation failures log under `sql.sql` (921, 925, 930, 940, 948, 958) rather than a loader channel; line 940 prints `ObjectID` with `%d` while 947 uses `%u` — signedness/telemetry mismatch hypothesis only; actual type of `ObjectID` not visible in this window.

---

## 2. License metadata / clearance
- Neither supplied window contains a license header, COPYING file, or license section (README lines 1–80 end at requirements; no license block).
- **No license clearance can be asserted.** Absence of a license notice is *not* permission; license metadata elsewhere (not supplied here) would still not constitute clearance. Treat both trees as unlicensed-for-use pending separate review of their full repo license files.

---

## 3. Compatibility gaps
- **Core/branch mismatch:** DemonCore is a **Legion** core (`QuestData.cpp` with `QUEST_OBJECTIVE_TASK_IN_ZONE`, `PET_TRAINER_DEFEAT`, `COMPLETE_CRITERIA_TREE`); donor README documents **AzerothCore WotLK 3.3.5a (12340)** (README L3, L76). Objective enums and validation paths are not interchangeable — donor behavior cannot validate DemonCore lines 916–960.
- **Dependency mismatch:** donor module requires `mod-individual-progression` with `IndividualProgression.Enable = 1` (README L77–80) — irrelevant to and absent from the DemonCore window.
- **Behavioral context (not code evidence):** README describes phase-gated events, `EraEvents.MinRealPlayers` gating, and a realm-wide AQ war (L18–34, L36–60). None of this is implemented or referenced in the audited native window; no inference about retail or donor runtime behavior is made.

---

## 4. Proposed isolated boundary tests (synthetic DB fixtures only; no gameplay changes)
| # | Fixture | Assert |
|---|---|---|
| T1 | Currency objective: nonexistent `ObjectID`; then `Amount` = 0 and −1 | Error logged at 921/925; no DB write (922 commented) |
| T2 | `LEARN_SPELL` with nonexistent spell | Log at 930; no delete executed |
| T3 | `AREATRIGGER`: valid ID; nonexistent ID; `ObjectID = -1`; `ObjectID = 0` | Flag set at 936 in all cases (tests H1); store entry added only for valid (938); log only for nonzero-bad (940) |
| T4 | `TASK_IN_ZONE` with junk `ObjectID` | `AUTO_REWARD` still set (tests H3) |
| T5 | `PET_TRAINER_DEFEAT` with missing creature template vs. valid | Missing ⇒ `continue` path (tests H2): verify no log emitted and any post-switch loop work is/isn't skipped |
| T6 | Unknown objective `Type` | Log at 958; loader continues |
| T7 | Log-sink test | Errors appear under `sql.sql` channel (H5) |

All results above are **hypotheses pending test evidence**. No native gameplay or loader behavior should be altered without full integration evidence covering quest load, completion, and reward paths beyond this window.