# DC-D96 Arcanist

Unverified candidate findings from limited excerpts.

# Read-only class audit — window 272–316

**Path:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_hunter.cpp`
**Pinned blob:** `80ed88067b67de0d3616b6eb468d7a305ce3a296`
**Scope:** lines 272–316 only. Not a complete audit; lines <272 and >316 were not supplied and are not assessed.

## What the window actually contains (evidence)

- **272–278:** tail of a handler that sums `auraEffect->GetAmount()` with an optional aura `197047` (`Furious Swipes`, `EFFECT_0`) and passes the result to a custom cast on `pet` (spell `118455`).
- **282–291:** registration of `AfterCast` via `SpellCastFn` and factory returning a fresh script instance (lines 284, 290).
- **294–316:** `spell_hun_ancient_hysteria` loader for spell `90355`; `RemoveInvalidTargets` iterates the target list, converts each entry with `ToUnit()` (line 310), and queues for removal any unit already carrying one of seven hardcoded auras: `95809, 57723, 57724, 80354, 160455, 146555, 178207` (line 312).

## Safety hypotheses (unverified — NOT confirmed defects)

| # | Hypothesis | Evidence | Why unverified |
|---|---|---|---|
| H1 | `auraEffect` (line 273) or `pet` (line 277) may be null at deref/cast time | both identifiers used inside the window; neither declared in it | declaration and guard conditions lie outside lines 272–316 |
| H2 | `itr` in the range-`for` (line 308) could be a null `WorldObject*`, making `itr->ToUnit()` (line 310) a null deref | loop body 308–316 | callers of `RemoveInvalidTargets` and list construction not in window |
| H3 | `removeList` may be erased while `targets` is still being iterated, or not erased at all | `removeList` filled 306–315; erase step would be ≥317 | post-window lines missing |
| H4 | the aura filter at line 312 may be incomplete/overbroad for this build (behavioral, not safety) | seven literal spell IDs | no authoritative aura table supplied |

**No defect is asserted.** Each hypothesis requires the adjacent source and runtime tracing to confirm or reject.

## Compatibility gaps

- Hardcoded spell/aura IDs (274, 277, 294, 312) with no named constants — build-specific, drift-prone across core revisions.
- API surface assumed: `SpellScriptLoader`, `AfterCast`, `SpellCastFn`, `CastCustomSpell(..., float*, NULL, NULL, bool)`, `ToUnit()`, `HasAura(uint32)`, `GetAuraEffect(id, eff)`. Signatures may differ in other TrinityCore-derived revisions.
- `NULL` at line 277 instead of `nullptr` — style only, but signals pre-C++11-era code carried forward.
- Legion-era window; retail behavior is explicitly out of scope and not inferred.

## Isolated boundary tests (no native gameplay changes)

1. Target list containing: null pointer, non-unit `WorldObject`, unit with each of the seven auras individually, unit with none → expect no crash, correct removal set, list fully consumed.
2. `90355` cast on a target already under `95809`/`80354` etc. → target excluded exactly once (no duplicate erase).
3. Beast-cleave path with `Furious Swipes` present/absent, and with a null/absent pet → confirm guard behavior (requires H1 context).
4. After-cast ordering test: confirm `AfterCast` fires once per cast and the custom spell applies exactly once.
5. Compile-time gate: build against the pinned core to confirm all assumed API signatures (addresses the compatibility gaps directly).

## License

No license file, NOTICE, or donor README was supplied with this window. License metadata (if any exists upstream) is **not clearance**. Redistribution/modification status for this file and the overall tree is **uncertain and unresolved** — obtain and read the repository's actual license text before any downstream use.