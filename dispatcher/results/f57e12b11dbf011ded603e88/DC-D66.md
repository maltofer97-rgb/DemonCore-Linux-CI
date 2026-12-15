# DC-D66 Arcanist

Unverified candidate findings from limited excerpts.

# Read-only class audit — spell_shaman.cpp @ 354cd363

**Scope:** Only lines 394–438 of `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_shaman.cpp` (blob `354cd3636d5076608767f9b546791e22ad13e284`). Not a complete audit; surrounding context (handlers above 394, `OnRemove`, effect definitions, proc masks, spell.dbc links) was not supplied.

## Native evidence (cited, in-window)

- L394–399: hardcoded summon slot index `17`; prior occupant read via `GetMap()->GetCreature(...)` and despawned with 500 ms delay (L396–397), then slot overwritten with the new GUID (L399).
- L396: `GetCreature` result is null-guarded by the `if`; L399 dereferences `summon` with no in-window null check.
- L404–413: `AfterCast` handler registered; `GetSpellScript()` returns a fresh instance.
- L426–438: Cloudburst Totem (157504) `OnProc` calls `PreventDefaultAction()` (L428), null/zero-guards `healInfo` (L430–432), then accumulates `healInfo->GetHeal()` into `GetEffect(aurEff->GetEffIndex())` via `ChangeAmount(old + heal)` (L437–438). Comment at L434–436 states the intent: store full effective-heal total; a later `OnRemove` (outside window) applies the DBC percentage once.

## Specific reproducible safety hypotheses (UNVERIFIED — not confirmed defects)

1. **H-ACCUM-overflow:** L437–438 adds raw healing into an aura-effect amount every proc with no clamp. If that amount is a fixed-width signed integer, sustained high-throughput healing could saturate/wrap, corrupting the release value applied at removal. **Unverified:** needs the effect amount type and OnRemove body.
2. **H-ACCUM-double-source:** If the proc mask admits heals not originating from the totem's owner, the stored total over-counts (comment L434–436 claims "all healing accumulated while the totem is active" without attribution filtering in-window). **Unverified:** proc mask is outside the window.
3. **H-INDEX-mismatch:** `GetEffect(aurEff->GetEffIndex())` (L437) silently drops accumulation if the proc arrives on an effect index with no storage effect (null-guarded, no else/log). **Unverified:** effect layout not supplied.
4. **H-PREVENT-default:** `PreventDefaultAction()` (L428) executes even before the healInfo guard, so default proc behavior is blocked on null/zero heals too; this may suppress dependent proc chains. **Unverified:** interaction with other scripts not in scope.
5. **H-SLOT-17:** L394/L399 use magic index 17; collision if another spell shares that slot, plus the500 ms delayed despawn (L397) leaves the old creature alive after the slot already points to the new one. **Unverified:** global slot ownership not in window; L399 `summon` nullity requires lines <394.

## Donor README comparison

No donor README or donor file was present in the supplied data; cross-referencing not performed. Per instructions, license metadata (absent in-window) is not clearance — file header/licensing was not observed and clearance is **unconfirmed**.

## Compatibility gaps

- Legion-branch script framework (`SpellScriptLoader`, `AuraScript`, `ProcEventInfo`) assumed; donor cores use different registration/proc APIs — portability untested.
- Accumulator-by-effect-amount pattern (L437) depends on this branch's `AuraEffect::ChangeAmount` semantics (does it trigger recalculation or client updates? unknown).
- `m_SummonSlot[17]` layout is core-version-specific.

## Proposed isolated boundary tests (no gameplay changes; boundary only)

1. Feed proc events with null `HealInfo`, zero heal, and normal heal → assert `PreventDefaultAction` behavior and no accumulation change.
2. Accumulate heals approaching the amount-type maximum → observe saturation/wrap at removal release.
3. Proc arriving on an effect index with no storage effect → confirm silent drop vs. crash.
4. Two rapid re-casts of the summon spell → assert slot 17 integrity and that the delayed (500 ms) prior summon cannot be double-referenced.
5. Removal/refresh of the aura while a heal proc is in flight → verify single percentage application, no double release.

**Status:** All five items are hypotheses requiring integration evidence; no native gameplay change is justified from this window alone.