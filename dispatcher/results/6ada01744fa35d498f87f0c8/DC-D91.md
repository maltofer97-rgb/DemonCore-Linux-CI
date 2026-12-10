# DC-D91 Phantom

Unverified candidate findings from limited excerpts.

## Scope and evidence limits
Reviewed only the supplied excerpts. This is not a complete audit: no headers, full implementations, call graph, build, runtime test, bot/account data, commands, or binary execution were used. Forum reports of duplicate account sessions and LFG crashes remain hypotheses, not confirmed DemonCore defects.

## Ownership and session-lifetime differences
- **Native PlayerbotMgr** is a singleton manager (`DemonCore-Legion/DemonCore-Playerbots/src/PlayerbotMgr.cpp` lines 33–37) with centralized configuration loading (lines 39–70) and an explicit owner-logout delay policy: `OwnerGoneLogoutDelay = 60000` (line 30). It includes account, session, battleground, group, and LFG dependencies (lines 7–17, 24), suggesting integrated lifecycle handling, but the actual add/remove/logout/update functions are not present in the supplied excerpt.
- **LegionBotAI** uses independent anonymous-namespace global registries (`psychochaingang/LrdPsychoChains-WOW-HUB/projects/legionbotai/LegionBotAI.cpp` lines 41–55): owner-to-bot GUIDs (line 50), bot GUID-to-`WorldSessionPtr` (line 51), roles, last target, LFG debug state, and potion timers. The comment on line 51 explicitly says sessions are kept alive **without registering them in the world session loop**.
- Therefore, session ownership in LegionBotAI is retained by the module’s global map, not visibly by the normal world-session lifecycle. No owner/account binding or equivalent to native’s 60-second owner-gone policy is visible. The native manager is centralized; the independent design is registry-based and externally held.
- No mutex use is visible despite the `<mutex>` include (line 36), so thread-safety cannot be established from the excerpt.

## Map/thread and compatibility gaps
- Keeping `WorldSessionPtr` outside the world session loop (line 51) creates a lifecycle and threading boundary gap: map/world thread assumptions, session cleanup, and map-transfer handling must be proven, not assumed.
- Both designs include LFG and `WorldSession`, but **no LFG teleport or session-registration call site is visible**. LegionBotAI includes `Map`/`MapManager` and `LoginQueryHolder` (lines 20, 24–25) but no shown transition logic.
- Global registries keyed by `ObjectGuid` alone (lines 50–55) do not visibly enforce account/session uniqueness. That makes duplicate-session reports plausible as an integration risk, but not evidence of a DemonCore defect.
- **Missing native call sites in the supplied LegionBotAI excerpt:** no `PlayerbotMgr` include or use appears in lines 12–31 or 41–55. Not evidenced are native-equivalent calls for session/account registration, bot add/remove, deferred removal, owner logout, map transfer, LFG queue/teleport, update tick, and duplicate-bot prevention. The only visible native lifecycle policy is the owner-gone delay at line 30.
- Preserve the existing module: do not run both lifecycle systems for the same bot/account unless a single ownership boundary and uniqueness check are demonstrated.

## License uncertainty
`psychochaingang/LrdPsychoChains-WOW-HUB/LICENSE` says code under `projects/` and `scripts/` is GPLv3 (lines 24–30), but its table lists mod-playerbots and AzerothCore as GPLv2 (lines 31–36). GPLv2-only versus GPLv3 compatibility is unresolved from the supplied text, and no SPDX/license headers appear in the two code excerpts. Distribution/linking compatibility requires legal review; no conclusion is made here.

## Required tests
1. **Simultaneous login:** same account with two bots, different accounts, owner plus bot, and native/independent modules loaded together. Verify one session per account/character, no orphan `WorldSessionPtr`, no duplicate registry entries, and no duplicate bot GUIDs.
2. **Deferred removal:** dismiss while in world, during map transfer, in LFG queue, and in battleground/group contexts. Verify removal occurs in a safe map thread, both bot and session maps are erased, and no dangling GUID/session remains.
3. **Logout:** bot logout, owner logout, server shutdown, and relog. Verify native 60-second owner-gone behavior where applicable, complete session release, and no stale registry entry.
4. **LFG teleport:** queue, teleport, map change, leave/cancel, and teleport during owner logout. Verify session registration/lifetime, LFG state consistency, and absence of duplicate sessions or crash paths.
5. **Preservation/no duplicates:** confirm the existing module remains authoritative, load order is controlled, and LegionBotAI does not spawn a bot already managed natively. Verify bot count, account count, and session count remain one-to-one.

These tests target the observed ownership and boundary risks; they do not establish a complete audit or confirm the forum reports.