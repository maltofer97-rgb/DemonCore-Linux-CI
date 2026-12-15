# DC-D71 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Window Audit — `spell_hunter.cpp` (DemonCore-Legion)

**Scope:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_hunter.cpp` @ `80ed88067b67de0d3616b6eb468d7a305ce3a296`, lines 227–271 only. Not a complete audit; adjacent handlers, spell DB data, and core aura dispatch are outside this window.

## Native evidence in window

| Lines | Observed construct |
|---|---|
| 227–228 | `target->CastSpell(target, 131951/131952, true)` inside a periodic handler — self-targeted **triggered** casts |
| 233–240 | `OnRemove` reads `GetTargetApplication()->GetRemoveMode()`; on `AURA_REMOVE_BY_DEATH`, resolves `GetCaster()` → `ToPlayer()` → `RemoveSpellCooldown(GetSpellInfo()->Id, true)` |
| 242–246 | Registration: effect-remove + effect-periodic on `EFFECT_0` / `SPELL_AURA_PERIODIC_DUMMY` |
| 257–271 | New loader `spell_hun_beast_cleave` ("Called by Multi Shot - 2643" / "Beast Cleave - 115939"); `HandleAfterCast` guards caster→player, looks up aura `115939` `EFFECT_0`, then `GetPet()` — **window ends mid-block at 271** |

## Safety hypotheses (unverified — none confirmed as defects)

- **H1 (cooldown refund path, 235–239):** cooldown is cleared based on the *target application's* removal mode while the cooldown belongs to the *caster*. If a caster can be attached to an aura whose application dies independently of the caster's own state, the refund may fire under conditions other than intended. Requires integration evidence (aura ownership, spell focus, target/caster identity) — **hypothesis only**.
- **H2 (null invariants, 237–239):** `GetCaster()` and `ToPlayer()` are guarded; `GetSpellInfo()` is dereferenced unguarded. Likely a core invariant, but unverified at this commit — **hypothesis only**.
- **H3 (triggered self-casts in tick, 227–228):** nested triggered casts from a periodic tick could bypass cast-time/GCD/CC gates or re-enter script dispatch. No in-window evidence of misuse — **hypothesis only**.
- **H4 (beast cleave pet/aura guards, 268–271):** aura and pet presence are guarded; behavior when either is absent is beyond line 271 and unknown — **inconclusive, not a defect**.

No reproducible defect is demonstrable from this window alone. The nested single-statement `if` chains (236–239) are a readability/style concern, not a safety finding.

## License

No license header or SPDX marker appears within lines 227–271. Repository-level license metadata, if any, **is not clearance** for this window; license status for these exact lines is **uncertain/unverified**.

## Compatibility gaps

- Two-argument `RemoveSpellCooldown(id, bool)` and `AURA_REMOVE_BY_DEATH` are core-version-specific; behavior differs across core revisions — verify against this pinned core, not another fork.
- `AuraEffectHandleModes` / `AURA_EFFECT_HANDLE_REAL` registration semantics are fork-dependent.
- Window truncation at line 271 means `spell_hun_beast_cleave`'s post-`GetPet()` logic cannot be assessed here.
- Donor README comparison: **none supplied** for this path; no cross-fork context available.

## Proposed isolated boundary tests (no native gameplay changes)

1. Aura removal by each mode (death, dispel, manual cancel, stack loss, target swap): assert cooldown is touched **only** in the death case (235–239).
2. Caster-null and non-player-caster cases: assert graceful no-op, no exception (237–238).
3. Caster ≠ target identity matrix: assert refund applies only under the intended ownership rules (H1).
4. Periodic tick with 131951/131952 absent or blocked: assert tick handler does not throw or double-fire (227–228).
5. Beast cleave aftercast with no aura `115939`, no pet, non-player caster: assert guarded no-op (268–271) once the full block is available.

**Gate:** any native gameplay change requires full integration evidence (spell data, core dispatch, multi-path tests) beyond this window.