# DC-D53 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Audit Report — `spell_warlock.cpp` (pinned blob)

**Scope note:** This is a single-class, single-window review of supplied source lines only. It is **not** a complete audit, and no donor README or license text was supplied in this window (see "License" below).

## 1. File / Path Evidence

- Path: `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_warlock.cpp`
- Blob: `1848cc542064453af45198efc762b0debfda01fd`
- Window: lines 299–343
- Class: `spell_warl_unstable_affliction_AuraScript` (declared at line 299 via `PrepareAuraScript`)

## 2. Observed Behavior (native lines)

**Handler `HandleDispel` (301–327):**
- 303–306: resolves caster and dispeller; null-guards and early-returns.
- 308: obtains `EFFECT_0` of the aura; only then proceeds.
- 310–313: default `perc = 400` (i.e., 400% of a point value); overridden by `sSpellMgr->GetSpellInfo(30108)` `BasePoints` if that spell resolves. `spellInfo` is null-checked at 312; `Effects[EFFECT_0]` is dereferenced at 313 **without** a null check on that element.
- 315: computes `damage = CalculatePct(aurEff->GetAmount(), perc)`.
- 317–318: captures `dispeller->GetGUID()` and schedules a delayed event of 50 ms on `caster`, capturing raw `caster` pointer plus GUID.
- 320–322: inside the lambda, re-resolves `target` by GUID via `ObjectAccessor::GetUnit`; null-guards.
- 324: casts spell `196364` with `damage` as a custom value, `triggered=true`.

**Handler `OnApply` (329–338):**
- 331–334: null-guards caster/target.
- 336–337: locates aura effect `208821` EFFECT_0 on the **caster** and sets amount to `1`. Not null-guarded beyond the `GetAuraEffect` return itself (which is checked at 336).

**Handler `OnRemove` (340–343):**
- Resolves caster and target; body beyond 343 is outside the supplied window and is **not** observed here.

## 3. Specific Reproducible Safety Hypothesis (unverified)

**H-1 (lifetime/ownership):** The delayed lambda at 318–325 captures a raw `caster` pointer. If `caster` can be destroyed within the 50 ms window while `target` still resolves, the dereference at 320/324 would operate on a dangling pointer. The code guards `target` (321) but performs **no** liveness/validity check on `caster` inside the lambda before use.

**H-2 (element deref):** Line 313 dereferences `spellInfo->Effects[EFFECT_0]` without checking that the effect pointer is non-null. A spell 30108 record lacking EFFECT_0 would be a null-deref. This is only reachable if `GetSpellInfo(30108)` returns non-null but with a missing/absent effect slot — likely depends on DBC/table shape, **unverified** from this window.

**H-3 (semantic):** `perc` default of `400` (310) is applied via `CalculatePct` against `aurEff->GetAmount()`; if `BasePoints` is negative or `GetAmount()` behaves unexpectedly, `damage` sign/scale is unverified. Not a safety defect per se; listed for completeness.

None of H-1 through H-3 are confirmed defects. They are hypotheses requiring the surrounding framework (scheduler lifetime rules, `GetSpellInfo` invariants) which are **outside this window**.

## 4. Compatibility Gaps

- `AddDelayedEvent(50, lambda)` (318): scheduling API signature, whether lambdas are bound to object lifetime, and units of the `50` (ms vs ticks) are **not defined in this window** — cannot confirm H-1 either way.
- `CastCustomSpell(..., &damage, NULL, NULL, true)` (324): overload set and whether `damage` is read synchronously (safe) vs retained (unsafe) is unverified.
- `GetSpellInfo` returning `SpellInfo const*` with `Effects[EFFECT_0]` possibly null (313): invariant not verifiable here.
- Spell IDs `30108`, `196364`, `208821` are hard-coded; their existence in this branch's data tables is unverified from this window.
- `OnRemove` (340–343) is truncated; any disposal-side defect is unknowable here.

## 5. Suggested Isolated Boundary Tests (proposed, not run)

1. **T-1 (H-1):** In an isolated harness, schedule the delayed callback, destroy the caster object before the 50 ms window elapses, then verify the callback either no-ops or the scheduler cancels it. Assert no dereference of a dangling `caster`.
2. **T-2 (H-1):** Variant where `caster` survives but `target` is destroyed; confirm the GUID re-resolution at 320 returns null and returns at 322 (this path looks guarded).
3. **T-3 (H-2):** Feed a `SpellInfo` for `30108` with a null/absent `Effects[EFFECT_0]`; observe whether line 313 faults. Compare against a well-formed record.
4. **T-4 (H-3):** Boundary inputs for `aurEff->GetAmount()` = 0, negative, and large; and `BasePoints` = 0 and negative; assert `CalculatePct` output is within expected bounds and no overflow.
5. **T-5:** Confirm `OnApply`'s `GetAuraEffect(208821, EFFECT_0)` returning null is handled (it is, by the `if` at 336) and that setting amount `1` does not clobber unrelated stacks — requires integration data, out of scope here.

## 6. License / Donor Context

- **No license metadata was supplied with this window**, and **no donor README was present** to compare. License metadata would in any case **not** constitute clearance. License status for this file is **unknown / unverified**.

## 7. Bottom Line

No confirmed defect is established from lines 299–343 alone. H-1 (raw `caster` capture across a 50 ms delay) and H-2 (unchecked `Effects[EFFECT_0]` deref at 313) are the two concrete, testable safety hypotheses. **No native gameplay changes are recommended** without full integration evidence covering the scheduler's lifetime contract and the spell-table invariants referenced above.