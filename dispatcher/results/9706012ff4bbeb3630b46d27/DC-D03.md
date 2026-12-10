# DC-D03 Titan

Unverified candidate findings from limited excerpts.

# Read-Only Research Report: Legion API vs NPC Lifecycle — DestinyCore `ScriptMgr.h`

**Scope statement: This is not a complete audit.** The evidence base is a single truncated header (lines 1–100 of declarations only). The supplied text contains no embedded instructions; it was treated purely as data.

## 1. Pinned source

- Path: `slash0x/DestinyCore/src/server/game/Scripting/ScriptMgr.h`
- Blob pin: `998e6c1d8ef079cca45de7fe665da2f9c56231ea` (SHA-1 blob hash)
- Extent supplied: lines 1–100; text ends mid-comment at line 100

**Acceptance status:** the *pin* exists, but no second revision was supplied, so a *diff* cannot be produced. Per the "no blanket cherry-pick" criterion, nothing should be ported on this evidence alone — there is no per-fix diff to review.

## 2. Legion-era API indicators (declarations only, with line numbers)

- L28–29: `AreaTrigger` / `AreaTriggerAI` — scriptable area-trigger lifecycle, a modern/Legion-era scripting surface
- L37: `Conversation` — Legion multi-NPC dialogue system
- L43–44: `Garrison` / `GarrisonAI` — 6.x feature retained through Legion-class cores
- L81: `QuestObjective` — implies the Legion quest-storage restructure (`quest_objectives`-style schema; table itself not verified here)
- L82: `SceneTemplate` — scene scripting
- L87: `Powers` typed as `int8` — consistent with the post-6.x power rework; exact upstream revision unverified
- L52: `ModuleReference` — dynamic script-module support (modern TrinityCore-style)
- L24: `boost::property_tree` include — external build dependency
- L97: visibility-range macro (grid-size constant)

No function signatures, hooks, or implementation are visible anywhere in lines 1–100.

## 3. NPC lifecycle — evidence absent

No creature lifecycle hooks appear in the supplied range. In TrinityCore-lineage `ScriptMgr.h` files, lifecycle surfaces (spawn/despawn/respawn hooks, AI factory registration, the `ScriptMgr` class body) come *after* the truncation point at line 100. Therefore NPC lifecycle **cannot be described or compared from this data**; claiming otherwise would be fabrication. The excerpt only shows the scripting plane touches `Creature`/`CreatureAI` (L38–39) and `CreatureTemplate`/`CreatureData` (L76–77) — a classic crash surface, but with no code visible.

## 4. Crash fixes — cannot be identified

The excerpt contains zero executable code. No crash fix can be evidenced from it. Two *unverified candidate risk surfaces* consistent with the declared API, offered as hypotheses only:

1. Legion scripted-object lifetimes (AreaTriggerAI, Conversation, GarrisonAI) — classic dangling-pointer modes at logout, teleport, or map unload; presence in this fork unconfirmed.
2. Null template/data lookup during spawn/despawn (L76–77 types); unconfirmed here.

## 5. License uncertainty

- L4–7 grant GPL-2.0-or-later; L2 defers copyright to an AUTHORS file **not supplied** — attribution unverified.
- Structural identity with TrinityCore conventions suggests a derived fork; if so, GPLv2+ obligations carry through, but third-party module provenance (common in Legion forks) is unverifiable from one header.
- Boost (L24) is permissively licensed; no conflict indicated, version not pinned.
- One header cannot establish project-wide compliance. Uncertainty stands.

## 6. Compatibility gaps (visible)

- L84–95: C++11 typed enums — pre-C++11 targets fail to compile.
- L24: boost::property_tree — version-sensitive external dependency.
- L28–29, L37, L81–82: declarations presume Legion DB tables and packet structures; they will not run against pre-Legion branches without schema + client ports. **This is the concrete reason blanket cherry-picks across branches are unsafe here.**
- NPC lifecycle compatibility: unknown (no evidence).

## 7. Tests

None exist in the data; none can be run (read-only, no tools). Before any fix port, each candidate must be pinned to an exact commit and paired with a regression test. Suggested coverage targets once implementation files arrive: creature add/remove-world ordering; AI registration/unregistration; logout/teleport with active Conversation or Garrison; map unload with scripted NPCs; failed template lookup at spawn.

## 8. Data needed to complete the comparison

1. Full `ScriptMgr.h` (beyond L100) and `ScriptMgr.cpp` — hooks and lifecycle implementation
2. `Creature.cpp` / `CreatureAI.cpp` and target-branch counterparts — actual lifecycle and crash-fix diffs
3. Commit SHAs on both sides to produce the pinned per-fix diff
4. AUTHORS/COPYING files for license verification

**Bottom line:** the excerpt confirms this is a Legion-class, TrinityCore-lineage core *on paper* (declarations), but it cannot support either half of the requested comparison — NPC lifecycle and crash fixes live in code beyond line 100 that was not supplied. Supplying the files in §8 would let me extend this report with the pinned diff and regression analysis the acceptance criteria require.