# Creeping Venom — Legion 26972

Native Assassination PvP periodic aura 198097. Pinned upstream 4cf91b4806e285ab14d3053de13282783addf01f, blob 7ddb6fa85481beea6f1cf867a0d90e02d61db20d. The original periodic handler incorrectly requires the same caster's Crippling Poison (3409) in addition to movement. Historical Legion tooltip and BfA transition comparison retain movement as the refresh condition:
- https://www.wowhead.com/news/legion-alpha-build-21491-data-new-items-salvage-yard-changes-calculator-updates-252421?page=2
- https://www.wowhead.com/ptr-2/guide/battle-for-azeroth-assassination-rogue-changes-6197

Remove only the extra poison check; retain caster/target guards, existing periodic hook and RefreshDuration semantics. No changes to damage, tick rate, duration, DB2, talent availability or PvP rules. Exact source fixture checks old behavior and revised movement/poison/caster/target combinations, repeated ticks and rollback; not a live game test. Confirm exact client/DB2 binding and aura refresh timing, compile native spell_rogue.cpp and test moving/stationary targets with and without Crippling Poison on player/bot before integration. Independent Sentinel review of exact head mandatory; no activation, no merge.

Other sampled native files: warrior Meat Cleaver/Rampage selected-target semantics (need triggered spell target evidence); paladin Devotion Aura divisor and stale GUIDs (need actual AreaTrigger lifecycle); priest Atonement/Spirit Shell (legacy availability and ownership evidence missing); DK Shattering Strikes/Pestilent Pustules (need exact spell hook/DB2); DH Blade Dance/Reverse Magic (need target binding and historical behavior). No speculative changes.
