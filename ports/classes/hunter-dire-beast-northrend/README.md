# Dire Beast regional selection — Legion 26972

Pinned source: 4cf91b4806e285ab14d3053de13282783addf01f, `src/server/scripts/Spells/spell_hunter.cpp`, Git blob `80ed88067b67de0d3616b6eb468d7a305ce3a296`.
The native handler for 120679 selects the existing regional summon spells. Northrend map 571 currently reaches the default summon (132764), rather than the existing Northrend spell (122807). Historical map reference: https://wowwiki-archive.fandom.com/wiki/MapID and https://warcraft.wiki.gg/wiki/InstanceID.

The candidate adds map 571 to the existing branch, preserving the old map 10 route for compatibility. No other zone, spell ID, resource value, cooldown or damage is changed. The fixture extracts the exact original and revised handler from the pinned source and compares fourteen existing routes, the newly corrected route, one energize and one summon, missing target and non-player behavior. No client DB2 bytes, spawned model or realm runtime have been verified.

Independent Sentinel review checklist: verify the source and map identity, exact replacement and unchanged routes, native spell registration and build-specific summon binding, actual cast in Northrend, equivalent Playerbots cast, then native translation-unit compile. No merge or canonical activation authorized. This is a staged source replacement, not a deployed change.
