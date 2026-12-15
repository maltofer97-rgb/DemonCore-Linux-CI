# DC-D77 Titan

Unverified candidate findings from limited excerpts.

# Read-only window audit: `Creature.cpp` @ `1c32d4e` (lines 2793–2837)

## Scope and limits
- Evidence is limited to the supplied 45-line window; it is truncated mid-function at line 2837 and the enclosing function header for lines 2793–2813 lies above the window. Structural identity below is **inferred, not cited**.
- This is not a complete audit; no donor README was supplied, so no README context comparison was possible.

## Structural reading (inferred)
- **2793–2813:** tail of a respawn-finalization path (consistent with a `JustRespawned()`-style function): health/loot/state reset (2793–2796, 2803), NPC-flag restore (2801–2802), deferred addon load (2805–2808), motion init (2809), phase restore (2810–2811), base-class alive-state assignment (2812).
- **2816 onward:** `Creature::Respawn(bool force, uint32 timer /*=3*/)` — spline stop, client visibility purge (2818–2819), combat-delay guard (2821–2822), forced death-state coercion (2824–2830), corpse removal path (2832–2834), summon gate at 2836 (branch body truncated).

## Safety hypotheses (unverified — none confirmed as defects from this window)

**H1 — Deferred-callback lifetime hazard (highest priority).** `Creature.cpp:2805-2808` schedules a 10 ms delayed lambda capturing raw `this` to run `LoadCreaturesAddon(true)`. If the creature is destructed or despawned within that window, this is a potential use-after-free; if removed from world (grid unload) before firing, the event may fire much later against stale state or be silently deferred. The window shows neither `AddDelayedEvent` semantics nor destructor event-purge behavior, so this is a **hypothesis, not a defect**. *Boundary test (isolated harness/private branch, ASan-instrumented):* exercise the respawn-finalization path, force destruction and also forced grid-removal within the 10 ms window, then advance the event processor; a UAF report or post-despawn addon application would confirm. Also test the composed path: finalized respawn tail (2805) followed immediately by `Respawn(force=true)` (2816–2834) to see whether the pending addon load lands on a corpse/dead creature.

**H2 — Template-pointer dereference.** `Creature.cpp:2800-2804` dereferences `CreatureTemplate const*` without a visible null guard across four field reads. Construction normally guarantees a valid template; a reachable violation would require a path such as template hot-reload removal followed by respawn. *Boundary test:* stub the template lookup to return null and invoke the path; separately trace reload reachability before escalating. Data-integrity precondition, not an observed crash.

**H3 — Script-visible state clobber (behavioral, not memory-safety).** `Creature.cpp:2801-2802` unconditionally resets both NPC-flag fields to template values on finalization, reverting any script-mutated flags; 2810–2811 restores DB phase mask when it differs. Also, the flag writes occur without a nearby client-visibility update (visibility purge appears only in `Respawn` at 2819). *Boundary test:* set non-template flags/phases, trigger finalization, observe reversion and client-visibility timing; classify as intended reset semantics unless a script contract is documented.

**H4 — Forced state-machine coercion.** `Creature.cpp:2824-2830` maps {alive→JUST_DIED, other non-CORPSE→CORPSE} before corpse removal at 2832–2834, with a truncated branch at 2836. *Boundary test (isolated):* invoke `Respawn(force=true)` from each death-state on both dungeon and non-dungeon maps (2821–2822), including the summon case gated at 2836; assert terminal states and `m_respawnCombatDelay` semantics (value appears millisecond-scaled at 2822; verify unit consistency with `timer /*=3*/` at 2816).

## Actual defects
None confirmable from the window alone. H1 is the only candidate with crash-class severity and needs reproduction under instrumentation before any native change.

## License uncertainty
No license header or metadata appears in the supplied window; nothing here constitutes clearance. Provenance must be verified at repository root (LICENSE/COPYING and any embedded third-party headers); fork divergence (see below) makes inherited-license assumptions unreliable.

## Compatibility gaps
- `UNIT_FIELD_NPC_FLAGS2` (2802) and the dual-flag restore are Legion-era (7.x) field layout — not portable to pre-7.0 cores.
- `AddDelayedEvent` with lambda capture (2805) and `m_respawnCombatDelay` (2822) are fork-specific divergences from upstream TrinityCore-family patterns observed in comparable code; porting either requires resolving event-processor lifetime and timer-unit conventions first.
- `timer /*= 3*/` (2816) has unverified units relative to the millisecond usage nearby — confirm before cross-core comparison.

## Test discipline
All proposed tests are isolated/boundary-level (harness or private branch, stubbed lookups, sanitizer instrumentation). No native gameplay or code changes are recommended absent full integration evidence and reproduction of H1.