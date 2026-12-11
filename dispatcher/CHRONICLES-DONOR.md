# Chronicles donor admission — draft only

Pinned donor: `Chronoicle/Chronicles@8c4cf6f8573acd3c5da98c225827001d04d079c2`. Target core and Playerbots remain pinned at `4cf91b4806e285ab14d3053de13282783addf01f` and `ab4f4b182a27a2720d23e7ae89fae5ede53a9296`.

The four static research tasks DC-D96..99 are reserved from discovery allocation. Source excerpts are hash-checked by the existing dispatcher. They do not execute donor content. Reports remain unverified, require independent review, and are not authorization to copy code or execute SQL.

| Agent | First wave | Follow-up |
|---|---|---|
| Titan | Cooldown clocks, corpse teardown | LFG normalization, XP missing rows, Blood Mirror/Ravager, scaling only after reproduction |
| Phantom | QuestBot/DungeonBotAI/DungeonRun native hook mapping | Test-only opt-in automation, no replacement of Playerbots |
| Atlas | SmartAI, spell_area, quest audit | Inventory SQL with preconditions, migration and undo, no live database |
| Sentinel | GPL provenance and independent review | Check per-file headers, third-party data, module rights, reproducible negative tests |

License: repository LICENSE is GPLv3; legacy COPYING is GPLv2 text. Neither alone establishes per-file redistribution rights or Playerbots module clearance. Retain attribution and notices, use compatible licenses, do not transfer uncleared database/client assets.

Already present in pinned DemonCore: pet revive null guards, specialization width, LFG loader bounds, taunt iteration, Spell/Aura random-target guard. Do not duplicate.

Execution boundary: the existing autonomous audit/development workflows explicitly require main; this branch does not bypass that gate or access model credentials. PR regression CI is offline. Actual inference and game integration require a separately approved isolated execution path; no production DB, no deployments, no main merges. All follow-up patches must be separate drafts with pinned evidence, tests and Sentinel review.
