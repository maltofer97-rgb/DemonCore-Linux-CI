# DC-D26 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Audit Report — Pinned Window Only

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp` @ `e3b70833795f68f556d42cb57f0f30cb6f491be2`, lines 916–960.
**Not a complete audit.** No other files, headers, callers, or donor repository were inspected. No donor README was supplied with this window, so no donor comparison is possible.

## 1. Evidence-Based Observations (cited)

| # | Lines | Observation | Status |
|---|-------|-------------|--------|
| 1 | 934–936 vs 950–951 | `AREATRIGGER` guards with `HasSpecialFlag` + `const_cast` + `SetSpecialFlag`; `TASK_IN_ZONE` performs a raw `SpecialFlags |= ...` with no guard and no `SetSpecialFlag`. | **Actual divergence in source text.** Whether it is a *defect* is unverified — depends on `SetSpecialFlag` semantics (not in window). |
| 2 | 936 vs 951 | Line 936 uses `const_cast<Quest*>`, line 951 mutates `qinfo->SpecialFlags` directly. If line 951 compiles, `qinfo` is non-const, making the line-936 `const_cast` redundant legacy code. | **Unverified hypothesis** (requires header/type check). |
| 3 | 924–925 | Currency amount `<= 0` is logged but the objective is still accepted; no fail-closed path. Same pattern at 919–923 and 928–932. | **Actual behavior in window** (log-only validation). Severity unknown without downstream consumers. |
| 4 | 922, 931 | DB `delete` repair statements are commented out — dirty data is detected but not remediated at load. | **Actual**. Provenance/intent unknown. |
| 5 | 953–955 | `PET_TRAINER_DEFEAT` uses `continue` on missing creature template, skipping any remaining per-objective code after the `switch`; every other branch uses `break` and logs. | **Actual control-flow asymmetry.** Whether post-`switch` code exists beyond line 960 is outside the window — **unverified impact**. |
| 6 | 939–940 | `obj.ObjectID != -1` and `%d` format for `ObjectID`; if `ObjectID` is unsigned, the `-1` comparison converts and the `%d` is a format mismatch. | **Unverified hypothesis** — requires the objective struct definition (not in window). |
| 7 | 957–958 | Unknown objective types reach `default` and log only; the objective is not rejected. | **Actual.** |
| 8 | 942–945 | `MONEY`, `DEFEATBATTLEPET`, `PET_BATTLE_VICTORIES` validate nothing at load. | **Actual absence of validation**; may be intentional if validated elsewhere. |

**Strongest reproducible safety hypothesis:** *a quest objective row with an invalid creature template (`PET_TRAINER_DEFEAT`) silently skips remaining validation for that objective via `continue` (lines 953–955), producing narrower load-time diagnostics than equivalent rows of other types — and, if any post-`switch` normalization exists past line 960, it is silently bypassed.* This is a **hypothesis**, not a confirmed defect.

## 2. License / Provenance Uncertainty

- The supplied window contains **no license header, SPDX tag, or copyright notice**. No license file was provided.
- **License metadata is not clearance.** Even if the repository declares a license elsewhere, this window's provenance (origin of the commented DB statements at 922/931, and whether `TASK_IN_ZONE` / `PET_TRAINER_DEFEAT` / `COMPLETE_CRITERIA_TREE` branches derive from upstream AzerothCore/TrinityCore or are fork-authored) is **unestablished**.
- No donor README was present; donor comparison is therefore **not performed**.

## 3. Compatibility Gaps

- **Enum coverage:** `QUEST_OBJECTIVE_COMPLETE_CRITERIA_TREE` (946), `TASK_IN_ZONE` (950), `PET_TRAINER_DEFEAT` (953) appear fork-specific relative to classic TrinityCore objective sets — **unverified**, requires the enum definition.
- **Store coupling:** relies on `sCurrencyTypesStore`, `sAreaTriggerStore`, `sAreaTriggerDataStore`, `sCriteriaTreeStore`, `sObjectMgr`, `sSpellMgr` — existence of the last two in this Legion fork is assumed but not seen here.
- **API shape:** `SetSpecialFlag` / `HasSpecialFlag` / `HasSpecialFlag(QUEST_SPECIAL_FLAGS_EXPLORATION_OR_EVENT)` must exist on `Quest`; line 951 bypassing them suggests an API-consistency gap.
- **Behavioral compatibility with retail is out of scope and not inferred.**

## 4. Proposed Isolated Boundary Tests (no native gameplay changes)

Run only in a test harness against the load path; do not modify native code without full integration evidence.

1. **Currency boundary:** objective of each of types 916–918 with (a) unknown `ObjectID`, (b) `Amount = 0`, (c) `Amount = -1`. Expect log at 921/925; verify objective still loads (log-only contract).
2. **Areatrigger sentinel:** `ObjectID = -1` → no error (line 939); `ObjectID` = large unsigned value → check line 940 `%d` formatting and `-1` comparison for mismatch/UB (observation #6).
3. **Flag idempotence (observation #1):** load `AREATRIGGER` then `TASK_IN_ZONE` objectives in one quest; assert `SpecialFlags` equals `EXPLORATION_OR_EVENT | AUTO_REWARD` regardless of order, and that `SetSpecialFlag` and raw `|=` produce identical results.
4. **`continue` skip test (observation #5):** `PET_TRAINER_DEFEAT` with a non-existent creature template; instrument/assert whether any post-`switch` per-objective processing is skipped and whether an error is logged (none is logged today).
5. **Unknown type:** objective with `Type = 255` → assert log at 958 and load outcome.
6. **No-op types:** `MONEY` / pet-battle objectives with garbage `ObjectID` and `Amount = 0` → assert they load silently (documents observation #8 as intended-or-not).

## 5. Verdict

No confirmed safety defect is assertable from this window alone. Items 1, 4, and 8 are **documented behavioral divergences in the source text**; the remaining items are **unverified hypotheses** requiring headers, the enum definitions, `SetSpecialFlag`'s implementation, and code past line 960. Native gameplay changes are **not recommended** absent full integration evidence.