# DC-D55 Arcanist

Unverified candidate findings from limited excerpts.

## Scope
Window reviewed: `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_dk.cpp` @ `aedf2dbb3fbbb7f85bc892c4111aace7bb7dc888`, lines 235–279 only. This is a partial view: the function containing line 235 begins before the window (its signature/handler registration at ≤234 is not visible), and no surrounding `#include`, DBC, or registration file is in scope. No donor README was supplied with this window. Not a complete audit.

## Observed structures (native evidence)
- **Pillar of Frost aura handler** — lines 238–248: `OnApply` grants and the preceding handler (tail visible at 235) revokes an `IMMUNITY_MECHANIC` / `MECHANIC_INCAPACITATE` immunity for spell id `51271`, gated by `ToPlayer()` (240, 235-tail). Both handlers bind to `EFFECT_FIRST_FOUND` / `SPELL_AURA_ANY` / `AURA_EFFECT_HANDLE_REAL` (246–247). Loader wiring at 251–254.
- **Purgatory (116888)** — lines 258–279: `OnRemove` on `EFFECT_0` / `SPELL_AURA_SCHOOL_HEAL_ABSORB` / `AURA_EFFECT_HANDLE_REAL` (279). Inside, `GetTargetApplication()->GetRemoveMode()` (271) is read; only `AURA_REMOVE_BY_EXPIRE` triggers a self-cast of `123982`, triggered flag set (272–273). Non-player targets short-circuit at 269.

## Safety hypothesis (reproducible, unverified)
**H1 — Immunity asymmetry on non-expiry removal paths / reapplication:** because apply and remove both key off `EFFECT_FIRST_FOUND` under `AURA_EFFECT_HANDLE_REAL`, any path where the aura applies without a matching `AURA_EFFECT_HANDLE_REAL` remove (aura replacement, target death, transport/aura cancel semantics) could leave a persistent `MECHANIC_INCAPACITATE` immunity on the player until relog. Conversely, double-`OnApply` without an interleaved remove could make the single `false` revoke at line 235 leave residual immunity. This depends on `Player::ApplySpellImmune`'s internal bookkeeping, which is **outside this window** — hypothesis, not a defect.

**H2 — Purgatory cast gating:** a self-cast occurs only on `AURA_REMOVE_BY_EXPIRE` (272–273). If the intended behavior also covers removal modes such as aura steal/dispel/death, the current filter is narrower than that intent; if not, the filter is correct. Intent cannot be established from this window — **unverified hypothesis, not a defect**.

**H3 — Null-application exposure:** `GetTargetApplication()` (271) is dereferenced without a null guard. Whether an `AuraApplication` is guaranteed present during `OnEffectRemove` for this effect binding is a framework invariant not visible here — **unverified**.

No lines in this window demonstrate an actual crash, leak, or gameplay deviation on their own.

## License status
No license header, `COPYING`, or README appears in the supplied window. The `DemonCore-Legion` path and API shape are consistent with TrinityCore/AzerothCore lineage (typically GPL-2.0), but **license metadata or naming is not clearance**; no donor text was provided here to compare. Treat licensing as **unknown/unverified**.

## Compatibility gaps
- Legacy loader style: `SpellScriptLoader` + `PrepareAuraScript` + `OnEffectApply/OnEffectRemove` macros and `AuraEffectHandleModes`. Newer cores may relocate or rename these (e.g., `AuraApplication` accessor changes, `EFFECT_FIRST_FOUND` availability) — requires target-core symbol verification.
- Hardcoded spell ids `51271`, `116888`, `123982` (235, 241, 257, 273) with no in-window DBC/`SpellInfo` presence check; missing spell.dbc entries would fail silently at load.
- `IMMUNITY_MECHANIC`/`MECHANIC_INCAPACITATE` enum and `AURA_REMOVE_BY_EXPIRE` semantics vary across forks.
- `EFFECT_FIRST_FOUND` + `SPELL_AURA_ANY` binding (246–247): if the aura gains additional effects upstream, only the first-found effect drives immunity toggling — behavior may diverge from a donor that binds per-effect.

## Proposed isolated boundary tests (no gameplay change without full integration evidence)
1. **Immunity lifecycle:** apply aura to player target → assert incap immunity present for 51271; remove → assert absent. Repeat with re-apply/re-remove cycles ×N; assert no residual immunity (H1).
2. **Non-player target:** apply aura to a non-player target → assert no immunity is granted and no error/crash (line 240 guard).
3. **Removal-mode matrix for 116888:** drive removal via expire, dispel, steal, death, and aura-cancel → assert `123982` fires only on expire (H2), and that non-expire modes cast nothing.
4. **Null/edge application:** invoke the remove handler in a harness where `GetTargetApplication()` may be null → observe behavior (H3); if deref faults, that converts H3 to a defect.
5. **Effect-index selection:** construct a multi-effect variant of 51271 and confirm apply/remove both bind the same effect and remain symmetric.
6. **Load-time test:** start the script loader in a clean DB environment; assert `116888`, `51271`, `123982` resolve in spell info, catching the compatibility gap above.

## Disposition
All items above are **unverified hypotheses pending tests 1–6**; none are confirmed defects from this window alone. Recommend no native gameplay changes until tests pass against the full integration (framework headers, DBC, and any donor README/license text supplied separately).