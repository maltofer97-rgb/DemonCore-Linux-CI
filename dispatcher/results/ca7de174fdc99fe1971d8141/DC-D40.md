# DC-D40 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Safety Audit — `QuestData.cpp` (Pinned Window)

**Scope:** DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp @ `e3b70833795f68f556d42cb57f0f30cb6f491be2`, lines 1142–1186 only.
**Not a complete audit.** No donor/README context was supplied in the DATA window, so no comparison was performed. No code is reproduced here.

---

## 1. Native Evidence (cited)

| Lines | Observed behavior |
|---|---|
| 1145–1146 | `ExclusiveGroup` populates `mExclusiveQuestGroups` keyed by group → quest ID. |
| 1148–1149 | `LimitTime` sets `QUEST_SPECIAL_FLAGS_TIMED` in-memory. |
| 1152–1160 | Full scan of spell store for `SPELL_EFFECT_QUEST_COMPLETE`. |
| 1163–1166 | Resolves `MiscValue` as quest ID; missing quest → silent `continue`. |
| 1168–1173 | If quest lacks `QUEST_SPECIAL_FLAGS_EXPLORATION_OR_EVENT`: logs an **error**, then mutates the quest in memory via `const_cast` to add the flag (line 1171). |
| 1172 | The DB-persisting `UPDATE` statement is **commented out** — the fix is runtime-only. |
| 1177 | Loads summary log; function ends 1178. |
| 1180–1186 | `LoadQuestTemplateLocale()` begins; SQL query is truncated in the supplied window (line 1186 cuts mid-statement). |

## 2. Specific Reproducible Safety Hypothesis

**H (unverified):** A quest referenced by `SPELL_EFFECT_QUEST_COMPLETE` without `QUEST_SPECIAL_FLAGS_EXPLORATION_OR_EVENT` is silently coerced at load time (line 1171) and never persisted (line 1172 commented). Consequences to test:
- **H1 — State divergence:** runtime flag ≠ DB value; any other consumer reading the DB directly (e.g., a re-load path or external tool) sees different data than the running server.
- **H2 — `const_cast` aliasing:** mutating a `Quest const*` obtained from the store relies on the pointed-to object being logically non-const; if any copy/const snapshot exists elsewhere, behavior is undefined or inconsistent.
- **H3 — Error-level log on a non-fatal path:** severity mismatch may mask genuinely broken data in operators' logs.
- **H4 (line 1142):** signed `NextQuestID` encoding (`-int32(...)`) assumes negative IDs never collide with real quest IDs; a collision would corrupt `prevQuests` linkage. Unverified.

**Status:** These are **hypotheses**, not confirmed defects. Nothing in the window demonstrates player-visible harm.

## 3. Compatibility Gaps

- Window truncates at line 1186 mid-SQL; the locale query's column list and any parameter binding cannot be verified → **injection/encoding risk unassessed**.
- `MAX_SPELL_EFFECTS`, `MiscValue` signedness, and `GetQuestTemplate` bounds behavior are outside the window.
- `mExclusiveQuestGroups` insertion (1146) has no duplicate-key handling visible → multi-quest same-group semantics unverified.
- `const_cast` at 1171 assumes single ownership; aliasing guarantees not in window.

## 4. License Uncertainty

No license header, NOTICE, or donor README appears in the supplied lines. **License metadata is not clearance.** Provenance of this file (AzerothCore/TrinityCore-derived lineage typical of such trees) is unverified here; treat redistribution rights as **unresolved** pending full-file and repository-level license review.

## 5. Proposed Isolated Boundary Tests (no gameplay changes)

| Test | Boundary | Expected observation |
|---|---|---|
| T1 | Quest with `SPELL_EFFECT_QUEST_COMPLETE`, flag absent | Runtime flag set (1171); DB row unchanged (1172 commented) → confirms H1 divergence. |
| T2 | Same quest, call `LoadQuests()` twice in isolation | Deterministic re-application; no double-flag or crash → probes H2. |
| T3 | Spell with `MiscValue` = 0 / out-of-range / nonexistent quest ID | Silent `continue` at 1165–1166; confirm no OOB in `GetQuestTemplate`. |
| T4 | Two quests, same `ExclusiveGroup` | Verify `mExclusiveQuestGroups` multimap/most-recent-wins semantics. |
| T5 | `NextQuestID` negative and `-ID` colliding with an existing quest ID | Check `prevQuests` linkage integrity (H4). |
| T6 | Locale query (line 1186+) once full text is available | Verify column binding and locale-code validation. |

## 6. Recommendation

No native gameplay or data changes are warranted from this window alone. T1 and T3 are the highest-value first steps; promote H1–H4 to defects only if a test reproduces observable incorrect behavior with full integration evidence.