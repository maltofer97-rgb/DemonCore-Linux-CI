# Arcanist — initial class ability audit

Go verification run 48542522555, 2026-12-10 12:09 UTC: billing_source go-plus, cost 0, rolling/weekly/monthly before and after 0. One model call, no retry. Source inventory CI 48542248361 verified all 12 native class source loader references. No runtime casts performed.

| Ability | Pinned evidence | Required regression |
|---|---|---|
| Warrior Victory Rush | spell_warrior.cpp:133–151, blob 07661ea838359e6ccbe847033989634347f6894b | Check valid/missing target, victorious state, successful cast vs canceled cast, heal once, state removal once; confirm native SpellInfo and normal cooldown modifiers. |
| Mage Arcane Barrage | spell_mage.cpp:300–335, blob 7e3cd9086c91dbd3ec6eeecf4d34064bffc6d887 | Primary vs secondary target damage, 0–4 charges, Resonance and Rebound, miss/immune, no resource double spend. Agent's caster-vs-target GUID hypothesis is inaccurate: code compares target GUID to primary target GUID. Do not treat this as a proven defect. |
| Demon Hunter Glide | spell_dh.cpp:34–75, blob d76214e073803434367afd27672e86775bc0ff5e | Verify 196353/197154 and actual 26972 effect relationships; apply, refresh, remove, death, landing, dismount and zone transfer. Commented 199303 removal is not proof of a defect. |

Core 4cf91b4806e285ab14d3053de13282783addf01f, client 26972. No numeric balance or spell effect values guessed. All 12 classes require independent evidence and real client/server cast tests; source inventory does not imply class completeness.

Arcanist uses MiMo V2.6 Flash shared with Atlas. DC-D14 is admitted by the same audit reservation, Go billing checks, quota gates and independent Sentinel triage as other research. One fixed pinned batch; no automatic retry. No separate subscription, workflow or scheduling loop. Draft PR #10 is stacked on draft dispatcher PR #8, so production activation requires owner review; no merge. Model output is untrusted advisory data, never executed. No automatic class script patches.
