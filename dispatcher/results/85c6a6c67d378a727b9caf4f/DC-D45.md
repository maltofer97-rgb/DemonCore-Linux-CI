# DC-D45 Arcanist

Unverified candidate findings from limited excerpts.

## Scope
Read-only inspection of a single pinned window (lines 192–236) of `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_paladin.cpp` @ `e203708a756984d8ebb4e2942bf8bb2279e32e13`. Not a complete audit; enclosing functions, symbol definitions, and most of the AreaTrigger body lie outside the window.

## In-window evidence

**A. Shield of the Righteous aftercast hook (193–205)**
- 193: reads aura effect `RighteousProtector`, `EFFECT_0`.
- 195: builds a negative `int32` from `GetAmount() * float(IN_MILLISECONDS)` — float→int32 conversion with no visible clamp; magnitude/sign depend on DBC amount, which is not in-window.
- 196–197: reduction applied only when `caster->ToPlayer()` is non-null; target chosen via `HasSpell(HandOfTheProtector)` falling back to `LightOfTheProtector`. No visible check that the fallback spell is actually known, nor that a charge cooldown exists.
- 202–205: `Register()` wires only `AfterCast`; no `CheckCast`/removal validation hook in-window.
- 208–211: script factory.

**B. Divine Tempest areatrigger (214–236)**
- 226: member `hasHealingStorm` declared; no reset visible in `OnCreate`.
- 227, 231: `targetGUID` cleared at `OnCreate` only; append/prune sites are outside the window.
- 233–236: caster null-checked; owner retrieved, body truncated at window end (236).

## Safety hypotheses (unverified — not confirmed defects)
1. **Charge-cooldown underflow/overflow (195, 197):** large aura amount or an already-zero charge cooldown could yield an out-of-range or negative charge value if `ModSpellChargeCooldown` does not clamp. Requires that method's implementation (outside window).
2. **Wrong/unknown spell targeted (197):** if a player knows neither `HandOfTheProtector` nor `LightOfTheProtector`, the fallback selects `LightOfTheProtector` unconditionally; behavior with an unowned spell ID is unknown.
3. **Sign sensitivity (195):** a negative `RighteousProtector` amount would invert the reduction into a cooldown penalty. DBC-dependent, unverified.
4. **Stale AI state (226 vs 231):** `hasHealingStorm` is not cleared in `OnCreate` while `targetGUID` is; if no other reset exists outside the window, state can persist across AreaTrigger instances/recasts.
5. **Unbounded `targetGUID` growth (227):** depends on append frequency outside the window.

No in-window line alone constitutes a reproducible defect; all five require out-of-window confirmation.

## Compatibility gaps
- `ModSpellChargeCooldown` is not a uniform API across TrinityCore-derived branches; presence here implies fork-specific core changes — porting this file to another pin will fail to compile or silently differ.
- `AreaTriggerScript`/`AreaTriggerAI` and `GetOwner()` usage vary by branch generation (6.x/7.x).
- `uint64` GUID storage (227) vs `ObjectGuid` in newer cores — divergence risk.

## License / provenance
- The supplied window contains no license header or NOTICE; donor README context was not supplied. License metadata (e.g., inferred GPL-family for Legion-era cores) is **not clearance** for reuse, redistribution, or retail-derived content. Treat licensing as **unresolved** pending file-header and repository-level verification outside this window.

## Proposed isolated boundary tests (no native gameplay changes)
| Test | Target line | Assertion |
|---|---|---|
| Aura amount = 0 | 195–197 | No cooldown delta |
| Aura amount maximal positive | 195 | No `int32` overflow; result clamped |
| Aura amount negative | 195 | Direction confirmed; no penalty inversion |
| Caster knows neither protector spell | 197 | No-op / no crash; no charge on unowned spell |
| Charge cooldown already 0 | 197 | Never negative |
| Caster non-player (minion/guardian) | 196 | Reduction skipped |
| AreaTrigger `OnCreate` twice / recast | 231, 226 | `targetGUID` cleared; `hasHealingStorm` state defined |
| Repeated target entry | 227 | Growth bounded |

Run these in an isolated harness or test realm with integration evidence before any native change.