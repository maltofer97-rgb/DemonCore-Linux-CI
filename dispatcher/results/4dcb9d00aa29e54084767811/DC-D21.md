# DC-D21 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Class/Script Safety Report — Pinned Windows

**Scope:** Two exact blobs only. Not a complete audit. No code reproduced, no retail behavior inferred, no gameplay changes proposed.

---

## 1. Evidence Inventory

| Artifact | Path | Pin | Window |
|---|---|---|---|
| Rogue spell script | `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_rogue.cpp` | `7ddb6fa85481beea6f1cf867a0d90e02d61db20d` | L295–339 |
| Donor DB definitions README (context only) | `wowdev/WoWDBDefs/README.md` | `d2fc60751c19221c0eb90342c5d8d57952984e46` | L1–80 |

---

## 2. Specific Reproducible Safety Hypothesis (primary)

**H-1 (unverified): unchecked `Effects[2]` indexing at L315 may dereference a null or out-of-range `AuraEffect`.**
- L315 reads `GetSpellInfo()->Effects[2]->BasePoints` with no bound check on effect index and no null check on `Effects[2]`, while L332 registers the script on `EFFECT_0` only — i.e., registration does not guarantee the aura spell actually defines a third effect.
- This is a *hypothesis*, not a demonstrated defect: a crash requires the attached spell to have fewer than 3 effects on the pinned build, which the window does not show.

**Reproducible boundary test (isolated):** construct a harness aura whose spell declares 1–2 effects but still binds this `AuraScript`; invoke `OnProc`; assert either a graceful early return or a caught bounds failure. Inverse test: confirm the shipped spell for this script defines `Effects[2]`.

---

## 3. Secondary Unverified Hypotheses (window-local)

| ID | Evidence | Hypothesis | Status |
|---|---|---|---|
| H-2 | L301, L306: `GetActor()`, `GetTarget()`, `GetDamageInfo()` dereferenced; only `GetCaster()` is null-guarded (L297–299) | Null-deref if any accessor returns null on an unusual proc path | Unverified |
| H-3 | L306/L319/L326: `damage` is `float`; L326 passes `&damage` to `CastCustomSpell` | Type/width mismatch (float buffer vs expected integer param) — depends on API signature not in window; compile-time check advisable | Unverified; compatibility gap |
| H-4 | L315–319: `percent` is read from `BasePoints` and adjusted by an aura amount (L316–317); L319 does unsigned-looking scaling via `/100.f` | Negative or extreme `percent` yields negative/absurd splash damage | Unverified |
| H-5 | L322–326: 5.0f radius, `remove()` of only the action target, then cast on all remaining list entries | Self/neutral/stealth edge cases or over-broad target set, depending on `GetAttackableUnitListInRange` semantics (not in window) | Unverified |
| H-6 | L316 `226318`, L326 `22482`: hardcoded spell IDs with no build guard | Silent no-op or wrong behavior if IDs differ on the target build | Unverified; compatibility gap |

**Correct mitigations already visible in-window (positive evidence):** L309 excludes zero/DOT damage; L312 gates on `CanTriggerBladeFlurry()`; L304 requires a `Player` caster; L323 removes the originating action target before splash.

**No actual defect is confirmed by this window alone.**

---

## 4. Donor README — Context Only

`wowdev/WoWDBDefs/README.md` is unrelated to rogue spell logic; used only as donor context:
- L44 defines parser types (`int/string/float/locstring`); L46 shows upstream marks uncertain data with `?`; L50 requires `BUILD`; L78 asks contributors to verify ranges. **Contrast:** the spell window contains no analogous uncertainty markers for hardcoded IDs (H-6) or the `Effects[2]` index (H-1).
- L5: coverage starts at **7.3.5.26654**; L69 shows ranges exist down to 7.0.3.x but L20 notes `manifest.json` only lists modern DB2s (backfill pending).
- **Gap:** if the pinned DemonCore build is pre-7.3.5, DBDefs coverage for its DB2 layout is not established by this window.

---

## 5. License Uncertainty

- Neither window contains a `LICENSE`/COPYING header or SPDX marker (README L1–80 is purely format documentation).
- README L8 links C#/Python tooling but grants no terms in-window.
- **License metadata absence ≠ clearance.** Both artifacts remain license-unknown from these windows; no redistribution or derivative use should be assumed permitted.

---

## 6. Compatibility Gaps

1. **Build coverage:** DemonCore Legion-era spell IDs vs WoWDBDefs stated floor of 7.3.5.26654 (README L5, L20).
2. **API signature drift (H-3):** `CastCustomSpell` damage-parameter type cannot be verified from this window.
3. **Effect-index contract (H-1):** script assumes ≥3 effects on the bound aura spell; no in-window declaration confirms it.
4. **Magic-number coupling (H-6):** `226318`/`22482` unvalidated against the pinned client build.

---

## 7. Proposed Isolated Boundary Tests (no native gameplay changes)

1. **Effect bounds (H-1):** harness aura with 1 and 2 effects → assert graceful handling; confirm shipped spell's effect count.
2. **Null injection (H-2):** null actor / target / damage-info proc events → assert no crash.
3. **Percent extremes (H-4):** `BasePoints` = 0, negative, and aura amount at int32 extremes → assert bounded output.
4. **Range boundary (H-5):** targets at 4.99f / 5.00f / 5.01f, plus self in list → assert set membership.
5. **Negative gates (already coded):** DOT damage and `CanTriggerBladeFlurry()==false` → assert no splash cast (L309–313).
6. **Static type check (H-3):** compile-time assertion on `CastCustomSpell` damage parameter vs `float*`.
7. **Build lookup (H-6):** assert spell IDs `226318`/`22482` resolve on the target build; fail loudly otherwise.

**Gate:** none of these authorize native gameplay modification; any change requires full integration evidence beyond this window.