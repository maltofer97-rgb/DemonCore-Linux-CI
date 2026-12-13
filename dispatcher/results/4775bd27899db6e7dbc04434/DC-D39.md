# DC-D39 Atlas

Unverified candidate findings from limited excerpts.

# Living-World Audit — QuestData.cpp (pinned window)

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp` @ `e3b70833795f68f556d42cb57f0f30cb6f491be2`, lines 1007–1051 only. Not a complete audit. Conditions above line 1007 (the `if` whose `else if` appears at 1011), all consumers of these fields, and the rest of the file were not examined. No donor README was supplied with the data; no retail behavior is inferred.

## 1. Native evidence in window

| Lines | Observed behavior |
|---|---|
| 1007–1012 | Faction-id slot is zeroed (1007–1008) inside a branch not fully visible; an `else if` (1011) logs an error when `RewardFactionOverride[j] != 0` alongside a zeroed `RewardFactionId` — the override itself is **not** cleared in this window. |
| 1015–1033 | Each nonzero `RewardDisplaySpell[i]` is validated via `sSpellMgr->GetSpellInfo` and `SpellMgr::IsSpellValid`; missing (1022–1023) or broken (1028–1029) spells are zeroed **in memory only** — the corresponding DB `UPDATE` statements are commented out (1024, 1030). |
| 1035–1050 | Same pattern for `RewardSpell`: zeroed in memory (1041, 1047) with persistence commented out (1042, 1048). |
| 1012 vs. 1022/1028 | Diagnostic indexing is inconsistent: faction log uses `j + 1` (1-based, matches column naming), display-spell logs pass `i` (declared 0-based at 1015) into `RewardDisplaySpell%u`, so a failing slot 0 is reported as `RewardDisplaySpell0`, a column that does not exist. |

## 2. Specific reproducible safety hypotheses (unverified — not defects until proven)

- **H1 (state inconsistency):** A quest row with `RewardFactionIdN = 0` and `RewardFactionOverrideN ≠ 0` loads with the id zeroed (1007) but the override retained (1011), leaving runtime state where a reputation delta exists without a target faction. Whether this misbehaves or is harmlessly ignored depends on consumer code **outside this window**. Status: hypothesis.
- **H2 (persistence divergence, likely intentional):** Because all four DB write-backs are commented (1024, 1030, 1042, 1048), invalid rows remain in `quest_template` and are re-validated (and re-logged) on every boot, while runtime state is sanitized. Result: memory/DB divergence per session and recurring `sql.sql` log noise, but no cross-restart drift. Status: observed mechanism, impact unverified.
- **H3 (diagnostic defect, low severity):** The 0-based/1-based mismatch at 1022/1028 vs. 1012 misdirects operators to a nonexistent column when triaging broken display spells. This is log-text only; no gameplay effect visible. Status: defect (diagnostic), reproducible from the text itself.
- **H4 (format-string risk, unverified):** Line 1012 prints `RewardFactionOverride` with `%i` and `j + 1` with `%u`; the signedness/width of `RewardFactionOverride[j]` and the type of `j` are declared outside the window, so a specifier mismatch cannot be confirmed here. Status: hypothesis.

## 3. Compatibility gaps

- **Load-order dependency:** the window assumes `sSpellMgr` is fully populated before `LoadQuests()` runs; ordering is not visible here.
- **Schema assumptions:** hardcoded `RewardDisplaySpell1..3` in the commented statements (1024, 1030) vs. loop bound `QUEST_REWARD_DISPLAY_SPELL_COUNT` (1015) — if the count exceeds 3, the (inactive) write-back would under-persist. Value not visible in window.
- **No active write path:** since all persistence is commented, this window exercises read/sanitize only; any integration touching DB write-backs has no native precedent here to follow.
- **Channel coupling:** all diagnostics go to `TC_LOG_ERROR("sql.sql", ...)` — tooling that parses that channel will see these as SQL faults rather than content faults.

## 4. License position

No license header, SPDX tag, or COPYING text appears within lines 1007–1051, and no repository license metadata was supplied. TrinityCore-style naming and log strings are contextual resemblance only and confer nothing. **License metadata is not clearance**: redistribution, modification, or integration of this tree requires separate rights review against the full repository's license files before any use beyond this read-only inspection.

## 5. Proposed isolated boundary tests (no native changes)

1. **Faction override boundary:** synthetic quest rows covering `RewardFactionId = 0` × {`override = 0`, `override = INT32_MIN`, `override = INT32_MAX`, `override = 1`}; assert post-load memory state (id zeroed? override retained?) and count of emitted `sql.sql` errors. Consumer-side reputation application stays out of scope until H1's consumer is located.
2. **Display-spell matrix:** per slot `i ∈ [0, QUEST_REWARD_DISPLAY_SPELL_COUNT)`: {zero, nonexistent spell id, known-broken spell id}; assert slot zeroed in memory, DB row byte-identical after load (confirms H2), and capture the emitted message text to confirm/refute H3's `RewardDisplaySpell0` rendering.
3. **RewardSpell matrix:** same three cases against `RewardSpell` (1035–1050); assert zeroing at 1041/1047 and no DB mutation.
4. **Restart idempotence:** run the load twice over the same fixture DB; expect identical memory state and identical error set (validates that commented write-backs cause no progressive mutation).
5. **Format-string audit (static):** check declared types of `RewardFactionOverride` and loop index `j` against specifiers at 1012 under the project's warning level; resolves H4 without runtime risk.

## 6. Verdict boundary

Confirmed from native lines: in-memory sanitization of invalid reward spells (1023, 1029, 1041, 1047), commented-out persistence (1024, 1030, 1042, 1048), and inconsistent log indexing (1012 vs. 1022/1028). Everything else above is explicitly hypothesis. No gameplay change is proposed or justified without full integration evidence (consumer sites, load ordering, and a working fixture DB).