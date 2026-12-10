# XP row guard — first Chronicles adaptation (draft)
 
- Source: DemonCore `4cf91b4806e285ab14d3053de13282783addf01f`, `src/server/game/Miscellaneous/Formulas.h`, blob `7b32f375e241569b15c21f320296c6057b309130`.
- Donor: [Chronicles 24d34bf](https://github.com/Chronoicle/Chronicles/commit/24d34bf93259968fb2343e2315210aab5f9e048f), included in pinned Chronicles 8c4cf6f8573acd3c5da98c225827001d04d079c2.
- Both Formulas.h headers state GPL-2.0-or-later and contain TrinityCore/MaNGOS attribution. The native repository LICENSE is GPLv3, copied here; fixture preserves native header. Independent minimal guard, no donor content executed. QuestDef.cpp has a conflicting reserved-rights header in the target; defer that separate change pending Sentinel license review.
- Missing experience rows are rejected before dereference. Normal calculation is unchanged. The regression compiles the extracted real native BaseGain with a mocked XP table and UBSan, demonstrates failure before and success after on absent rows, and verifies representative valid results. This is not a full native worldserver build or a real client test.
- Opt-in installer checks exact Git revision and original blob; never apply to production or an unknown source tree. No changes to Playerbots or SQL. Full Linux compile and real gameplay regression required before merge. Sentinel independent review still required.
