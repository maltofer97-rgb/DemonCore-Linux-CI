# DC-D20 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Class Audit — `spell_rogue.cpp` (Blade Flurry handler)

**Scope:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_rogue.cpp`, blob `7ddb6fa85481beea6f1cf867a0d90e02d61db20d`, lines 295–339 only. Not a complete audit; no gameplay changes proposed or made. Donor README: not present in supplied data — no comparison performed.

---

## 1. License / Provenance
- **Uncertain.** No license header or license file appears in the supplied window, and no donor README was supplied. License metadata elsewhere in the repository tree is not clearance. Treat as unlicensed-for-redistribution pending explicit verification of the tree's license grant.

## 2. Safety Hypotheses (unverified — NOT confirmed defects)

| # | Location | Hypothesis | Why unverified |
|---|---|---|---|
| H1 | L306–307 | `GetDamageInfo()` result is dereferenced twice with no null guard; a null return would crash the proc path. | API contract for `ProcEventInfo::GetDamageInfo()` not in supplied window. |
| H2 | L315 | `Effects[2]` and `GetSpellInfo()` are dereferenced without bounds/null checks. A spell row with fewer than three effects (or a null effect slot) yields OOB/null deref. | Depends on DB2/DBC data for this build; data not supplied. |
| H3 | L316–319 | `percent` is unclamped; a negative or very large amount from aura 226318 yields negative/overflow-scaled custom damage passed to the damage spell. | Aura magnitude ranges unknown. |
| H4 | L301 | `GetActor()` / `GetTarget()` dereferenced without null guards before GUID comparison. | Nullability depends on aura-script dispatch guarantees, not shown. |
| H5 | L321–326 | No recursion/re-entry guard around `CastCustomSpell` in the proc loop; if spell 22482's damage can itself satisfy this aura's proc condition, a proc chain or unbounded target fan-out could occur. No target-count cap or per-tick budget visible. | Proc flags on 22482 unknown. |
| H6 | L323 | Primary target removal is pointer-identity based; if the list contains a different representation of the primary victim, the original target may be struck twice. | `GetAttackableUnitListInRange` semantics not in window. |
| H7 | L309 | Zero and DOT damage are excluded, but absorb/split/redirected damage handling is not visible; possible double-count or missed-exclusion. | Damage-class taxonomy of this core not supplied. |

## 3. Compatibility Gaps (portability, not defects)
- **L316:** hard-coded spell ID `226318` (Shivarran Symmetry).
- **L326:** hard-coded spell ID `22482` with `nullptr` extra-data args.
- **L315:** hard-coded effect index `2`.
- **L322:** hard-coded radius `5.0f` (may diverge from spell range data).
- **L332:** registration pinned to `EFFECT_0` / `SPELL_AURA_MOD_POWER_REGEN_PERCENT` — if a different build's spell row uses another aura effect for effect 0, the script registers as a silent no-op (no error).
- These IDs and effect mappings are Legion-era literals; they do not transfer to other branches without data verification. No retail behavior inferred.

## 4. Proposed Isolated Boundary Tests (no native changes)
1. **Null-return harness:** inject a proc event whose damage-info accessor returns null → observe H1/H4 behavior.
2. **Spell-data fixture:** load the aura spell with only 2 effects (and with a null effect slot) → observe H2.
3. **Percent sweep:** aura 226318 absent / amount 0 / negative / large-positive → observe H3 output sign and magnitude.
4. **Radius edge:** targets at 4.99 / 5.00 / 5.01 units; primary victim duplicated in list → observe H6.
5. **Proc-chain harness:** confirm whether 22482's damage re-enters this handler; measure fan-out with max hostile targets in range → observe H5.
6. **Damage-class matrix:** direct, DOT, absorb-covered, zero, split damage → confirm exclusion logic (H7).
7. **Registration smoke test:** confirm the aura script actually attaches on the target build (silent no-op check).
8. **`CanTriggerBladeFlurry() == false`** and actor≠target GUID cases → confirm early returns at L301–302, L312–313.

## 5. Verdict
No defect is confirmed from this window alone; all items above are hypotheses requiring the listed tests plus full integration evidence. Recommend **no native gameplay changes** until boundary tests and core-API contract verification are complete.