# DC-D05 Phantom

Unverified candidate findings from limited excerpts.

## Read-only audit note

**Scope limit:** Based only on the two supplied blobs. Neither contains bot scheduling, movement, group-formation logic, or logout/map-change hooks. This is a file-level review, not a complete audit.

### 1. Per-file evidence

#### `mod-playerbots/mod-playerbots/src/Util/ThreatHelpers.h` — blob `432aba9e…`

- **License:** Lines 1–5 declare the file as part of mod-playerbots for AzerothCore and state GPL v2 or later. No SPDX identifier and no copyright holder in-file; copyright is deferred to an `AUTHORS` file not supplied. License reads as **GPL-2.0-or-later**, but provenance/copyright remains unverified.
- **Legion API mapping:** No direct Legion API calls. Lines 12–13 forward-declare core types `Player` and `Unit`; line 17 returns a raw `Unit*` and takes `std::string_view`. The actual threat-list/group API is in the missing implementation, so mapping to DemonCore 7.3.5 threat/group APIs cannot be verified. This header originates from AzerothCore 3.3.5, adding a third API generation alongside the loader’s SkyFire 5.4.8 origin and Legion 7.3.5 target.
- **Relevant contract:** Lines 15–16 state the lookup sees only units that have the bot on their threat list, ignores case, and returns null if the bot has no group. That is a **group-membership precondition**, not group formation.
- **Lifecycle gap:** The contract does not specify behavior for stale or invalid targets after logout, group disband, or map change. The raw `Unit*` return at line 17 makes those lifecycle cases important.
- **Other gap:** `<string_view>` at line 10 requires C++17; the target build’s standard must be confirmed.

#### `DemonCore-Legion/DemonCore-Playerbots/src/mod_playerbots_loader.cpp` — blob `a594d379…`

- **License:** No license header, no SPDX identifier, and no copyright statement in lines 1–14. The comment says it is ported from SkyFire-playerbots 5.4.8. **High license uncertainty:** derivative provenance likely carries GPL obligations, but the file does not state them. Root `LICENSE`/`AUTHORS` and the SkyFire-playerbots license were not supplied.
- **Legion API mapping:** No Legion-specific API appears. Line 9 forward-declares the script registration function; lines 11–14 provide the module entry point and delegate to `AddSC_playerbot_scripts`. This is core script-loader plumbing, not Legion gameplay API. The definition of `AddSC_playerbot_scripts` and DemonCore 7.3.5’s exact loader expectations are not supplied, so linkage and symbol naming remain unverified.
- **Lifecycle relevance:** Only module registration is evidenced. No login/logout, map-change, combat, or bot-update hooks are present in this file. Any such hooks would be inside the un-supplied `AddSC_playerbot_scripts` implementation.
- **Compatibility concerns:** The comment at lines 4–5 says the module lives under `modules/mod-playerbots`, but the supplied path is `DemonCore-Playerbots/src/…`; packaging/install-path consistency needs confirmation. The loader uses plural “playerbots” while the script function uses singular “playerbot”; confirm this is intentional. No conditional compilation exists for different cores/expansions.

### 2. Cross-cutting compatibility gaps

1. **Three expansion generations:** Threat helper from 3.3.5, loader port from 5.4.8, target 7.3.5. Threat-manager, group, and script-registration APIs may differ; no implementation evidence is supplied.
2. **License mismatch risk:** The header declares GPL-2.0-or-later; the loader declares nothing. Confirm all upstream licenses and whether the combined work is GPL-compatible.
3. **C++17 dependency:** `std::string_view` requires a C++17-or-newer build; verify DemonCore’s flags.
4. **Stale-reference risk:** The threat helper returns a raw pointer and only documents a no-group null case. Logout/map-change cleanup semantics are unspecified.
5. **No scheduling, movement, or formation evidence:** The loader only registers scripts; the header only gates threat lookup on group membership.
6. **No test evidence:** Neither blob contains tests or references to test infrastructure.

### 3. Test coverage required by the acceptance criterion

No tests for logout or map changes were supplied, so the acceptance criterion is **not verifiable from the evidence**. Needed coverage includes:

- **Loader registration:** correct entry point is called for the installed module folder, exactly once, and the script-registration symbol resolves.
- **Logout:** bot in a group and/or combat logs out; threat lookup returns safely, no stale target is used, and group state is cleaned up.
- **Map change:** bot transfers maps while threat-listed; old-map threat references are invalidated, no cross-map targeting occurs, and behavior after transfer is defined.
- **Group disband:** lookup returns null when the bot has no group; case-insensitive matching and threat-list-only filtering are verified.
- **Lifecycle ordering:** logout during combat, map change during combat, reconnect, and group change, followed by a bot update tick.
- **Scheduling/movement/formation:** separate tests are required; none are evidenced here.

### Bottom line

The supplied evidence supports a limited review of one threat-lookup header and one module loader. It does **not** support a complete audit of bot scheduling, lifecycle, movement, or group formation, and it does not demonstrate the required logout/map-change tests. The largest immediate uncertainty is the **unlicensed loader**, followed by unverified Legion 7.3.5 API mapping and missing lifecycle handling.