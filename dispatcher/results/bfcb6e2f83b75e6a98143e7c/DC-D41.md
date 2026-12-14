# DC-D41 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Report — Pinned Source Windows (Not a Complete Audit)

## 1. Scope & Inputs
- **Primary:** `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp` @ `e3b7083…94be2`, lines 1142–1186 (tail of `LoadQuests()` + head of `LoadQuestTemplateLocale()`).
- **Context only:** `buildthehomelab/wow-mod-holiday-control/README.md` @ `cd75b209…5de94`, lines 1–80.
- **Constraints honored:** no code reproduced, no commands, no retail-behavior inference, no native gameplay changes proposed.

## 2. Window Evidence (native lines)
| Lines | Observation |
|---|---|
| 1142 | `prevQuests` sign-encoded `push_back` using `qinfo->NextQuestID < 0 ? -int32(...) : int32(...)` — the guard for `NextQuestID`/existence sits **before** line 1142 and is outside this window. |
| 1145–1146 | `ExclusiveGroup` → `mExclusiveQuestGroups` insert. |
| 1148–1149 | `LimitTime` → `QUEST_SPECIAL_FLAGS_TIMED`. |
| 1152–1166 | Full spell-store scan for `SPELL_EFFECT_QUEST_COMPLETE`; `MiscValue` → `GetQuestTemplate(questID)` with null-quest `continue` (1165–1166). |
| 1168–1173 | If quest lacks `QUEST_SPECIAL_FLAGS_EXPLORATION_OR_EVENT`: logs error at `1170`, then **`const_cast` in-memory mutation at 1171**; persistence `UPDATE` is **commented out at 1172**. |
| 1177 | Load summary log with `(unsigned long)`/`%lu`. |
| 1180–1186 | `LoadQuestTemplateLocale()` clears `_questTemplateLocaleStore` then issues `WorldDatabase.Query` (query truncated at window edge). |

## 3. Specific Reproducible Safety Hypothesis (unverified, testable)
**H1 — Non-persistent self-heal with recurring integrity log:** because 1171 patches only process memory and 1172 is disabled, any quest whose DB `SpecialFlags` lacks bit 2 will (a) re-emit the 1170 error on every store load and (b) diverge from DB-persisted state for any later reader that re-hydrates from `quest_template_addon`.
- **Status: hypothesis, not a defect.** The window proves the mutation is non-persistent; it does *not* prove any downstream reader observes stale/incorrect flags, nor that a reload path exists.
- **H2 (secondary):** 1170 uses category `sql.sql` for a data-integrity warning during a `server.loading` phase — if default logging filters that category, the self-heal becomes silent. Unverified (config not in window).
- **H3 (secondary):** if any reload path runs 1168–1173 while world threads read `Quest` objects, the `const_cast` write is a potential data race. Unverified (no reload/locking evidence in window).
- **H4 (ordering):** the flag write occurs near the end of `LoadQuests()`; whether any earlier pass or other subsystem consumed the flag before 1171 is outside the window — unverified.

## 4. Donor README as Context Only
Lines 3–4 (AzerothCore WotLK 3.3.5a config module), 21–25 (scheduler consults scripts before event run; config overrides GM `.event start/stop`), 27–29 (world-state events not schedulable).
- **Compatibility gap:** README targets **AzerothCore 3.3.5a**; source is a **Legion-era (7.x) DemonCore** store. Different cores/branches; the supplied QuestData window contains **no holiday/event scheduler, config-reload, or script-hook code**, so **no functional linkage** can be established from these windows. No code shared or copied.

## 5. License Uncertainty
Neither supplied window contains license headers, SPDX tags, or a LICENSE file reference. **License metadata (absent here) would not constitute clearance** anyway. Redistribution/reuse status of both trees is **unknown** from this evidence.

## 6. Isolated Boundary Tests (proposed; no native changes)
1. **Self-heal divergence:** seed a quest missing `EXPLORATION_OR_EVENT` + a spell with `SPELL_EFFECT_QUEST_COMPLETE` → assert in-memory flag set (1171), assert DB row unchanged (1172 inert), rebuild store → assert 1170 re-emitted.
2. **Null/absent quest:** `questID = 0` and unknown `questID` → assert `continue` path (1165–1166), no flag write, no crash.
3. **Non-matching effects:** effects other than `SPELL_EFFECT_QUEST_COMPLETE` and empty effect slots → assert skipped (1160–1161).
4. **Flag already present:** quest already flagged → assert no log, no write.
5. **Sign encoding (1142):** `NextQuestID` negative/zero/positive with the pre-window guard satisfied → assert `prevQuests` sign convention; **requires reading lines <1142 first**.
6. **Log visibility (H2):** run load with default logging config → assert whether 1170 is visible.
7. **Concurrency (H3):** if a reload entry point is later located, run under TSAN while readers access the same `Quest` objects.
8. **Portability (1177):** `%lu` + `unsigned long` cast on LLP64 targets → count truncation only if `>2^32` entries (cosmetic, theoretical).

## 7. Explicit Non-Claims
No complete audit; no confirmed defects; no retail or AzerothCore behavior inferred; no gameplay-affecting change recommended without full integration evidence (reload paths, flag consumers, and DB round-trip must be located first).