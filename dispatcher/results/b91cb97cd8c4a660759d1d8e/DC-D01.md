# DC-D01 Titan

Unverified candidate findings from limited excerpts.

# Read-Only Review — DemonCore Loaders & ScriptMgr (evidence-limited)

**Scope note:** Only three pinned blobs were supplied. This is a partial review of those blobs only — **not a complete audit**. Areas you asked about (world update thread, map lifetime, shutdown, database API) are largely absent from the data; those sections report "no evidence" rather than findings. No tools were used; nothing was compiled or executed.

---

## 1. Pinned loader — evidenced

| Item | Evidence |
|---|---|
| Custom script pin list | `DemonCore-Legion/DemonCore/src/server/scripts/Custom/custom_script_loader.cpp` @ `1042ef1b`, lines 4–5 (declarations), 7–11 (two registration calls) |
| Module loader | `DemonCore-Legion/DemonCore-Playerbots/src/mod_playerbots_loader.cpp` @ `a594d379`, line 9 (declaration), 11–14 (single delegation) |
| Naming convention | `custom_script_loader.cpp:1–2` (`Add${NameOfDirectory}Scripts`); `mod_playerbots_loader.cpp:4–6` (folder `mod-playerbots`, `-`→`_`) |

**Gap:** registration requires two coordinated touch points per script (declaration + call). Omitting the call fails *silently* — no compile diagnostic at this site. The convention that the core auto-calls `Addmod_playerbotsScripts()` is asserted only by an in-file comment referencing `modules/README.md`, **which was not supplied**; the core-side caller is unevidenced.

## 2. Integration seam for signals — partially evidenced

`DemonCore/.../Scripting/ScriptMgr.h` @ `05e0927`:

- **Registration seam:** `ScriptObject`, lines 73–85 — `friend class ScriptMgr` (line 75), private name (line 76), protected ctor/virtual dtor (83–84). Scripts register through ScriptMgr; arbitrary construction is blocked.
- **Runtime callback seam:** `UpdatableScript<TObject>::OnUpdate(TObject*, uint32 diff)`, lines 87–96 — the generic per-object update hook (the `uint32 diff` signature matches core update-loop convention). **Invocation sites (World/Map update) are not supplied — unverified.**
- **Export surface:** `TC_GAME_API` on `DoScriptText` (line 71) and `SpellScriptLoader` (line 98) ⇒ game library exports consumed by scripts/modules; module must compile against matching core headers (ABI pinning required).
- `ModuleReference` forward-declared at line 45 (module registry hint; definition not supplied). `<atomic>` include at line 16 hints at cross-thread state; no conclusions possible.
- **OS-signal/shutdown hooks: no evidence in supplied data.**

## 3–6. World update thread / Map lifetime / Shutdown / Database API — no evidence

- **World update thread:** `World.h` is only *included* (`ScriptMgr.h:20`); no World implementation, no threading model, no update-loop code supplied.
- **Map lifetime:** only forward declarations `Map` (line 44), `InstanceMap` (line 41). No construction/teardown evidence.
- **Shutdown:** no shutdown or signal-handler code in the data. Ordering of script-object destruction vs. map/world teardown is unverifiable here.
- **Database API:** no database headers or call sites supplied.

## 7. License uncertainty

- `ScriptMgr.h:3–9` asserts DemonCore **"All Rights Reserved"** (Titans-Project, 2026) while declaring derivation from TrinityCore (2008–2017). TrinityCore of that era is GPL-2.0; an all-rights-reserved claim on a derivative is internally inconsistent — **core distribution terms are unresolved.**
- `mod_playerbots_loader.cpp:1–3`: port of SkyFire-playerbots (5.4.8); SkyFire is GPL-family. The loader file itself carries **no license header**, and `custom_script_loader.cpp` has no notice at all. Combined core+module licensing is unverified; closed/commercial redistribution would be legally risky.

## 8. Compatibility gaps

1. **Expansion port:** module targets DemonCore 7.3.5 from a 5.4.8-era codebase (`mod_playerbots_loader.cpp:1–2`) — large API-drift surface (opcodes, spell/aura, movement). Zero bot implementation supplied, so compile compatibility is unassessed.
2. **No core↔module version pin** beyond the "7.3.5" comment; no build config showing the module staged into the core's `modules/` directory.
3. **Convention-based linkage:** a name mismatch fails silently unless the core's generated loader declares the expected symbol (not supplied).
4. Minor: `VISIBLE_RANGE` macro leaks from a scripting header (`ScriptMgr.h:68`).

## 9. Tests / acceptance status

- **Linux compile: NOT verified.** No build system, logs, or full sources; read-only/no-tools pass. Follow-up: clean Linux build of the core with the module staged under `modules/`, checking header/ABI match against the pinned core blob.
- **Shutdown regression: NOT verified.** No shutdown path in data. Follow-up: startup → registration assertion → termination signal → clean-exit test with the module enabled, watching map/world teardown for script-object lifetime errors.
- **Recommended additions:** a startup assertion that both custom entries (`custom_script_loader.cpp:9–10`) and the playerbot entry point actually register (covers the silent-failure seam); a static check that every declared registration symbol is both defined and called, and that every loader function matches its directory name.

## Open items (files needed to close gaps)

`World.cpp`/`World.h` (update + shutdown), `Map.cpp`/`InstanceMap` lifetime, `ScriptMgr.cpp` (registration + module scan), database layer headers, `modules/README.md`, and the CMake loader-generation logic referenced by the module comment.