# DC-D99 Atlas

Unverified candidate findings from limited excerpts.

# Read‑Only Audit — `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp` @ `e3b70833795f68f556d42cb57f0f30cb6f491be2` (lines 2973–3017)

**Scope statement:** This is a window‑scoped, read‑only review of the supplied 45 lines only. It is **not** a complete audit. No native gameplay change is proposed or justified. No donor README, license file, DDL, header, or call‑site context was supplied, so nothing below is a confirmed defect unless marked as such.

---

## 1. Native evidence observed (paths + lines)

All citations are to `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp` @ `e3b70833…`:

| Lines | Observed behavior |
|---|---|
| 2975–2976 | Conditional `IsLegionInvasion()` clears `WorldLegionInvasionZoneID = 0`. |
| 2978–2979 | Iterates `worldQuest->State` and calls `sWorldStateMgr.SetWorldState(itrState->first, 0, 0)` (zeroing side effect). |
| 2981 | `RemoveWorldQuestTask(worldQuest->quest)` follows the state zeroing. |
| 2983 | `itr->second.erase(iter++)` — post‑increment erase idiom, inside a loop whose header is **outside** this window. |
| 2985 | `CharacterDatabase.CommitTransaction(trans)` — commit visible in `ClearWorldQuest` tail. |
| 2989–2991 | `ForceStartLegionAssault(uint32 zoneID)` entry; logs `zoneID`. |
| 2994 | `needWait = true;` set **before** the transaction is opened; no reset visible anywhere in the window. |
| 2996 | `BeginTransaction()` opened. |
| 2998–3006 | Nested traversal of `_worldQuest`; branch matches `QUEST_INFO_LEGION_INVASION_WORLD_QUEST`, `…_ELITE_WORLD_QUEST`, `…_WORLD_QUEST_WRAPPER`. |
| 3008–3016 | Three SQL strings built with `std::ostringstream` and appended to `trans`. |
| 3017 | Window truncates mid‑function — no `erase`, loop advance, `needWait` reset, or commit is observable. |

---

## 2. Reproducible safety hypothesis (primary)

**H‑1 — Inconsistent SQL literal typing across sibling statements in one transaction block.**
- Evidence: line 3009 emits `QuestID = <n>` unquoted; line 3012 emits `quest = <n>` unquoted; line 3015 emits `quest = '<n>'` **quoted**.
- Hypothesis: the `character_queststatus.quest` column is numeric while `character_queststatus_world.quest`/`world_quest.QuestID` are compared as numerics; the quoted literal forces implicit cast on comparison, which is typically functionally harmless but is an observable format inconsistency that could mask a wrong‑column or wrong‑type mapping and degrades index usage on some engines.
- Status: **unverified hypothesis**, not a defect. Requires DDL evidence for the three tables to classify.

### Secondary hypotheses (all unverified)

- **H‑2 (temporary lifetime):** lines 3010/3013/3016 pass `ss.str().c_str()` — a pointer into a temporary `std::string`. Safe **iff** `CharacterDatabaseTransaction::Append` copies synchronously within the full expression. Signature not supplied → cannot verify.
- **H‑3 (`needWait` stall):** line 2994 sets `needWait = true`; no clearing is visible in the window. If the clearing path is absent or skipped on early return/exception, world‑quest processing could remain gated. Out‑of‑window, **unverified**.
- **H‑4 (in‑memory/DB divergence):** `ForceStartLegionAssault` queues DELETEs for `world_quest`, `character_queststatus_world`, `character_queststatus` but the window shows no corresponding in‑memory erase of `iter`, nor loop advance. If the erase is missing or occurs after commit, container state and DB state diverge; if the iterator is advanced incorrectly, that is an invalidation risk. Window truncation at 3017 prevents classification.
- **H‑5 (unused/unchecked parameter):** `zoneID` is logged (2991) but no assignment to `WorldLegionInvasionZoneID` or any zone filter appears in 2994–3017; the branch at 3003–3006 matches on quest *info type* only, not on `zoneID`. Hypothesis: the function may purge **all** invasion quests regardless of `zoneID`. **Cannot confirm** — the remainder of the function is outside the window.
- **H‑6 (ordering side effect):** lines 2978–2979 zero world states *before* `RemoveWorldQuestTask` (2981) and before erase (2983); an observer between those steps sees zeroed states for a still‑registered task. Ordering rationale not evidenced.
- **H‑7 (transaction scope asymmetry):** `ClearWorldQuest` commits at 2985 within the window; `ForceStartLegionAssault` shows `BeginTransaction` at 2996 with no commit visible — commit location unknown.

**No actual defect is confirmed by this window.** H‑1 is the strongest *observable* inconsistency; everything else is a hypothesis requiring out‑of‑window or schema evidence.

---

## 3. License / provenance uncertainty

- **No license file, SPDX tag, or header notice appears in the supplied window.** Repository‑level license state is unknown from this data.
- License metadata (even if present elsewhere) is **not clearance**: it does not establish patent, trademark, or content‑asset rights, nor compatibility with any target distribution.
- **No donor README was supplied in this request**, so no donor‑side context comparison was performed. Absence of a README is not evidence of absence in the repository.
- Provenance of the `QUEST_INFO_*` constants, `WorldLegionInvasionZoneID`, `sWorldStateMgr`, and `RemoveWorldQuestTask` cannot be established from this window.

---

## 4. Compatibility gaps

1. **Schema coupling** — assumes tables `world_quest`, `character_queststatus_world`, `character_queststatus` exist with columns `QuestID` / `quest` and the exact case shown. No DDL supplied; cannot verify column existence, types, or indexes.
2. **Enum coupling** — `QUEST_INFO_LEGION_INVASION_WORLD_QUEST`, `…_ELITE_…`, `…_WORLD_QUEST_WRAPPER` must exist with stable values; definitions not in window.
3. **API coupling** — `sWorldStateMgr.SetWorldState(k, 0, 0)` arity/semantics, `CharacterDatabaseTransaction::Append(const char*)`, `TC_LOG_*`, `GameTime::GetGameTime()` return width (`%ld` at 2982 assumes a `long`-compatible type — a format/ABI assumption worth verifying on 32‑bit or Windows builds where `int64_t` may be `long long`).
4. **Concurrency coupling** — `_worldQuest` is traversed without any locking visible; whether a global/world lock is held is unverifiable from this window.
5. **Iterator contract** — line 2983 depends on the loop header (outside window) being a pre‑tested `while`/`for` with `iter` as the loop variable; cannot validate post‑increment safety.

---

## 5. Proposed isolated boundary tests (no gameplay change)

Each test is designed to be run in isolation against a harness or staging DB, with no native code modification implied:

| ID | Target hypothesis | Boundary / condition | Pass criterion |
|---|---|---|---|
| T‑1 | H‑1 | Execute the three statements as a group against rows where `quest`/`QuestID` = `0`, `1`, `UINT32_MAX` | All three statements affect exactly the intended rows; no implicit‑cast discrepancy in row counts |
| T‑2 | H‑1 | Compare row counts and index‑use plans for quoted vs unquoted numeric literal on `character_queststatus.quest` | Document whether behavior/performance diverges |
| T‑3 | H‑2 | Append path with a temporary string; assert transaction payload equals source text after the statement completes | Stored SQL text is byte‑identical (no dangling content) |
| T‑4 | H‑3 | Set `needWait = true` via the entry point, then drive the normal tick/clear path to completion; also exercise an exception injected before the (unseen) reset | `needWait` returns to `false` in both cases; no permanent stall |
| T‑5 | H‑4 | Pre‑seed `_worldQuest` with one matching and one non‑matching quest; run the function; compare in‑memory container vs post‑commit DB rows | Container and DB agree exactly; non‑matching quest untouched; iterator completes without invalidation |
| T‑6 | H‑5 | Run with `zoneID` = A while matching quests exist in zones A and B | Only zone‑A quests removed **if** zone scoping is intended; if both are removed, the hypothesis is confirmed as a scope defect requiring integration evidence |
| T‑7 | H‑6 | Observe world states and task registry at the boundaries immediately before/after lines 2979 and 2981 | No intermediate state observable to external readers, or documented as acceptable |
| T‑8 | H‑7 / atomicity | Inject a failure after the second `Append` but before commit | Full rollback — zero of the three DELETEs persisted |
| T‑9 | Log format | Build on a platform where `GameTime::GetGameTime()` width differs from `%ld` expectation (line 2982) | Compile‑time format warning free; no truncation in log output |
| T‑10 | Concurrency | Drive `ClearWorldQuest` (2975–2985) concurrently with a reader of `_worldQuest` | No data race under the project's TSAN/helgrind configuration |

---

## 6. Disposition

- **Confirmed defects:** none from this window.
- **Strongest observable inconsistency:** H‑1 (quoted vs unquoted numeric literal, lines 3009 vs 3015) — reproducible as a test (T‑1/T‑2), classification pending DDL.
- **Highest‑impact unverified hypotheses:** H‑3 (`needWait` latch) and H‑5 (`zoneID` possibly not scoping the purge) — both require the remainder of `ForceStartLegionAssault` beyond line 3017.
- **No native gameplay change is recommended.** Any remediation requires: full function body, call sites, DDL, header definitions, license determination, and passing integration evidence including T‑4, T‑5, T‑6, and T‑8.
- This report covers **45 lines of one file at one pinned commit** and must not be read as a complete audit of the quest, world‑quest, or Legion‑invasion systems.