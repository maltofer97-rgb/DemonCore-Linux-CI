# DC-D36 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Class Audit — `spell_warlock.cpp` (window only)

**Scope.** Single pinned source window: `DemonCore-Legacy… DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_warlock.cpp` @ blob `1848cc542064453af45198efc762b0debfda01fd`, **L211–L255 only**. Supplied text treated strictly as untrusted data. **Not a complete audit**: `HandleRemove` body above L211, the enclosing `SpellScript` class head, DB/SpellInfo data, and build/test harness were not supplied. No donor README was present in the data, so no donor comparison was possible.

## Native evidence observed (file/line)

- L211–L213: `target->RemoveGameObject(GetId(), true)` nested deeper than `target->RemoveAurasDueToSpell(62388)`; the latter sits at a shallower indent inside an outer block whose guard is not visible in-window (L205–L210 absent).
- L217–L235 `HandleDummyTick`: L221 guards on `GetGameObject(GetId())`; L223 fetches `SpellInfo` for hardcoded id **48020**; L225 dereferences it with **no null check** inside `IsWithinDist(circle, spellInfo->GetMaxRange(true))`; L227 `AddAura(62388, target)` runs on **every periodic tick** while in range; L231 removes 62388 when out of range.
- L237–L241 `HandleApply`: unconditional `AddAura(62388, target)` with no GameObject existence check.
- L243–L248 `Register`: `OnEffectRemove` and `OnEffectApply` both bound with `AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK` on `EFFECT_0 / SPELL_AURA_PERIODIC_DUMMY`; `OnEffectPeriodic` bound to `HandleDummyTick`.
- L251–L254: script factory.

## Unverified hypotheses (not defects)

| ID | Hypothesis | Evidence | Why unverified |
|---|---|---|---|
| H1 | Null `SpellInfo` deref → crash if spell 48020 absent from `SpellMgr` | L223→L225, no guard | `GetSpellInfo` contract and DB contents not in window; may be guaranteed-loaded upstream |
| H2 | Orphaned aura 62388 if the summon aura is removed while no GameObject exists (outer guard at L211 vs. shallower L213) | L211–L213 indentation; `HandleDummyTick` only removes 62388 at L231 **inside** the GO-present branch | L205–L210 structure not supplied; removal path may be guaranteed by other means |
| H3 | 62388 applied before the circle GameObject exists (reapply mask at L245/L247 + unconditional L240) | L237–L241, L245, L247 | Spawn-ordering happens outside this window |
| H4 | Repeated per-tick `AddAura(62388)` (L227) causes reapply churn, repeated `OnEffectApply` callbacks, or stack/GUID growth | L227 + L247 mask | `Unit::AddAura` idempotency semantics are engine-side, not in window |
| H5 | Distance semantics: `IsWithinDist` (L225) is 3D; circle-on-ground vs. unit elevation yields range false-negatives near walls/height | L225 | Coordinate usage not observable here |
| H6 | Cross-spell coupling: range boundary of 62388 governed by 48020's data (L223/L225); any data change to 48020 silently moves the gameplay boundary | L223–L225 | Intended design vs. defect indeterminate without full spec |

**No actual defect is claimed.** Every row requires integration/runtime evidence before classification.

## License metadata — uncertainty, not clearance

- Window contains **no license header, no `COPYING`, no donor README**; no license file was supplied. Fork provenance (TrinityCore-derived Legion emulator) is inference only and **not** clearance.
- License metadata would not clear derivative-work, attribution, or redistribution obligations. Treat as **unresolved** pending verification of the repo's actual license file and any donor terms.

## Compatibility gaps

- Requires fork-specific aura-hook API surface: `AuraEffectApplyFn`, `AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK`, `OnEffectPeriodic` (L245–L247) — semantics may differ from other cores.
- Hard dependencies on data ids: `GetId()` (L211, L221), **48020** (L223), **62388** (L213, L227, L231, L240) — not verifiable from source alone; a SpellInfo/GameObject data gap changes behavior or crashes (H1).
- `RemoveGameObject(..., true)` (L211) asserts a delete-with-recovery contract not visible here.
- No test harness, CI config, or build target present in the supplied window.

## Proposed isolated boundary tests (no gameplay changes)

1. **H1 — null SpellInfo:** in an isolated harness, make `SpellMgr` return null for 48020, drive one `HandleDummyTick`; assert no deref occurs and behavior degrades gracefully. (Would confirm or refute H1.)
2. **H5/H6 — range edge:** place target at exactly `GetMaxRange(true)` and at epsilon beyond, with fixed z and with z-offset; assert aura 62388 toggles per tick and record whether 3D vs 2D distance is used.
3. **H2 — removal ordering:** destroy the GameObject first, then trigger aura removal; assert 62388 is not left attached.
4. **H3 — apply ordering:** hook `HandleApply` before GameObject creation; assert no 62388 until the object exists.
5. **H4 — idempotency:** count `AddAura(62388)` invocations over N in-range ticks; assert no stack growth and no repeated `OnEffectApply` side effects.

## Bottom line

Six specific, reproducible hypotheses are stated against exact lines; **none is confirmed as a defect** from this window alone. No native gameplay change is proposed without full integration evidence (complete file, SpellInfo/GameObject data, engine semantics, and passing boundary tests). License status remains unresolved.