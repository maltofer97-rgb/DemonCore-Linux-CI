# DC-D49 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Class Audit — `spell_shaman.cpp` (Heroism handler)

**Scope:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_shaman.cpp` @ `354cd3636d5076608767f9b546791e22ad13e284`, lines 286–330.
**Not a complete audit.** Single handler, single window, no runtime execution, no build, no donor diff. License metadata is not clearance.

## Observed native evidence

| Lines | Observation |
|---|---|
| 287–290 | Loader registered as `spell_sha_heroism`. |
| 296–301 | `Validate` checks only spell **57723** via `sSpellMgr->GetSpellInfo`; other hardcoded IDs (311, 311–311 region: 95809, 80354, 160455; 329: 57723) are **not** validated. |
| 303–324 | `RemoveInvalidTargets` drops targets already holding any of four auras (311: 95809, 57723, 80354, 160455). Removes via a second pass (319–323) rather than in-place iterator removal. |
| 309 | Non-`Unit` world objects pass through unfiltered (implicit acceptance). |
| 326–330 | `ApplyDebuff` unconditionally casts 57723 on `GetHitUnit()` when present (328–329), **after** the filter — assuming `ApplyDebuff` runs post-filter (framework ordering is not evidenced in this window). |

## Reproducible safety hypothesis (unverified)

**H1 — Validate/filter asymmetry:** `Validate` (298) gates on only one of five hardcoded spell IDs; if 95809/80354/160455 are absent or renamed in this build's SpellStore, the filter at 311 silently no-ops for that ID while the loader still registers, permitting reapplication where the design intent (evident from the four-way check) is to block it. **Hypothesis, not a demonstrated defect** — requires SpellStore inspection and framework call-order evidence.

**H2 — Stale-filter race:** If `ApplyDebuff` (326) executes without `RemoveInvalidTargets` (303) having run (e.g., different script hook invocation), the 311 filter provides no protection and 329 re-casts 57723 onto an already-debuffed unit. Ordering is **not verifiable from this window**.

**H3 — Non-unit targets:** Objects failing `ToUnit()` (309) are never screened; benign if the spell's target mask is unit-only — unverified without SpellInfo for the host spell.

## Defects vs. hypotheses

No confirmed defect is establishable from static reading of this window alone. H1–H3 are reproducible-to-test hypotheses. License: no `LICENSE`/NOTICE evidence in supplied data — **unclear**, treat as restricted until confirmed.

## Compatibility gaps

- Unknown Legion-branch `SpellScript` hook names/ordering (`RemoveInvalidTargets` vs `ApplyDebuff` registration) — not shown in window.
- Unknown whether the four aura IDs exist in this client's spell data.
- No donor README supplied in this window; no cross-version comparison possible.

## Proposed isolated boundary tests (no gameplay changes)

1. **T1 (H1):** Unit-test/bot harness — remove 95809 from SpellStore (mock), apply host spell to unit with 95809 active; assert target still receives 57723 (predicts H1 pass condition).
2. **T2 (H2):** Instrument hook order in a test build; invoke host spell on a unit already holding 57723; assert aura count/duration unchanged.
3. **T3 (H3):** Cast host spell with a non-unit in target list (if mask permits); assert filter behavior at 309.
4. **T4:** Negative control — unit with **no** prior auras must receive exactly one 57723 (326–329 baseline).

**Gate:** No native gameplay change without full integration evidence (SpellStore verification + hook-order tracing + T1–T4 results).