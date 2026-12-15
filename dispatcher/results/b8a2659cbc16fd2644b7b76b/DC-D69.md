# DC-D69 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Class Audit — `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_dh.cpp` @ `d76214e073803434367afd27672e86775bc0ff5e`, lines 264–308

Scope disclaimer: This is a narrow static review of one pinned window. It is not a complete audit, not a gameplay-behavior verification, and not clearance to merge.

## 1. Window inventory (native evidence)

- L264–294: `spell_dh_blade_dance` script object — `PrepareSpellScript` (L265), `HandleOnHit` (L267–288), `Register` binding `OnHit` (L290–293).
- L269–271: caster downcast to `Player*` with early `return` on failure.
- L273: reads `GetHitDamage()` into `int32`.
- L275–276: aura `201470` (`EFFECT_0`, comment "Balanced Blades") scales damage by `aurEff->GetAmount() * GetSpell()->GetTargetCount()`.
- L278–285: aura `206416` (`EFFECT_0`, comment "First Blood") applies an additional percentage only when `target->GetGUID() == caster->GetSelection()`.
- L287: `SetHitDamage(damage)` commits the adjusted value.
- L296–308: beginning of `spell_dh_fel_rush_main` (`SpellScriptLoader`, `HandleBeforeStartCast` at L306). The window truncates at L308 mid-function; that class is only partially observable.

## 2. Specific reproducible safety hypotheses (unverified — NOT confirmed defects)

- H1 (scaling integrity): L276 multiplies the aura amount by `GetSpell()->GetTargetCount()` before `CalculatePct`. If `GetTargetCount()` counts declared spell targets rather than actual `OnHit` targets, the modifier is unbounded relative to hits landed. Reproduce by comparing L276 against observed `OnHit` invocations for a multi-target cast with `GetTargetCount()` > hits.
- H2 (signed-arithmetic edge): damage is `int32` (L273) and both branches only add (L276, L283). Large `GetAmount()`/target-count products or a negative base `GetHitDamage()` can yield a negative or wrapped result written at L287. Test boundary values of `GetAmount()`, target count, and base damage.
- H3 (const-correctness / portability): L278 binds `AuraEffect*` (non-const) while L275 uses `AuraEffect const*`. Whether `GetAuraEffect` returns a mutable pointer is core-specific; a const-returning implementation would fail compilation here. This is a compatibility gap, not a runtime defect in this tree as pinned.
- H4 (selection-dependent branch): L282 gates the First Blood bonus on `caster->GetSelection()`. Hypothesis: `GetSelection()` returns the player's current selection GUID on this core and is valid inside `OnHit`; if it returns a null/stale GUID or a different GUID type than `GetHitUnit()->GetGUID()`, the branch silently never fires (under-application) or always fires. This must be measured on-core; no retail behavior is inferred.
- H5 (absent-caster path): L270–271 early-returns for a non-`Player` caster, leaving damage unmodified with no log/telemetry. Hypothesis: acceptable; unverified whether DH scripts can ever be invoked with a non-player caster.
- H6 (truncated window): L296–308 shows only class declaration and the first lines of `HandleBeforeStartCast`. Any safety property of `spell_dh_fel_rush_main` is outside this audit's evidence.

## 3. Actual defects observed in-window

- None proven. All items above are hypotheses or portability gaps. No crash, out-of-bounds access, or unhandled-null path is demonstrable from this window alone: the null checks at L270 and L280 are present, and `SetHitDamage` at L287 is guarded by the earlier returns.

## 4. License uncertainty

- The pinned window contains no license header, SPDX tag, or copyright notice. No donor README is present in this data slice, so donor-license context cannot be cited even as context. License metadata — absent or otherwise — is not clearance. Treat provenance and redistribution terms as unresolved pending separate review of repository-level license files outside this window.

## 5. Compatibility gaps

- G1: `AuraEffect*` vs `AuraEffect const*` return-type assumption (L275 vs L278).
- G2: `GetSpell()->GetTargetCount()` availability and semantics (L276).
- G3: `Unit::GetSelection()` / GUID-comparison API (L282) — existence and return type are core-specific.
- G4: `Player::ToPlayer()` and `SpellScript` hook names (`OnHit`, `SpellHitFn`) assumed from this tree's framework; other forks may differ.
- G5: Hard-coded aura IDs 201470 and 206416 (L275, L278) must be cross-checked against this tree's spell/aura data — not verified here.

## 6. Proposed isolated boundary tests (no native gameplay changes)

- T1: Base damage = 0, negative, `INT32_MAX/2`; assert `SetHitDamage` output is non-negative and unclamped/overflow behavior is characterized.
- T2: Aura 201470 absent vs present at `GetAmount()` = 0, 1, and max; target count = 0, 1, N; assert L276 result matches expected `CalculatePct` and record `GetTargetCount()` semantics.
- T3: Aura 206416 present; `GetHitUnit()->GetGUID()` equal to, unequal to, and null-selection `GetSelection()`; assert branch fires only on equality (L282).
- T4: Caster `ToPlayer()` returning null; assert no modification and no exception (L270).
- T5: Const-correctness compile check against a core where `GetAuraEffect` returns `const AuraEffect*` (validates H3/G1).
- T6: Integration-level harness only — none of the above constitutes gameplay verification; merging any change requires full integration evidence.

All of H1–H6 remain unverified hypotheses. No native gameplay changes are proposed or supported by this window's evidence.