# DC-D14 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Pinned Excerpt Review — Victory Rush / Arcane Barrage / Glide

Scope: three pinned blobs only. Not a complete audit. No native SQL bindings, no `26972` SpellInfo dump, no Playerbots sources, and no real-cast telemetry were supplied, so nothing below is a confirmed defect.

---

## 1. Evidence inventory (exact pinned paths + lines)

### A. Victory Rush — `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_warrior.cpp` @ `07661ea8…`
- L133–136: `spell_warr_victory_rush : SpellScript`, `PrepareSpellScript`.
- L137–140: `Validate` checks only `SPELL_WARRIOR_VICTORY_RUSH_HEAL`.
- L142–146: `HandleAfterCast` — heals caster, then removes `SPELL_WARRIOR_VICTORIOUS_STATE`.
- L148–151: `Register` hooks only `AfterCast`.

**Observed gaps in the excerpt (hypotheses, not defects):**
- H1: `SPELL_WARRIOR_VICTORIOUS_STATE` is used at L145 but is **not** in the `ValidateSpellInfo` list at L139. Hypothesis: if that constant resolves to a missing/invalid ID at runtime, the `AfterCast` removal silently no-ops or asserts in debug validation builds. Testable via validation-enabled build + SpellInfo presence check.
- H2: Only `AfterCast` is registered; no `CheckCast`/target/buff-preservation hook visible. Hypothesis: buff consumption ordering vs. heal application may differ from retail (heal applied before buff removal at L144→L145). Requires real cast to confirm ordering effect.
- H3: `true` (triggered) cast at L144 — hypothesis: bypasses normal cast checks/procs; confirm whether the heal triggers on-heal procs or not via combat log.

### B. Arcane Barrage — `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_mage.cpp` @ `7e3cd908…`
- L300–302: class + `PrepareSpellScript`.
- L304–325: `HandleEffectHit` — null checks (L309), primary-vs-secondary identity by GUID (L312), secondary damage scaling using `Effects[EFFECT_1]->BasePoints` (L315–316), Resonance (aura `205028`) add-on scaled by `GetTargetCount()` (L319–321), Arcane Rebound on primary only when `targetCount > 2` (L323–324).
- L327–331: `TakePower` zeroes arcane charges by subtracting current power from itself.
- L333–336: `Register` hooks `OnTakePower` (excerpt cuts off; full hook list not visible).

**Observed gaps (hypotheses):**
- H4: L315 dereferences `Effects[EFFECT_1]` without a null/existence check (contrast with L309's unit null checks). Hypothesis: if `26972`/the pinned SpellInfo lacks `EFFECT_1`, this is a null deref. **Cannot confirm without the SpellInfo dump.**
- H5: L315 uses raw `BasePoints` as a percentage into `CalculatePct`. Hypothesis: depends on effect being defined as a percentage; off-by-scale if SpellInfo stores it differently. Testable against 26972 data.
- H6: L320 hard-codes aura ID `205028` inline (not a named constant) while L323/324 use named constants — hypothesis: inconsistency increases mis-pin risk; verify `205028` == Resonance in the target build's SpellInfo.
- H7: L319 `GetTargetCount()` used both for Resonance scaling and the `> 2` Rebound gate — hypothesis: count semantics (capped vs. actual) affect both; confirm via multi-target cast.
- H8: L321 applies Resonance **after** secondary scaling and `SetHitDamage` reassignment — ordering hypothesis; confirm whether resonance should compound on primary damage only.
- H9: L330 zeroes charges by self-subtraction; hypothesis: may bypass charge-consumption events/procs that expect a specific decrement amount. Requires real cast.
- H10: Excerpt ends at L336 inside `Register` — **full hook registration is not visible**; cannot state which other hooks exist. Partial evidence only.

### C. Glide — `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_dh.cpp` @ `d76214e0…`
- L34–37: `SpellScriptLoader("spell_dh_glide")` registration name.
- L39–41: nested `AuraScript`, `PrepareAuraScript`.
- L43–52: `OnApply` — casts `196353` (triggered) and `197154` (triggered, with `aurEff`); `199303` cast is **commented out** (L49).
- L53–59: `OnRemove` — body **entirely commented out** (L57); no-op removal handler.
- L61–65: hooks `AfterEffectApply`/`OnEffectRemove` on `EFFECT_0`, `SPELL_AURA_FEATHER_FALL`, `HANDLE_REAL`.
- L68–71: `GetAuraScript` returns the AuraScript.
- L73–75: a `SpellScript` subclass also exists (excerpt truncated).

**Observed gaps (hypotheses):**
- H11: Hard-coded IDs `196353`, `197154`, `199303` with no named constants and no `Validate`-style existence check visible. Hypothesis: dead/renamed IDs in this build. Testable against SpellInfo.
- H12: `OnRemove` is a registered no-op (L64 registers it; L54–58 does nothing). Hypothesis: if `197154`/`199303` are aura-granting effects, they may never be cleaned up on Glide removal → aura leak. **Requires real cast + aura inspection to confirm.**
- H13: Asymmetry — two spells applied on apply, zero removed on remove (L47–48 vs. L57). Strongest leak hypothesis in this set.
- H14: `NULL` passed as a target/unit argument at L48 (C-style null in C++ context) — style/portability concern only; behavior depends on overload resolution. Compile-level testable.
- H15: `AfterEffectApply` with `AURA_EFFECT_HANDLE_REAL` only — hypothesis: handle modes (`HANDLE_REAPPLY`, `HANDLE_STACK`) not covered; may miss re-application paths. Confirm via aura reapply test.
- H16: The `SpellScript` subclass (L73+) is truncated — its `Register` and hooks are **unknown**. Partial evidence only.
- H17: Old-style `SpellScriptLoader` class registration (L34–37) vs. the newer `PrepareSpellScript` style used in A and B — hypothesis: mixed script-registration eras in the same tree; verify both load paths in this core revision.

---

## 2. Compatibility / licensing uncertainty

- **License:** No license file, SPDX header, or provenance metadata was supplied with these excerpts. Origin (TrinityCore/AzerothCore-derived vs. custom) and redistribution terms are **unknown**. Do not assume compatibility with GPL/other obligations until the repository's license and per-file headers are read directly.
- **Core API compatibility:** A and B use `PrepareSpellScript`/`SpellCastFn`/`OnTakePower`/`TakePowertFn`; C uses legacy `SpellScriptLoader` + nested classes. Hypothesis: mixed API generations — verify all three compile against the same core revision. The truncated `Register` at B L333–336 and C L73+ prevent a completeness claim.
- **`26972` SpellInfo:** Not supplied. Every effect-index, BasePoints, and spell-ID hypothesis (H4, H5, H6, H11) is **unresolved** pending this data.
- **Native SQL bindings:** Not supplied. Whether scripts attach to spells via `spell_script_names` (or equivalent) table entries is unknown — a script that validates but never binds is functionally inert.

---

## 3. Playerbots parity

No Playerbots source was supplied. Testable parity hypotheses (unconfirmed):

- P1: Bot-cast Victory Rush — does the `AfterCast` heal + `VICTORIOUS_STATE` removal run identically for bot-controlled casters (aura ownership/GUID path)?
- P2: Bot-cast Arcane Barrage — does `GetExplTargetUnit()` resolve for bot-selected targets, and does multi-target `GetTargetCount()` match player-driven values (affects H7/H8)?
- P3: Bot Glide — does the bot movement/aura system trigger `OnApply`/`OnRemove` handle modes covered at L63–64, and does the H12 leak manifest on bots?
- P4: Do bot simulation casts produce the same combat-log events (damage numbers, aura apply/remove) as player casts for all three spells?

---

## 4. Proposed fixed, reproducible tests (before any Draft PR)

Gate: acceptance requires exact pinned evidence (above), **independent Sentinel review**, and these tests passing — no new gameplay without real-cast evidence.

| ID | Test | Hypotheses covered |
|----|------|--------------------|
| T1 | Load SpellInfo for all referenced IDs (heal, `VICTORIOUS_STATE`, `205028`, `196353`, `197154`, `199303`, Arcane Barrage effects) from `26972` dump; assert existence + effect indices. | H1, H4, H5, H6, H11 |
| T2 | Static/binding check: confirm each script name has a matching native SQL binding row; assert none orphaned. | all (load path) |
| T3 | Compile all three files against the pinned core revision; record warnings (incl. `NULL` usage). | H14, H17, API compat |
| T4 | Single-target Victory Rush real cast: combat log asserts heal amount, buff removal order, proc involvement. | H2, H3 |
| T5 | Arcane Barrage real cast at 1 / 2 / 3+ targets with and without aura `205028`: assert primary vs secondary damage, resonance scaling, Rebound trigger at `targetCount > 2`. | H7, H8, H10 |
| T6 | Arcane Barrage charge consumption: assert charge count and any charge-related proc events. | H9 |
| T7 | Glide apply/remove real cast: enumerate auras before apply, after apply, after remove; assert no residual `196353`/`197154`/`199303` auras. | H12, H13 |
| T8 | Glide aura reapply / stack / handle-mode sweep to cover non-`HANDLE_REAL` paths. | H15 |
| T9 | Playerbots parity suite: replay T4–T7 with bot-controlled casters; diff combat logs against player-cast baselines. | P1–P4 |
| T10 | Independent Sentinel review of this report's citations before any Draft PR. | acceptance gate |

---

## 5. Limitations (explicit)

- Three truncated excerpts only; B's `Register` tail and C's `SpellScript` body are not visible.
- No `26972` SpellInfo, no SQL binding table, no Playerbots code, no combat logs, no native client data were reviewed.
- All items in §1 marked "hypothesis" are **testable questions, not confirmed defects**.
- No fixes are proposed; none should be derived from this document.
- This is not a complete audit.