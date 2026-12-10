# Forum and Legion donor research — 2026-12-10

Read-only review. Do not copy donor code, run SQL, use releases/binaries, redistribute game data or accept forum claims as proof. Exact revisions:

| Repository | Revision | Declared license and scope |
|---|---|---|
| Titans-Project/LegionCore-Reforged | fab338ee9bb5327be58dc80980c6a1b5793a4575 | GPL-3.0 root; README includes extra commercial-use prohibition and credits historical UWOW source; rights chain unresolved |
| The-Legion-Preservation-Project/LegionCore-7.3.5 | fed58f79c498521836612acd12009e9fa9e60e31 | GPL-2.0 root; README explicitly describes 2020 leaked ancestry; comparison only |
| LegionEmulationProject/AshamaneCore | 3bd71200aeacb7abd0e381fb406d29b826ce3eb7 | GPL-2.0 root, Legion branch; exact client compatibility not established by README |
| psychochaingang/LrdPsychoChains-WOW-HUB | dde5f9631ba8996962ced004ef43af4b9fa7c6df | Root document declares GPLv3 code, CC BY-SA 4.0 docs; game files excluded, no permission for third-party archives assumed |

DemonCore is a GitHub fork of Reforged. Comparing pinned DemonCore 4cf91b4806e285ab14d3053de13282783addf01f to parent main yielded diverged history, 351 ahead/85 behind, merge base 3ed9d2ef2a962f74834ecd3b6f5a9de136f57316. Counts reflect the comparison at inspection, not a merge plan. Preservation and Reforged share exact DB2FileLoader.cpp/.h blobs with DemonCore: 00b60edea079323d7e320025a84e6280d4c87202 / 0088d640750d34eadea6ee7d4ce35dcb783849d5. Reforged ObjectAccessor.cpp and AuctionHouseHandler.cpp are also identical. Reforged new pre-patch invasion world/hotfix SQL (2026-11-14) introduces marker states, conditions and custom creature roles/110 scaling; separate from Broken Isles assaults, not a restoration of missing Azshara spawn rows. Requires exact conflict/rollback review, no blind SQL replay.

Public discussions (claims only):
- https://talk.trinitycore.org/t/7-3-5-26972-map-generators-not-working/32321 — WDC3 expected vs WDC1 actual, historical extractor mismatch.
- https://forum.ragezone.com/threads/release-beta-custom-legion-7-3-5-repack-trinitycore-%E2%80%93-enhanced-ai-bots-dungeon-control-addon-fixes.1271025/ — report of same-account bot session collision and LFG issues, not demonstrated on native DemonCore.
- https://forum.ragezone.com/threads/release-7-3-5-sppnxt-legion-playerbot-partybot-wanderers-solo-bot-lfgs.1275778/ — custom NPC bots, economy and LFG claims; do not install or imitate custom content.
- https://www.emucoach.com/section/releases.48/ — LegionBotAI discussion; source repo inspected, no prebuilt releases or archives downloaded.

Five static research tasks D90–D94, one per agent. All source pins in evidence.json, exact excerpts in audit.py. They are reserved against dynamic ID allocation and read-only; cannot mint new executable contracts from donor findings without separately reviewed native evidence. Existing financial, quota and no-replay gates unchanged.

## Free forum monitoring feasibility
Discourse official RSS documentation: https://meta.discourse.org/t/finding-discourse-rss-feeds/264134. Public /latest.rss and topic/category RSS supported by platform. Candidate TrinityCore endpoint https://talk.trinitycore.org/latest.rss; candidate RaGEZONE https://forum.ragezone.com/community/wow-releases.436/index.rss and EmuCoach https://www.emucoach.com/section/releases.48/index.rss not verified: direct checks returned inaccessible in current web environment, as did TrinityCore robots.txt. This is not proof of server-side refusal or working RSS. Do not enable polling until actual endpoint, terms and robots policy checked. No credentials, bypass or paid API.

Proposed monitoring design: a public standard GitHub Actions job, every 6 hours at most, fixed approved HTTPS RSS endpoints; conditional GET via ETag/Last-Modified, read at most 512 KiB, timeout 10s, no redirects, stop on 401/403/429 and honor Retry-After/reset. Parse XML without external entities/DOCTYPE, normalize allowed forum thread URLs, deduplicate canonical topic IDs and content digests; only bounded title/link/date/topic category as untrusted research leads, no post bodies, personal metadata or arbitrary downloads. Match Legion/26972/DB2/playerbots/LFG/invasion/class terms. Hold leads separately; corroborate public source commit/blob/license and queue capacity before agent review. No Go call for polling. Existing scheduler can later consume reviewed leads. Use manual search on sites without verified feeds. No live RSS job activated in this PR.
