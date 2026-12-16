# DC-D87 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Report — `spell_dk_anti_magic_zone` window

**Scope:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_dk.cpp` @ `aedf2dbb3fbbb7f85bc892c4111aace7bb7dc888`, lines 473–517 only. Not a complete audit; no runtime execution, no build, no repo-wide context (no LICENSE/NOTICE lines were supplied with this window).

## 1. What the window actually contains

- L473–475: `SpellScriptLoader` registration named `spell_dk_anti_magic_zone`.
- L477–514: nested `AuraScript` with `Load` (L483–487), `Validate` (L489–494), `CalculateAmount` (L496–502), `Absorb` (L504–507), `Register` (L509–513).
- L481/L485: `absorbPct` captured once in `Load()` from Effect 0's `CalcValue`.
- L491: `Validate` only confirms spell ID **51052** resolves.
- L499–501: absorb pool is a hardcoded base plus a Strength-derived term for player casters.
- L506: per-hit absorb is a percentage of incoming damage, independent of the pool term.
- L516–517: aura-script accessor (window truncates here).

## 2. Safety hypotheses (unverified — not defects)

| ID | Location | Hypothesis | Why unverified |
|---|---|---|---|
| H1 | L485 vs L489–494 | `Validate` gates spell 51052 but does not gate `Effects[EFFECT_0]`; if Effect 0 were absent, L485 would dereference an unchecked effect pointer. | Framework invariants may guarantee Effect 0 for this aura; no SpellInfo data in window. |
| H2 | L500 | `GetCaster()->ToPlayer()` dereferences `GetCaster()` without a null guard; aura tick after caster removal may supply a null caster depending on core version. | Core-version-dependent; untested. |
| H3 | L499–501 | Narrowing conversion of `GetStat(STAT_STRENGTH) * 4` (float) to `int32` before accumulation may truncate fractional stat contributions. | Requires knowing stat granularity at runtime. |
| H4 | L499 | Hardcoded `136800` base is not derived from SpellInfo; balance/tuning deltas between data revisions will silently diverge from intended values. | No tuning spec supplied. |
| H5 | L498 | `talentSpell` is fetched and never read — dead load; if the read were intended (e.g., talent-gated scaling), behavior is missing. | Could be intentional leftover; no spec. |
| H6 | L496–507 | `CalculateAmount` (pool) and `Absorb` (percentage) are two decoupled mechanisms; whether the pool actually caps per-hit absorption is a property of framework glue, not visible here. | Needs integration observation. |
| H7 | L496, L504 | `override` absent on these two hooks (present on L483, L489, L509). On a rebase where a hook signature drifts, a missing qualifier plus macro-based binding may surface as a runtime no-op or warning rather than a hard error, depending on compiler flags. | Build-flag and framework dependent. |
| H8 | L500–501 | Non-player casters receive only the base amount (player-only branch) — asymmetric scaling, possibly intended for pet/totem casters. | Intent unknown. |

**No actual defect is asserted.** Nothing in this window is demonstrably broken from static reading alone.

## 3. License uncertainty

- The supplied window contains **no** license header, SPDX tag, or copyright lines; blob-level metadata is absent from the data.
- "DemonCore-Legion" naming and TrinityCore-style script patterns are *contextual* hints only — **not** evidence of provenance or terms.
- Any LICENSE file elsewhere in the tree is **not** part of this window and was not read. **License metadata ≠ clearance.** Treat redistribution/modification as unlicensed until a verified license grant is located and reviewed.

## 4. Compatibility gaps

1. **API era:** `AuraEffectCalcAmountFn` / `AuraEffectAbsorbFn` / `DamageInfo` hooks match a Legion-era core. Newer cores (10.x+) renamed/restructured absorb hooks — rebase risk at L511–512.
2. **Magic constant (L499):** breaks data-driven parity with any upstream revision that scales the base from SpellInfo.
3. **Narrowing cast (L501):** may warn under `-Wconversion`/`-Wfloat-conversion`-style CI.
4. **Unqualified hooks (L496, L504):** weakens compile-time signature enforcement vs. L483/L489/L509.
5. **Unused variable (L498):** may trip `-Wunused-variable` in strict CI.

## 5. Proposed isolated boundary tests (no gameplay changes)

- **T1 (H1):** register a fixture SpellInfo for this aura with Effect 0 removed; assert load behavior (graceful reject vs. crash).
- **T2 (H2):** drive an absorb tick with a null/removed caster; assert no dereference.
- **T3 (H3):** Strength value with a fractional part; assert amount rounding direction.
- **T4 (H4/H5):** vary base SpellInfo values; assert whether output tracks data or stays pinned to the constant.
- **T5 (H6):** single hit larger than the computed pool, and a sequence of hits summing past the pool; assert cap enforcement and no over-absorb.
- **T6 (H6):** zero-damage and 100%-absorb-percentage boundary; assert no division/NaN path.
- **T7 (H7):** rebase against a target framework revision and confirm both hooks still bind (compile + hook-invocation probe).
- **T8 (H8):** non-player caster; assert base-only amount is intentional against a written spec.

## 6. Acceptance statement

All claims above cite the supplied blob/line numbers; hypotheses are labeled as such; no code was reproduced and no native gameplay change is proposed. Full integration evidence (build, runtime, license grant) is required before any defect is confirmed or any patch is authored.