# Class mechanics evidence — first expanded pass

Target Legion 7.3.5 build 26972; pinned core 4cf91b4806e285ab14d3053de13282783addf01f. Static hypotheses only, no verified runtime defects. D14 remains unchanged to preserve reservation deduplication. D15–D17 cover the nine remaining classes, D18 is a separate independent Sentinel source review of the two priority risks. All use the existing bounded Go Plus path, no new model, workflow or paid fallback. Activation remains contingent on dispatcher review; no model calls performed by this commit.

| Source file / lines | Mechanic | Required regression |
|---|---|---|
| spell_warrior.cpp:133–151 | Victory Rush | Successful vs failed cast, heal and state consumption once |
| spell_mage.cpp:300–335 | Arcane Barrage | Primary vs secondary, charges and Resonance, no double spend |
| spell_dh.cpp:34–75, 480–522 | Glide / Soul Cleave | Aura lifecycle; fragments within range consumed once, Erupting Souls and Feast of Souls |
| spell_dk.cpp:340–381 | Anti-Magic Shell (raid member), 50462 | Confirm 26972 binding and whether the legacy raid aura is reachable. If reachable, check finite absorb budget and repeated magical hits; do not infer a cap. |
| spell_shaman.cpp:77–126 | Spirit Link, 98020 | Check whether selected target GUIDs can fail resolution; sum and divisor currently use different candidate sets. Verify alive/phase/group filtering and rounding; no presumed retail formula. |
| spell_paladin.cpp:138–168 | Hand of Sacrifice, 6940 | Verify threshold crossing and split-damage ordering; caster death, immune target, simultaneous hits, no unintended damage loss. |
| spell_druid.cpp:64–136 | Incarnation forms | Apply, refresh, swap form, dispel, death, spec change; correct model and aura restoration. |
| spell_hunter.cpp:126–202 | Dire Beast, 120679 | Valid/missing target and zone, one energize, correct summon ownership, lifetime and despawn; bot parity. |
| spell_monk.cpp:187–219 | Storm, Earth and Fire, 137639 | Check clone cleanup on aura removal, teleport, map unload, death; stale summon slots and missing AI. |
| spell_priest.cpp:30–97 | Trail of Light / legacy Spirit Shell hook | Check actual 26972 binding and reachability before judging legacy Spirit Shell; previous-target range/phase, heal once, distinct casters. |
| spell_rogue.cpp:148–209 | Garrote, 703 | Stealth snapshot and Subterfuge, silence, refresh stacking, failed/missed cast, death-trigger cooldown. |
| spell_warlock.cpp:52–110 | Burning Rush, 111400 | Toggle cancellation, repeated CheckCast, exact health threshold, periodic tick suppression and removal. |

## Priority risks (unconfirmed)
- DK: spell 50462, lines 360–374 set unlimited aura amount (-1) and explicitly note a missing cap formula. First prove that the legacy aura is active in 26972. Never copy a different expansion's cap.
- Shaman: lines 104–115 sum resolved units but divide by the entire selected target vector. Reproduce disappearance/missed/invalid target and prove whether the native cast system guarantees resolution before any proposed fix.
- Priest: legacy Spirit Shell code exists; the relevant 26972 SQL binding and live reachability must be proved before treating it as an active mechanic.

## External references
Historical starting points, not proof of final patch values. Use dated changes and match exact spell IDs and client build; comments are hypotheses, current retail tooltip values are not accepted. No scraping or wholesale copying. Use Blizzard patch notes reproduced at https://www.wowhead.com/news/patch-7-3-5-coming-january-16th-and-patch-notes-280638 (2018-01-15) and build-specific data as higher-quality evidence. Historical class guide URLs:
- https://www.wowhead.com/guide/classes/legion/death-knight
- https://www.wowhead.com/guide/classes/legion/shaman
- https://www.wowhead.com/guide/classes/legion/paladin
- https://www.wowhead.com/guide/classes/legion/druid
- https://www.wowhead.com/guide/classes/legion/hunter
- https://www.wowhead.com/guide/classes/legion/monk
- https://www.wowhead.com/guide/classes/legion/priest
- https://www.wowhead.com/guide/classes/legion/rogue
- https://www.wowhead.com/guide/classes/legion/warlock
- https://www.wowhead.com/guide/classes/legion/warrior
- https://www.wowhead.com/ru/guide/classes/legion/mage
- https://www.wowhead.com/guide/vengeance-demon-hunter-m-guide-legion-7-3-5-6044
- https://www.wowhead.com/guide/havoc-demon-hunter-m-guide-legion-7-3-5-5993

Gate: SQL script binding + 26972 effect and aura metadata + core hook ordering + reproducible player/bot test + independent Sentinel acceptance. Do not modify balance, grant spells or claim class completeness from source inventory.
