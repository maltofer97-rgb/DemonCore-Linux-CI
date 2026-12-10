# Azshara native placement rehearsal

Pinned core 4cf91b4806e285ab14d3053de13282783addf01f. Based on CI 48560119726: 54 missing creature rows, all expected templates and event links present. This is a fixture-only rehearsal, not a deployment migration. No archive DELETE, no synthetic production NPC, no new event/reward.

The exact archived SQL blob 71399be8605d10c9a9aaf13d3768f9d99443a36a is verified, then only its four creature INSERT blocks are parsed with a restricted literal grammar. The 54 GUIDs, phase masks and positions must match the verified historical manifest. Native event definitions and exact associations are required. The session copies the relevant original range to a temporary table and inserts only missing GUIDs. Conflicting existing values or same-position candidates prevent the whole batch. A second application must insert zero. A synthetic same-GUID collision must prevent all insertions. Unrelated range rows and persistent creature/event-link data must remain unchanged. No production SQL is generated.

The historical source is local DemonCore prepatch content, not proof of Blizzard's exact NPC positions. Future real repair remains blocked by complete updated database, dependent reference review, original client map/phase data, native lifecycle runtime tests and independent Sentinel approval. Column-name inventory is not exhaustive dependency evidence.
