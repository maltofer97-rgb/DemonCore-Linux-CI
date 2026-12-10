# Native baseline inventory findings and integration boundary

Evidence: Actions run 48518477667, artifact 16390544075 (native-legion-content-baseline), archive SHA-256 b14a104e54ba327db7e9cbee868016de6105ce86722f1782e924ae0670c6c4e9; inventory.tsv SHA-256 75fff7d4753029e5107024754b3b68ee14ef965e40b46954c2f758dbd775d2d7. Archive digest independently verified before parsing. Source core 4cf91b4806e285ab14d3053de13282783addf01f. Public base SQL only, no later updates, no live realm. The artifact may expire.

## Native wrapper anchors
| Zone | Zone ID | Wrapper quest | World-state variable | Scenario map | Timer (s) |
|---|---:|---:|---:|---:|---:|
| Azsuna | 7334 | 45838 | 13002 | 1705 | 21600 |
| Highmountain | 7503 | 45840 | 13003 | 1706 | 21600 |
| Stormheim | 7541 | 45839 | 13005 | 1707 | 21600 |
| Valsharah | 7558 | 45812 | 13004 | 1704 | 21600 |

All four wrapper rows use QuestInfoID=146, Variable Value=1 and EventID=0. Do not manufacture GameEventMgr events for these wrappers. Native QuestData.cpp generates the rotation and writes world_quest with the occurrence's own StartTime/ResetTime. The 21600-second baseline timer is evidence, not a new Living World timer or runtime assumption. Baseline rotation templates: type 139 has Min/Max=4, AllMax=4, PrimaryID=146; 142 has Min/Max=2, AllMax=3, PrimaryID=146; wrapper 146 has Chance=30. Leave native scheduling and conditions untouched.

## Inventory counts
- 94 quest definition/join rows: 4 scenario entrance quests (type 0), 26 type-139 quests, 42 type-142 quests, 4 type-146 quests, 12 rows for 6 type-149 quests, 6 type-150 quests. Type 139 has an additional negative QuestSortID -368; do not treat it as a zone.
- Argus type 149 uses event IDs 180–191; type 150 references 226–231. Baseline event join returns one spawn for each 180–191 but none for 226–231 in this result; absence is not evidence that the greater invasion content is missing.
- 336 event/spawn join rows: 270 resolved prepatch spawns, 54 rows for Azshara 900–903 with NULL creature fields, 12 resolved Argus event spawns. Historical prepatch manifest has 324 spawns, 54 per zone. Investigate the Azshara links with a separate query selecting ec.guid and applied SQL updates. Do not synthesize replacements. Native-only ownership applies even to incomplete content.
- 1812 unique creature GUIDs in the objective/scenario query: 769 map 1220, 162 map 1704, 170 map 1705, 180 map 1706, 261 map 1707, 162 map 0, 108 map 1. These are query candidates, not an exhaustive invasion spawn set. A shared template is not proof of exclusive quest ownership.
- 215 objectives; 495 phase definition rows and 913 phase condition rows. Phase IDs can be lists and depend on player state; no generic phase inference. No phase override, reward replay, or new NPC placement is approved.
- 3889 total TSV lines include headers and section markers.

## Implemented safe extension
AsyncNativeAssaultObserver reads only native persisted world_quest rows (bounded SELECT, one outstanding asynchronous query, 30-second telemetry interval, 10-second timeout). It validates exact wrapper/type/zone/variable/value, native StartTime and ResetTime, and refuses unknown/conflicting or malformed state. Same occurrence is deduplicated within the process; restart re-observes persisted native state without replay. Empty/expired means no current persisted wrapper, not completion. Persistence can lag live state, so results are logs/telemetry only, never action authorization. No parallel scheduler, no native manager pointer crossing, no native quest/creature/reward writes, no migration required. Ordinary production NPC effects remain denied at compile time; separate config flag LivingWorld.NativeAssaultObservationEnabled defaults to 0. No direct live phase/quest completion hook yet; this is not a replacement for actual game testing.

## Remaining work
Audit updated world DB and client data, resolve missing Azshara records via native maintenance rather than spawning substitutes, and test live lifecycle and native phase conditions with players/bots. Any future gameplay expansion needs explicit native ownership contract and independent acceptance tests; never infer permission from this baseline.
