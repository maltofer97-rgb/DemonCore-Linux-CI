# DC-D35 Arcanist

Unverified candidate findings from limited excerpts.

# Read-only class audit: `spell_shaman.cpp` (partial window)

**Scope note:** Not a complete audit. Only supplied window lines 184–228 at blob `354cd3636d5076608767f9b546791e22ad13e284` was inspected. No build, no execution, no retail comparison.

## Path / provenance
- Path: `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_shaman.cpp`
- Blob: `354cd3636d5076608767f9b546791e22ad13e284`
- Lines examined: 184–228
- No donor README or license file was supplied for this window; no license metadata present in the data at all.

## Native evidence observed
1. **Lines 184–191** (`spell_sha_healing_rain_AuraScript::OnRemove` body, inferred): reads `caster->m_SummonSlot[17]`, then `GetMap()->GetCreature(...)` and `DespawnOrUnsummon(500)`.
2. **Line 188**: `GetCreature` result used directly in an `if (Creature* summon = ...)` — null-guarded, no deref of null.
3. **Line 196**: hook registration `OnEffectRemove += ... EFFECT_1, SPELL_AURA_PERIODIC_DUMMY, AURA_EFFECT_HANDLE_REAL`.
4. **Lines 211–226** `EarthenPowerTargetSelector`: `operator()` returns `true` (filter-out) for non-units and for units lacking `HasAuraWithMechanic(1 << MECHANIC_SNARE)`; returns `false` for snared units. Bit-shift on an enum constant — see compatibility gap below.
5. **Line 194–208**: standard `Register` / `GetAuraScript` / `GetSpellScript` overrides; `spell_sha_bloodlust` begins at line 228 (window boundary).

## Safety hypothesis (specific, reproducible, UNVERIFIED)
**H1 — stale summon-slot index reuse:** If `m_SummonSlot[17]` holds a non-zero but stale index after the referenced creature was already destroyed or reused by another spawn, `GetCreature` may return a different, unrelated creature, and `DespawnOrUnsummon(500)` at line 189 would despawn it. 
- Status: **hypothesis, not a demonstrated defect.** The window does not show how `m_SummonSlot[17]` is written, cleared, or whether indices are generation-tagged.
- Reproducibility condition: requires observing a healing-rain aura removal where slot 17 points at a recycled index.

**H2 — selector semantics inversion (context only):** `EarthenPowerTargetSelector` returns `true` for "reject" style predicates. Whether this matches the caller's `SelectTarget` convention (accept vs. reject) cannot be determined from this window. **Unverified.**

## Actual defects found in window
- **None confirmed.** Line 188 is null-safe; no unchecked deref, no integer overflow, no unbounded loop in range.

## Compatibility gaps
- `1 << MECHANIC_SNARE` (line 221) assumes `MECHANIC_SNARE` fits in the bitmask width used by `HasAuraWithMechanic`. In TrinityCore-derived trees the mechanic mask is typically 64-bit; if this fork narrowed it to 32-bit or changed `HasAuraWithMechanic` to a direct enum compare, the bit-shift silently changes meaning. **Version-specific; unverified against this tree's headers (not supplied).**
- `AURA_EFFECT_HANDLE_REAL` and `SPELL_AURA_PERIODIC_DUMMY` hook signatures vary between 3.3.5 / 6.x / 7.x (Legion) cores; cannot confirm the registration at line 196 matches this tree's `AuraEffectRemoveFn` arity without headers. **Unverified.**
- `DespawnOrUnsummon(500)` timing unit (ms) and whether it's "despawn after delay" vs "despawn then respawn" differs across forks. **Unverified.**

## License uncertainty
No license text, SPDX header, or README was supplied for this path. **License metadata is not clearance**; redistribution or derivative use of this file is unresolved. No donor README available for comparison.

## Proposed isolated boundary tests (no native gameplay changes)
1. **Slot-staleness test (H1):** Unit-test harness: populate `m_SummonSlot[17]` with (a) 0, (b) valid live creature, (c) index whose creature was destroyed but slot not cleared, (d) index recycled by an unrelated spawn. Assert `OnRemove` only despawns in case (b). Requires a test double for `GetMap()->GetCreature` — boundary only, no script edit.
2. **Selector truth-table test (H2):** Drive `EarthanPowerTargetSelector::operator()` across `{null worldobject, non-unit, unit without snare aura, unit with snare aura, unit with snare via mechanic 1<<k for each k in 0..31}`. Record output; compare against the documented accept/reject convention of the caller (caller not in window — must be supplied first).
3. **Bit-width test:** Assert `HasAuraWithMechanic(1 << MECHANIC_SNARE)` resolves for each mechanic value in this tree's enum; catches silent truncation if the mask type narrowed.
4. **Hook-signature compile test:** Build only the translation unit against the tree's headers to verify line 196 registration arity.

## Explicit non-claims
No code was copied or reproduced; no retail behavior inferred; no gameplay change proposed or applied. Findings 1–5 are observations of the supplied text only. H1 and H2 remain hypotheses pending the tests above and additional source context (slot writer, caller of the selector, headers).