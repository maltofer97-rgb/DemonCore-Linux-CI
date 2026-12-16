# DC-D78 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Safety Report — spell_dk.cpp (window only)

**Scope:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_dk.cpp` @ `aedf2dbb3fbbb7f85bc892c4111aace7bb7dc888`, lines 387–431 only. No repo-wide audit claimed; no donor README supplied in this data (context unavailable).

## Structural facts (from the window)

- `Load()` (L397–403) reads `EFFECT_0` via `CalcValue` into `absorbPct` (L399), zeroes `container` (L400) and `_damage` (L401).
- `Validate()` (L405–410) only checks that spell **49088** exists (L407); it does not check the aura's own effects.
- `CalculateAmount` (L412–418): null-caster guard present (L414), falls back to `amount = 0` (L417); cap derived from `EFFECT_1` (L415), not `EFFECT_0`.
- `Absorb` (L420–424): clamps with `std::min(...)` where the second operand is `uint32(aurEff->GetAmount())` (L422); accumulates into `_damage` (L423).
- `Trigger` (L426–431) is **truncated mid-function** at L431; runic-power behavior (comment L428) and aura 210852 handling cannot be verified.

## Specific reproducible safety hypothesis (primary)

**H1 — unsigned wraparound on negative aura amount (L422).** `aurEff->GetAmount()` is signed; casting it to `uint32` before `std::min` means a negative remaining absorb amount (data error, dispel race, or amount-reduction edge) becomes a very large unsigned value, so `std::min` selects the damage-derived term and absorbs up to full damage instead of clamping to zero. *Status: unverified hypothesis — reproducible only under a negative-amount precondition not demonstrated in this window.*

## Secondary hypotheses (all unverified)

- **H2 — effect-index coupling (L399 vs L415):** absorb percentage from `EFFECT_0`, health-based cap from `EFFECT_1`, while `Validate` inspects an unrelated spell (49088). A swapped or missing effect in spell data yields silently wrong absorb. Not a defect without DBC/data evidence.
- **H3 — `_damage` truncation/overflow (L395, L423):** `float` → `int32` implicit conversion on accumulation; no per-hit reset visible in window and no bounds check. Consequences unknown because `Trigger` is cut off.
- **H4 — dead state `container` (L394, L400):** written but never read within 387–431; may be used beyond the window. Cannot confirm dead code.
- **H5 — `Validate` asymmetry (L405–410):** bounds guarantee is for 49088, not for the `EFFECT_0`/`EFFECT_1` accesses at L399/L415.

**No defect is confirmed from this window alone.** All items above are hypotheses pending integration evidence.

## License uncertainty

No license header or metadata appears in lines 387–431. The tree name suggests a TrinityCore-lineage fork (commonly GPLv3), but **license metadata is not clearance**; no license text, NOTICE, or donor README was supplied, so redistribution/modification terms are unverified.

## Compatibility gaps

- Hook signatures (`CalculateAmount`, `Absorb`, `Trigger`) and `SpellScriptLoader`/`AuraScript` macros are core-version-specific; must match this Legion-era fork's headers, not upstream trunk.
- `std::min` at L422 compiles only if `CalculatePct` and the `uint32` cast resolve to the same type in this fork — a fork-level overload change would break the build or alter signedness behavior (relevant to H1).
- Aura 210852 (L430) and spell 49088 (L407) must exist in this build's spell data; absence trips `Validate` or silently skips the branch.

## Proposed isolated boundary tests (harness-level; no gameplay changes)

1. Aura remaining amount = 0, incoming damage > 0 → expect absorb 0; current code should pass (baseline).
2. Aura remaining amount forced negative → observe whether absorb exceeds remaining amount (tests **H1**).
3. `absorbPct` = 0 and = 100 at damage 0 / damage > max health → clamp monotonicity.
4. Null caster at `CalculateAmount` → amount must be 0 (L414–417; expected pass).
5. Missing spell 49088 → `Validate` returns false, script not registered (L407–408).
6. Sustained absorb stream → inspect `_damage` type truncation and reset semantics (**H3**, requires full `Trigger` source).
7. Spell data with `EFFECT_1` absent → behavior at L415 (**H2/H5**).

**Recommendation:** treat H1 as the priority candidate for verification; make no native gameplay changes until the full file, spell data, and integration tests confirm or refute these hypotheses.