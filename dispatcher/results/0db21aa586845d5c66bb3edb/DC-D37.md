# DC-D37 Arcanist

Unverified candidate findings from limited excerpts.

# Read-only class audit — `spell_dk.cpp` (lines 188–232)

**Scope note:** Static reading of one supplied window only. No repo tree, DBC/SpellInfo data, ScriptNames registration table, or runtime was inspected. This is not a complete audit.

## Path / provenance
- File: `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_dk.cpp`
- Blob: `aedf2dbb3fbbb7f85bc892c4111aace7bb7dc888`
- Window: lines 188–232 (loader `spell_dk_festering_strike` 188–220; `spell_dk_pillar_of_frost` begins 222, truncated mid-`OnRemove` at 232)

## License uncertainty
- No license header, SPDX tag, or copyright notice appears anywhere in lines 188–232.
- No repository-level LICENSE or donor README was supplied with this window; per brief, license metadata (absent here anyway) would not constitute clearance.
- **Status: license provenance unverified for this file.**

## Observed code facts (textual, verifiable at cited lines)
1. **L200** — effect value obtained by indexing `GetSpellInfo()->Effects[EFFECT_2]` and dereferencing through the result, with no visible existence/null guard.
2. **L201, L206** — spell/aura IDs `207305` (Castigator) and `194310` are compile-time literals; no `GetSpellInfo()` lookup or validity check.
3. **L202** — crit test `IsCritForTarget(target)` is gated *inside* the aura lookup, and the base `count` from L200 is applied regardless of crit (L205–206).
4. **L205–206** — iteration count comes directly from `CalcValue(caster)`; no clamp/upper bound and no normalization of a negative value (negative ⇒ zero iterations).
5. **L206** — `CastSpell(..., true)` (triggered) issued synchronously inside an `OnEffectHitTarget` dummy handler for `EFFECT_2` (registration at L212).
6. **L196–198** — explicit null checks on caster and target are present (positive finding).
7. **L222–232** — Pillar of Frost aura script is only partially visible; no conclusion is possible for it.

## Specific reproducible safety hypotheses (unverified — not confirmed defects)
- **H1 (dereference):** A host spell binding this script whose `Effect 2` is absent or represented by a null `SpellEffectInfo` yields a null/OOB dereference at **L200**. Reproduce by invoking the handler against a SpellInfo variant with `EFFECT_2` removed and observing crash vs. graceful skip.
- **H2 (resource exhaustion):** An anomalously large or externally modified `CalcValue` at **L200** drives an unbounded triggered-cast loop at **L205–206** (main-thread stall / aura-application storm). Reproduce by injecting a large effect value at the boundary harness below.
- **H3 (logic gap, not memory safety):** If the dummy effect at `EFFECT_2` cannot carry a crit flag in this build, the Castigator bonus branch (**L201–203**) is dead code — the talent silently never contributes. Distinguishable from a defect only against real spell data.
- **H4 (reentrancy):** Synchronous triggered casts (**L206**) nested inside the parent spell's effect processing may mutate aura/spell state the parent iterator still references. Needs runtime confirmation.

## Compatibility gaps
- Legion-era hardcoded IDs (`207305`, `194310`) are build-specific; a build where Castigator's aura ID differs ⇒ silent no-op at L201 (fails safe) rather than a crash.
- Registration binds only `EFFECT_2` + `SPELL_EFFECT_DUMMY` (**L212**). If the pinned build places the dummy on a different effect index, the handler never fires (silent no-op).
- Donor README context: **not present** in supplied data; no cross-reference performed.

## Isolated boundary tests (proposed, no native gameplay changes)
| ID | Boundary | Expected if hypothesis false |
|---|---|---|
| T1 | Null caster / null target | No cast, no crash (L198 guard) |
| T2 | SpellInfo with `EFFECT_2` absent/null | Graceful no-op — falsifies H1 |
| T3 | `count` = 0, 1, 2, negative, large sentinel | Cast count equals clamped expectation — falsifies H2 |
| T4 | No Castigator aura | Base count unchanged (L201) |
| T5 | Castigator present, crit vs. non-crit | Bonus applied only on crit — falsifies H3 |
| T6 | Repeated handler invocation with overlapping aura state | No iterator/state corruption — falsifies H4 |
| T7 | Script-name binding + effect-index match against pinned SpellInfo | Handler fires; else log silent-skip |

**Disposition:** H1–H4 remain unverified hypotheses. The only textually certain weaknesses are missing bounds at L200/L205, hardcoded IDs at L201/L206, and the truncated Pillar of Frost window. No defect is confirmed; no gameplay change is recommended without full integration evidence.