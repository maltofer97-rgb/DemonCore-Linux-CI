# DC-D18 Sentinel

Unverified candidate findings from limited excerpts.

## Independent adverse review

### 50462 — Anti-Magic Shell raid-member aura

**Pinned source:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_dk.cpp` at blob `aedf2dbb3fbbb7f85bc892c4111aace7bb7dc888`.

**Confirmed from supplied source**

- The script is explicitly identified as spell `50462`: `spell_dk.cpp:342-346`.
- It registers effect `0` as `SPELL_AURA_SCHOOL_ABSORB`: `spell_dk.cpp:371-374`.
- Its calculated absorb amount is hard-coded to `-1`: `spell_dk.cpp:360-364`.
- On absorption, it computes a percentage of incoming damage using `absorbPct` loaded from the spell’s effect value: `spell_dk.cpp:352-358, 366-369`.

**Not confirmed**

- The supplied evidence does **not** include the SQL binding that assigns spell `50462` to this script, nor the corresponding `SpellInfo`/DB2 values. Therefore, the requested **26972 binding** and spell-`26972` `SpellInfo` verification are not established by this excerpt.
- Reachability of the legacy raid aura is not established. The C++ class alone does not prove that the spell is castable, that its aura is created for a raid member, or that this script is loaded in a live Playerbots path.
- There is no implemented finite absorb budget. `amount = -1` appears unlimited, but that observation is not proof of runtime semantics.
- Repeated magical hits are not demonstrated. The percentage calculation is visible; interaction with successive absorb events, internal absorb accounting, and magical-damage classification is not.

**Required reproducible cases before acceptance**

1. A normal player casts the relevant spell and records the applied aura, target, initial amount, and behavior after one magical hit.
2. Playerbots casts the same spell against a raid member and records whether the aura is applied.
3. Apply at least two finite magical hits and record damage, absorption, and the aura after each hit.
4. Record whether non-magical or otherwise ineligible damage follows the same path.
5. Include the exact pinned SQL row, `SpellInfo` fields for `26972`, and client/server spell record.

**Assessment:** The hypothesis that the aura may have no finite budget is plausible from `spell_dk.cpp:360-369`, but runtime reachability, the `26972` linkage, and behavior under repeated hits remain unverified.

---

### 98020 — Spirit Link

**Pinned source:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_shaman.cpp` at blob `354cd3636d5076608767f9b546791e22ad13e284`.

**Confirmed from supplied source**

- Target selection removes every non-player object: `spell_shaman.cpp:86-95`.
- The selected target set is registered for effect `0`, target `TARGET_UNIT_CASTER_AREA_RAID`: `spell_shaman.cpp:119-122`.
- After casting, the script iterates the spell’s unique target list and resolves each target GUID through `ObjectAccessor::GetUnit`: `spell_shaman.cpp:96-107, 111-114`.
- A successfully resolved member contributes `GetHealthPct()` to the sum, but the divisor is always the **entire unique target-list size** times 100: `spell_shaman.cpp:104-110`.
- Successfully resolved members are assigned health from the computed value multiplied by their maximum health: `spell_shaman.cpp:111-115`.

**Target-resolution failure confirmed**

Yes. The numerator excludes GUIDs that fail `ObjectAccessor::GetUnit`, while the denominator includes them. Consequently, unresolved selected targets lower the computed health percentage rather than being excluded from both sides. This is a concrete candidate-set mismatch.

**Not confirmed**

- The excerpt does not show whether the target-selection framework performs additional alive, phase, range, visibility, or raid-group checks before `RemoveInvalidTargets`.
- It does not show how `GetUniqueTargetInfo()` relates to the target list after selection or whether it can contain stale, failed, or duplicate entries.
- It does not establish any retail Spirit Link formula. The implemented arithmetic must not be described as retail-accurate.
- The final health assignment truncates to `uint32`; the supplied excerpt does not establish the expected rounding rule or whether assignment semantics introduce other effects.
- There is no explicit filter here for dead units, phase mismatches, or group membership. Whether such filtering occurs elsewhere is unknown.
- Player and Playerbots cast paths are not demonstrated by this excerpt.

**Required reproducible cases before acceptance**

1. Normal player cast: record the selected target GUIDs, resolved GUIDs, health percentages, computed divisor, and resulting health.
2. Playerbots cast: repeat under the same controlled setup and compare target selection and outcomes.
3. Force one selected GUID to fail resolution; verify that it contributes to the divisor but not the numerator.
4. Include a dead or otherwise invalid raid member and document the exact framework-level filtering result.
5. Exercise phase/group eligibility and duplicate-target behavior where supported.
6. Use health values that expose truncation and rounding boundaries.

**Assessment:** The candidate-set mismatch is supported directly by `spell_shaman.cpp:104-110`. Broader target filtering, rounding expectations, and runtime equivalence between player and Playerbots casts remain unresolved.

## License uncertainty and compatibility gaps

- The supplied blobs and project name do not establish the repository’s license text; redistribution or reuse status is therefore **not verified**.
- Compatibility with the referenced `26972` spell record and the modern client is **not demonstrated** by the C++ excerpt.
- Missing SQL/DB evidence prevents confirmation of script bindings, effect values, aura durations, target masks, and runtime registration.
- Historical Wowhead or Blizzard material would be supporting context only; it cannot supply modern retail values, establish this legacy client’s behavior, or prove Playerbots reachability.

## Acceptance status

**Not ready for a gameplay Draft PR.** The Spirit Link denominator mismatch is a source-supported defect hypothesis, while 50462 reachability, `26972` binding/`SpellInfo`, finite-budget behavior, repeated-hit behavior, and player/Playerbots equivalence still require pinned evidence and reproducible tests. An independent Sentinel review remains required before any gameplay Draft PR.