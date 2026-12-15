# DC-D58 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Living-World Audit — Pinned Windows

**Scope caveat:** This is a window-limited review of two pinned blobs only. It is not a complete audit. Both supplied documents are truncated relative to their full files (QuestData.cpp continues past line 2850; README lines 7, 55, 61 end mid-sentence in the supplied data).

---

## 1. Native Evidence (DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp @ e3b7083, lines 2806–2850)

### E1 — Unguarded `quest` pointer dereference (safety hypothesis, unverified)
- `QuestData.cpp:2829` — `WorldQuest* worldQuest = &vs.second;` (address-of map element)
- `QuestData.cpp:2836` — dereferences `worldQuest->quest->QuestInfoID`
- `QuestData.cpp:2837` — dereferences `worldQuest->quest->QuestSortID`
- No null check on `worldQuest->quest` anywhere in the window. Whether `quest` is guaranteed non-null (e.g., resolved at world-quest creation and never invalidated by DB/content reload) is **not determinable from this window**. This is an **unverified crash hypothesis**, not a confirmed defect.
- Related: the null check at `QuestData.cpp:2830-2831` is **vacuous** — `&vs.second` cannot be null, so `continue` is unreachable. This is an actual (minor) code-quality defect: the guard creates false confidence while the real risk (`quest`) is unguarded.

### E2 — Class-slot persistence truncation (safety hypothesis, unverified)
- `QuestData.cpp:2848-2850` — serialization reads **only** `ItemList[CLASS_NONE]` (`ItemIDH`, `ItemIDA`, `ItemCount`).
- The window shows no writes for `ItemList[CLASS_WARRIOR]` … `ItemList[CLASS_DEATHKNIGHT]` (or whatever the enum span is — enum definition not in window).
- **Hypothesis:** if `ItemList` is class-indexed and populated beyond `CLASS_NONE`, class-specific reward entries are silently dropped on save and lost on restart. **Unverified** — the enum bounds, population sites, and reload path are outside this window.

### E3 — Prepared-statement / transaction binding mismatch risk (unverified)
- `QuestData.cpp:2818` — `trans` created.
- `QuestData.cpp:2834-2845` — 11 positional binds via `index++` (`uint8`, `QuestData.cpp:2833`), plus the `ostringstream` payload at `2847-2850` whose bind site is **below line 2850 (not supplied)**.
- **Cannot confirm** from this window: (a) that the bind count matches `CHAR_REP_WORLD_QUEST`'s parameter list (definition not supplied), (b) that `ss`'s string is bound/escaped correctly, (c) that execution passes `trans` (so statements may or may not be inside the transaction). All three are boundary-test targets, not findings.

### E4 — Faction gate asymmetry (unverified)
- `QuestData.cpp:2808-2814` — `CheckItemForAlliance` returns false only when `ITEM_FLAG2_FACTION_HORDE` is set (`2810-2811`), else true (`2813`).
- The counterpart (`CheckItemForHorde`?) and the `ITEM_FLAG2_*` definitions are **outside this window**. Hypothesis: an item with an explicit Alliance-exclusion flag (if one exists) would not be filtered here. Unverified; no defect claim.

---

## 2. Donor README Context Only (Hisha/mod-living-world/README.md @ a415b2f, lines 1–80)

The README is **context**, not evidence about the DemonCore file. Relevant only for framing:

- `README.md:3` — claims module requires "no AzerothCore core patch" and no client modification.
- `README.md:15` — declares a `db-characters/base/` runtime persistence layer (thematically adjacent to E2/E3, but different schema/owner; no `lw_*` table appears in the QuestData window).
- `README.md:24` — hooks surface is `LivingWorldScripts.cpp` under AzerothCore; the audited window is core quest persistence in a TrinityCore-derived tree (`TC_LOG_DEBUG`, `CharacterDatabase` at `QuestData.cpp:2821`, `2818`).
- `README.md:57` — modules installable independently; `README.md:61-63` — explicit no-migration stance toward the old prototype.
- **Compatibility gap (documentation, not runtime):** nothing in README lines 1–80 describes, covers, or guarantees behavior of core-side `QuestDataStoreMgr::SaveWorldQuest`. The README's "no core patch" claim and the audited native core path simply **do not overlap**. This is a coverage gap, not evidence of incompatibility, and not evidence of any defect.

---

## 3. License / Clearance Status

- **No license metadata appears in either supplied window.** README lines 1–80 contain no license section (may exist past line 80 — not supplied).
- **License status: UNKNOWN / not cleared.** Per instruction, license metadata would not constitute clearance in any case. No license file path or line can be cited because none is present in the supplied data.

---

## 4. Proposed Isolated Boundary Tests (no native gameplay changes)

| # | Hypothesis under test | Isolated test design | Pass/fail signal |
|---|---|---|---|
| T1 | E1: null `quest` deref | Unit harness: construct `WorldQuest` with `quest == nullptr` (or a `QuestID` that fails template lookup), invoke save path against a mock/transaction-stripped DB layer | Crash = hypothesis confirmed; graceful skip/log = hypothesis rejected |
| T2 | E2: `ItemList` class-slot data loss | Populate a world quest with entries in **every** `ItemList` index (verify enum bounds first), save, reload, deep-compare | Any non-`CLASS_NONE` slot lost = hypothesis confirmed |
| T3 | E3a: bind-count mismatch | Count `index++` binds in the full function (extend past line 2850) vs. parameter count of `CHAR_REP_WORLD_QUEST` in the statement-definition file | Any off-by-N = actual defect |
| T4 | E3b: transaction coverage | Assert every statement execution in `SaveWorldQuest` receives `trans`; force mid-loop failure and verify rollback atomicity | Statements outside `trans` or partial persistence = actual defect |
| T5 | E3c: `ostringstream` payload safety | Round-trip zero counts, max `ItemIDH`/`ItemIDA`, empty `ItemList[CLASS_NONE]`; verify bind type and escaping | Misparsed or truncated reload = actual defect |
| T6 | E4: faction gate matrix | Items with {HORDE flag only, Alliance-exclusion flag only (if defined), both, neither} through `CheckItemForAlliance` + its counterpart | Unexpected allow/deny = defect once flag semantics are sourced |
| T7 | Documentation gap | Verify whether mod-living-world's `lw_*` persistence (README:15) ever touches `CHAR_REP_WORLD_QUEST` | Any write path linking them upgrades the README gap to an integration question |

---

## 5. Defect vs. Hypothesis Summary

**Actual defects (evidenced in-window):**
- `QuestData.cpp:2830-2831` — unreachable/vacuous null guard (`&vs.second` cannot be null), providing false safety while `quest` is dereferenced unguarded at `2836-2837`.

**Unverified hypotheses (require tests/extended windows):**
- Null `quest` crash vector (E1/E2 at `2836-2837`).
- Class-slot reward persistence truncation (E2 at `2848-2850`).
- Bind-count / transaction / string-format integrity below line 2850 (E3).
- Faction-flag asymmetry (E4 at `2810-2813`).

**Not claimed:** no runtime crash reproduced, no data loss observed, no license clearance, no compatibility verdict between the README module and the DemonCore core path, no complete audit. No code was reproduced and no native gameplay change is proposed without the full integration evidence specified above.