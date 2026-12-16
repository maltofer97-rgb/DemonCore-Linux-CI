# DC-D76 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Audit Report — `spell_shaman.cpp` (lines 444–488)

**Scope:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_shaman.cpp` @ blob `354cd3636d5076608767f9b546791e22ad13e284`, lines 444–488 only. Read-only inspection; no native changes proposed. Not a complete audit — windows outside 444–488 (including `Register()` for `spell_sha_cloudburst_heal`), `SpellInfo`/`SpellScript` definitions, and spell DB rows for 157503 were **not supplied** and are therefore unverified.

## Classes under review
- `spell_sha_cloudburst_totem_AuraScript` (AuraScript): proc/remove hooks on `EFFECT_0`, `SPELL_AURA_DUMMY` (lines 453–457); storage block at 444–450.
- `spell_sha_cloudburst_heal` (SpellScript): target filtering + division at 468–488.

## Reproducible safety hypotheses (distinguished by status)

**H1 — Healing non-conservation via integer division (verified from code semantics; defect status depends on unstated spec).**
Line 488 divides `GetHitHeal()` by `targetCount` with integer arithmetic. Whenever stored heal `H` is not divisible by `N = targetCount`, total delivered = `N × floor(H/N) < H`. The class comment (466–467) asserts healing is "divided evenly"; the code cannot do so for non-divisible `H`. This is a deterministic, boundary-reproducible discrepancy. Whether it is a *defect* depends on the intended rounding rule, which is not evidenced in-window.

**H2 — Divisor/recipient mismatch (unverified hypothesis).**
`CountTargets` (474–483) removes full-health and null/non-unit entries and stores `targets.size()` (482), but does not account for targets that later absorb, resist, or otherwise receive no effective heal in `HandleHeal` (485–488). Each such target still consumed a divisor slot → further under-delivery. Requires spell-effect and hit-chance data not in window.

**H3 — Missing/out-of-order hook binding (unverified, cannot clear).**
`Register()` for `spell_sha_cloudburst_heal` is **not in the supplied window**. If `CountTargets` is never bound (or bound after the heal effect), `targetCount` remains 0; the guard at 487 then skips division entirely and every recipient receives the full `GetHitHeal()` — reproducing the duplication the 466–467 comment claims to fix. Cannot be confirmed or denied from lines 444–488.

**H4 — `Effects[EFFECT_1]` access at line 448 (unverified).**
`GetSpellInfo(157503)` is null-checked (445–447), which is sound. However, there is no check that effect index `EFFECT_1` exists or has a non-none `EffectId` before `CalcValue(caster)`. If this fork's `SpellInfo::Effects` is a fixed-size array, this is in-bounds but may silently yield a meaningless base value; if it is a dynamically sized container, it is an out-of-bounds read. Definition not supplied → gap, not a confirmed defect.

**H5 — Nullability of `aurEff` (unverified).**
Line 448 dereferences `aurEff` without an in-window null guard; provenance (proc hook) not shown. Standard TC-style hooks pass a valid `AuraEffect`, but this cannot be cleared from the window.

**H6 — Signedness of the division (unverified).**
`targetCount` is `uint32` (472, 482). If `GetHitHeal()` is signed in this fork, the mixed-sign promotion at 488 would convert a negative hit-heal to a huge unsigned value. Type of `GetHitHeal()` not supplied → gap.

**Observed guard (positive evidence):** line 446 rejects missing spell info and totem casters before the cast at 449; line 487 guards against division by zero. No crash-level defect is demonstrable from this window alone.

## License uncertainty
- No license header, `NOTICE`, or provenance statement appears in the supplied window. **No donor README was supplied**, so no donor-context comparison was possible.
- DemonCore is presumably a Legion-era TrinityCore-lineage fork (typical upstream: GPL-3.0-or-later), but lineage and any modified licensing are **unverified**. License metadata — including any SPDX tag elsewhere in the repo — is **not clearance**. Treat the file as license-encumbered pending explicit verification of the tree's actual license grant and redistribution obligations.

## Compatibility gaps
- **Spell data:** Presence and values of `Effects[EFFECT_1]` for 157503 in this build's spell DB are unverified (H4).
- **Hook API:** `CountTargets`'s `std::list<WorldObject*>&` signature and `OnTargetSelect`/`SetHitHeal` availability must match this fork's script API; divergence from upstream TC 7.x is possible and unchecked.
- **Retail parity:** Not assessed — no inference of retail Cloudburst behavior was made, per scope.
- **Build window:** Only lines 444–488 were reviewed; surrounding context (function entry, `aurEff` origin, class registration) is missing.

## Proposed isolated boundary tests (no gameplay changes)
1. **Conservation test (H1):** Drive `HandleHeal` with synthetic hit-heal values `H ∈ {1, N−1, N, N+1}` and `N ∈ {1, 2, 3, 7}`; assert `Σ delivered` equals the documented rule (exact `H`, or explicitly specified rounding). Fails today whenever `H mod N ≠ 0` if exact conservation is the spec.
2. **Zero-target path (H3):** All targets at full health → assert target list is empty, no hits occur, and no division executes; separately assert (via script-registration introspection after load) that `spell_sha_cloudburst_heal` has both target-selection and effect handlers bound.
3. **Spell-data validation (H4):** Post-load assertion over spell 157503: log/fail if `Effects[EFFECT_1]` has a none/null effect id.
4. **Null-input test (H5):** Invoke the proc path with a null `aurEff` under a test harness; assert defined no-op behavior.
5. **Immune/resist target (H2):** One counted target made immune; assert delivered total matches either recipient count or stored heal per chosen spec.

**Conclusion:** One code-semantic fact is established from the window (line 488 cannot conserve healing for non-divisible inputs); H2–H6 remain unverified hypotheses, not confirmed defects. No native gameplay change is justified without full integration evidence (hook registration, spell DB row, and `SpellInfo`/`SpellScript` definitions).