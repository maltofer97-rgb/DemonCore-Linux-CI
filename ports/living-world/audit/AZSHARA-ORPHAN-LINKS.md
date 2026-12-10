# Azshara native orphan links — follow-up evidence (2026-12-10)

Core 4cf91b4806e285ab14d3053de13282783addf01f. Baseline inventory run 48550957237; artifact 16408062814, verified archive SHA-256 e69a18ec52c6f988d2df217e0a1a33ff6681802bee0d41d82c47645469155ae7. Public base dumps only.

All 54 archived (event, GUID) pairs match baseline game_event_creature exactly: 900=20, 901=3, 902=30, 903=1. All 54 creature rows are missing. Historical entries are 900001,900002,900003,900004,900010,900011,900012,900020. The failed join does not establish missing templates independently. 789 current updates: 40 matching hashes, 1 changed, 748 absent from baseline metadata; no replay.

Three lexical candidate files:
- 2026_10_22_10_talador_shattrath_air_defense_crystals.sql: lines 9–18, 645–654 use 900200/900253 as template entries; 873–928 use creature GUIDs 25900001 onward. Entry != GUID.
- 2026_10_25_00_battle_for_shattrath_scenario.sql: artifact lines 56,61 use 900200 as template entry.
- 2026_10_27_14_french_names.sql: artifact lines 16162 onward refer to localized names, not spawn identity.

None of these numeric matches establishes a deletion of the historical Azshara creature GUIDs. Archived demon_invasion_azshara_spawns.sql itself deletes and inserts its native range, but archive existence is not proof of correct import order. Root cause remains unresolved. Follow-up read-only query separates expected template existence, other event references and coincident template entry numbers.

Historical external context: https://www.wowhead.com/guide/legion/pre-patch-demon-event (updated 2016-12-21) and https://www.wowhead.com/quest=43301/invasion-azshara (quest identity, modern page not build-pinned). The original prelaunch event is separate from Broken Isles assaults in 7.3.5. Historical guide names Orgrimmar rear gates in Azshara; this does not certify local archived Bilgewater Harbor coordinates, custom IDs, phases or spawns. No automatic import or restoration; no new NPCs, rewards, or schedules. Require updated isolated DB, native ownership, map data and independent review before any repair.
