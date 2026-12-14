# DC-D61 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Class Audit — `spell_mage.cpp` (lines 342–386)

**Scope:** Supplied window only, `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_mage.cpp` @ blob `7e3cd9086c91dbd3ec6eeecf4d34064bffc6d887`. Not a complete audit. Donor README not present in this window; no retail behavior inferred; license metadata in this window: **none present** (license metadata ≠ clearance — no licensing conclusion can be drawn from the data supplied).

## Classes in window

| Class | Lines | Kind |
|---|---|---|
| `spell_mage_cold_snap` | 342–363 | SpellScript |
| `spell_mage_chilled` | 366–381 | AuraScript |
| `spell_mage_cone_of_cold` | 384–386 (decl only; body truncated by window) | SpellScript |

## Specific reproducible safety hypothesis

**H1 — Asymmetric charge-category restoration in Cold Snap (unverified, not a proven defect).**
Lines 351–352 remove cooldowns for four spells (Frost Nova, Cone of Cold, Ice Barrier, Ice Block), but lines 354–356 restore charge-category charges **only for Frost Nova** (guarded by `ChargeCategory != 0`). If Cone of Cold, Ice Barrier, or Ice Block carry a non-zero `ChargeCategory` in spell data, their charges would be left consumed after Cold Snap while their cooldowns are cleared. **This cannot be confirmed from this window** — it depends on DB/SpellInfo data not supplied. Hypothesis, not defect.

**H2 — Chilled/Bone Chilling reapply behavior (unverified).**
Line 379 registers `HandleApply` with `AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK`, and lines 372–374 cast the Bone Chilling buff only when applied/reapplied, never on removal. Whether this over-refreshes, under-stacks, or is correct depends on `SPELL_MAGE_BONE_CHILLING_BUFF` aura semantics (stacking/refresh rules), which are outside the window. Hypothesis, not defect.

**Observation (benign by design):** line 347–349 null-guards caster/`ToPlayer()`; line 374 uses triggered cast (`true`) on the caster unit — no obvious null-deref or self-target defect visible in-window.

## Compatibility gaps (signature/data dependencies, unverified across versions)

- `Player::RemoveSpellCooldown(uint32, bool)` — second-arg semantics (include category charges?) unspecified here.
- `Player::RestoreSpellCategoryCharges(uint32)` — existence/signature core-version dependent.
- `sSpellMgr->GetSpellInfo` return-null path handled (354), but `SpellInfo::Categories.ChargeCategory` layout is version-specific.
- `AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK`, `OnEffectHit`/`OnEffectApply`, `EFFECT_0`, `SPELL_EFFECT_SCRIPT_EFFECT` — registration macros differ across core generations.
- Constants `SPELL_MAGE_*` (351, 373–374) defined outside window; values and shared-charge-group membership unknown.

## Isolated boundary tests (no native gameplay changes proposed)

1. **H1 primary:** For each of the four spell IDs, seed a spent cooldown + (where SpellInfo reports non-zero) spent charge; trigger Cold Snap EFFECT_0; assert all four cooldowns cleared and charge levels restored for *every* spell with a charge category — expected current behavior: only Frost Nova charges restored. Divergence ⇒ H1 confirmed as defect candidate.
2. **Null caster / non-player caster:** script effect with no caster and with a non-`Player` caster ⇒ expect early return (348–349), no crash.
3. **Frost Nova `ChargeCategory == 0`:** expect restore block skipped (355), no assertion/error.
4. **H2 reapply:** apply → reapply Chilled while `SPELL_MAGE_BONE_CHILLING` present/absent; assert buff cast occurs only under the `HasAura` guard (373), and record refresh/stack delta for comparison against SpellInfo expectations.
5. **Register hook:** verify `HandleScript` binds only to `EFFECT_0`/`SPELL_EFFECT_SCRIPT_EFFECT` (361) — mismatch with SpellInfo effect 0 type ⇒ handler never fires (silent no-op, a testable failure mode).

## Verdict

No **actual defect** is provable from this window alone; H1 and H2 are **specific, falsifiable hypotheses** requiring spell-data and integration evidence before any gameplay-facing change. Evidence limited to cited lines; full-file and cross-file review not performed.