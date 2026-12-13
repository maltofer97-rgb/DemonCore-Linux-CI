# DC-D43 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Audit Report — `spell_mage_cauterize` window

**Scope:** `DemonCore-Legation/DemonCore/src/server/scripts/Spells/spell_mage.cpp` @ `7e3cd9086c91dbd3ec6eeecf4d34064bffc6d887`, lines 215–259 (partial window). No tools used; no native changes proposed.

## 1. Window integrity
- Line 215 opens with a bare `{` — the enclosing `class spell_mage_cauterize` declaration lies above the window; line 259 (`};`) closes `spell_mage_cauterize_AuraScript` but the outer class registration macro is below. The window is truncated at both ends; conclusions are bounded accordingly.
- No license header is present inside 215–259. No repository license metadata or donor README was supplied with this window. **License status: unknown; metadata would not constitute clearance in any case.**

## 2. Specific reproducible safety hypothesis (primary)
**Hypothesis H1 — unchecked `ToPlayer()` on caster (line 243).**
- `Load()` (lines 225–229) validates `GetUnitOwner()->ToPlayer()` — the *aura owner* — but `Absorb()` (line 238) operates on `GetCaster()`.
- Line 240 dereferences `target->GetHealth()` with no null check on `target` (i.e., `GetCaster()`).
- Line 243 calls `target->ToPlayer()->HasAura(87024)` with no intermediate null check. If the caster is null, non-unit, or non-player (e.g., aura applied with a non-player caster context), this is a potential null/unconditional dereference.
- **Status: unverified hypothesis**, not a confirmed defect — validity depends on framework guarantees about `GetCaster()` during `OnEffectAbsorb` that are not visible in this window.

**Secondary hypothesis H2 — unchecked effect index (line 227).**
`GetSpellInfo()->Effects[EFFECT_1]->CalcValue(...)` performs no visible bounds/NULL guard on `Effects[EFFECT_1]` or on `GetSpellInfo()`. Malformed or trimmed spell data for this aura would be a data-driven crash vector. Unverified; depends on loader invariants.

## 3. Behavioral / compatibility gaps (not defects without integration evidence)
- **Owner/caster divergence (lines 228 vs 238):** validation and action target different entities; if they can differ, the trigger condition and the heal target may diverge.
- **Early returns leave `absorbAmount` untouched (lines 241, 244):** non-lethal damage (line 240) and the 87024 re-trigger guard (lines 243–244) return without modifying `absorbAmount`. Whether pass-through is the intended semantics for a lethal-only absorb cannot be determined from the window.
- **Hard-coded spell IDs 87023/87024 (lines 247–248):** tight coupling to external spell data; a data-set mismatch yields silent behavior divergence rather than a compile error.
- **Re-entrancy (lines 247–248):** `CastCustomSpell` invoked inside an absorb handler may nest aura/damage processing; recursion or re-entrancy safety is framework-dependent and unverified here.
- **Missing `override` on `CalculateAmount` (line 231) and `Absorb` (line 236):** present on `Load` (225) and `Register` (253) but absent on the two handlers bound at lines 255–256. A signature mismatch would likely fail at compile time via the `Fn(...)` binders, so this is a maintainability/lint gap, not evidence of a defect.
- **Sentinel `amount = -1` (line 233):** conventional infinite-absorb marker pattern; semantics unverified against this framework version.
- **Name typo `healtPct` (line 223):** cosmetic only.

## 4. What is *not* claimed
- No confirmed defect in this window; all items above are hypotheses or compatibility gaps.
- No inference about retail/client behavior; spell IDs are cited only as data-coupling points.
- Not a complete audit: no loader framework sources, spell data, build, or license files were in scope.

## 5. Proposed isolated boundary tests (descriptions only; no code/commands)
1. **T1 (H1):** Apply the aura with a null, non-player, and owner≠caster caster context; deliver damage ≥ current health; assert handler completes without fault and record which path (line 240 vs 243) executes.
2. **T2 (line 227/H2):** Load aura with effect index `EFFECT_1` absent or null in test spell data; assert `Load()` outcome and no fault.
3. **T3 (line 240 boundary):** Damage strictly below, exactly equal to, and above current health; record whether `absorbAmount` is modified (line 250) or left unchanged (line 241).
4. **T4 (lines 243–244):** Pre-apply aura 87024 to caster; deliver lethal damage; assert early return and that `absorbAmount` remains unmodified.
5. **T5 (lines 247–248):** Deliver a lethal hit with 87023/87024 present vs. absent in data; assert single trigger and no nested re-entry of the absorb handler (re-entrancy check).
6. **T6 (owner≠caster):** Force aura owner and caster to differ; assert which entity receives 87023/87024 and whether the trigger check uses the owner's or caster's health.

**Verdict:** Specific reproducible safety hypothesis identified (H1, line 243, with supporting line 240 dereference and lines 225–228 validation mismatch); no actual defect established from this window alone. No native gameplay changes recommended without full integration evidence. License: unresolved. Donor README: not present in supplied data.