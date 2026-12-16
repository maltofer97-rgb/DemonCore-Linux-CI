# DC-D82 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Class Audit — Holy Prism Effect Script (window only)

**Scope:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_paladin.cpp` @ `e203708a756984d8ebb4e2942bf8bb2279e32e13`, lines 702–746 only. Not a complete audit; everything below is bounded to this window. No native gameplay changes are proposed.

## 1. What the window actually shows (evidence)

| Lines | Evidence |
|---|---|
| 703–727 | Inner `SpellScript` class `spell_pal_holy_prism_effect_SpellScript` with `PrepareSpellScript` (705) |
| 707–721 | `HandleOnHit()` guard chain: caster → `ToPlayer()` (709), hit unit (711), then ID dispatch |
| 714–715 | ID `114862` → cast `PALADIN_SPELL_HOLY_PRISM_ENNEMIES`, triggered flag set |
| 717–718 | ID `121551` → cast `PALADIN_SPELL_HOLY_PRISM_ALLIES`, triggered flag set |
| 723–726 | Only `OnHit` handler registered; no other hook registered in this class |
| 729–732 | Loader's `GetSpellScript()` instantiates the inner class |
| 735–746 | Separate loader `spell_pal_holy_prism` (comment: `114165`) begins; its `HandleOnHit` at 745–746 is **truncated by the window** — not assessable |

## 2. Safety hypotheses (UNVERIFIED — not defects)

- **H1 — Null-caster deref (709):** `GetCaster()` is dereferenced before any null check. If the framework can deliver a null caster to `OnHit`, this is a crash path. Likely guaranteed non-null by the core, but **not evidenced in this window**.
- **H2 — Null `GetSpellInfo()` (714, 717):** dereferenced without a guard. Same status as H1.
- **H3 — Silent no-op for non-player casters (709–720):** an NPC/totem caster fails `ToPlayer()` and the entire handler exits with no dispatch, no log. Functional-silence risk, not memory unsafety.
- **H4 — Silent no-op for unlisted IDs (714–718):** no `else` branch; any bound spell ID other than `114862`/`121551` is dropped invisibly. Risk if the Legion build's spell data uses different/variant IDs — **requires DBC verification outside the window**.
- **H5 — Recursion via triggered cast (715, 718):** if either `PALADIN_SPELL_HOLY_PRISM_*` constant equals the ID handled here (or re-enters this loader), the triggered cast re-runs the handler. **Constants and script bindings are not in this window** — cannot confirm or refute.
- **H6 — `OnHit`-only registration (725):** if effect ordering in this build resolves the relevant effect before `OnHit`, dispatch timing may differ from donor expectations. Compatibility hypothesis only.

**No confirmed defect is present in this window.** H1–H6 are testable hypotheses requiring data outside lines 702–746.

## 3. License uncertainty

No license header, SPDX tag, or provenance notice appears anywhere in 702–746. Upstream lineage (GPL/AGPL family common to this codebase class) is **not evidenced here**. Per brief: license metadata is not clearance — redistribution/modification status remains **uncertain** pending a header-level and repository-level review outside this window.

## 4. Compatibility / completeness gaps

- Window truncates `spell_pal_holy_prism::HandleOnHit` at 746 — the `114165` loader's behavior is unknown.
- Loader-to-spell-script binding (scriptname registration) not visible; cannot confirm which spell IDs route to which class.
- API surface used (`ToPlayer()`, `GetSpellInfo()->Id`, `SpellHitFn`, `override`) is Legion-era shaped but **not validated against the pinned core's headers**.
- **Donor README: none supplied** for this window; no donor-vs-native comparison performed.

## 5. Proposed isolated boundary tests (no gameplay changes)

- **T1:** non-player caster invokes `114862`/`121551` handler → expect clean no-op, zero dispatched spells, no crash (tests H3).
- **T2:** null/removed hit unit at `OnHit` → expect no crash (tests 711 guard).
- **T3:** handler invoked with a non-listed spell ID → assert zero dispatch, and record whether silence is observable (documents H4).
- **T4:** assert `PALADIN_SPELL_HOLY_PRISM_ENNEMIES`/`_ALLIES` values differ from `114862`, `121551`, and `114165`, and that their script bindings do not return to this loader → rules out H5 (requires constants/registration outside window).
- **T5:** hostile vs. friendly hit unit → assert correct branch selection and that the triggered spell's own target filtering rejects mismatches.
- **T6:** effect-ordering probe comparing `OnHit` registration against this build's effect timeline (addresses H6).

All tests are harness-level; none require native gameplay modification. Promotion of any hypothesis to a defect requires the constants, bindings, DBC entries, and the truncated loader body cited above.