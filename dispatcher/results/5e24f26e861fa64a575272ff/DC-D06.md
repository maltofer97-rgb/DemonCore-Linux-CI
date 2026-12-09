# DC-D06 Phantom

Unverified candidate findings from limited excerpts.

## Scope

Read-only review of the supplied excerpt only: `youp211/azerothcore-humanlike-playerbots/docs/internals/09-playstyles.md`, lines 1–100 (blob `003de1e2…`). This is not a complete audit: no source files, tests, license files, configuration, or database schema were supplied, and the document excerpt ends mid-function at line 100.

## What the evidence supports

**Playstyle behavior**
- The feature maps a bot’s chat personality to one of six weighted profiles: `grinder`, `quester`, `socializer`, `explorer`, `pvper`, `idler`, falling back to the global weight table when unresolved — `09-playstyles.md:23-31`.
- An idle bot selects from eight RPG activities: camp, grind, two wander modes, quest, flight travel, rest, and outdoor PvP. `RPG_IDLE` is excluded from the candidate list — `09-playstyles.md:43-52`.
- Playstyle resolution queries the characters database by joining personality data to template playstyle data, with a one-time schema probe, a mutex-protected process-local cache, and a database query on cache miss — `09-playstyles.md:54-56, 79-100`.
- Selection is a cumulative weighted random pick after skipping zero-weight and unavailable statuses; availability checks include grind/camp positions, flight nodes, quest POI scanning, and outdoor PvP probing — `09-playstyles.md:57-66`.
- The roll happens once per completed activity cycle, not per tick — `09-playstyles.md:69-73`.
- Profile weights are loaded during `PlayerbotAIConfig::Initialize()` — `09-playstyles.md:12-15`.

**Sentiment, guild, and quest-help behavior**
- No sentiment or guild behavior is described in the excerpt.
- “Quest” appears only as an RPG activity and an availability scan — `09-playstyles.md:50-52, 61-63`. There is no evidence of quest-help/assist behavior for other players.
- Therefore, sentiment, guild, and quest-help requirements cannot be substantiated from this data.

## Acceptance-criteria assessment

| Criterion | Evidence | Verdict |
|---|---|---|
| No LLM dependency | No inference call is documented in the roll path, but personality/playstyle data is sourced from `mod-ollama-chat` — `09-playstyles.md:16, 26-29, 54-56` | **Gap.** The design is coupled to an LLM-chat module’s data, even if the roll itself does not invoke an LLM. |
| Deterministic bounded decision state | Finite eight-status candidate set — `09-playstyles.md:50-52`; but selection uses weighted random picking — `09-playstyles.md:64`; cache is process-local and no eviction/invalidation is described — `09-playstyles.md:84-85` | **Partial/gap.** State space is finite, but selection is nondeterministic and cache growth appears unbounded. |
| No copying uncleared code | Source paths are referenced — `09-playstyles.md:10-15` — but no license text or SPDX identifier appears in the excerpt | **Unverified.** Independent implementation is required until rights are confirmed. |

## License uncertainty

No license text, SPDX identifier, or reuse permission appears in the supplied lines. The document names AzerothCore/Playerbots and `mod-ollama-chat` components, including a SQL file at `modules/mod-ollama-chat/data/sql/...` — `09-playstyles.md:16` — but does not state their licenses. Reuse rights are therefore unverified; treat referenced code and SQL as uncleared until separately confirmed.

## Compatibility gaps for independent implementation

- **Hard dependency on `mod-ollama-chat`:** requires its personality template table and `playstyle` column — `09-playstyles.md:16, 26-29, 54-56, 95-100`. Without that module, only global fallback remains.
- **Fork-specific Playerbots internals:** relies on `NewRpgBaseAction`, `GetBotPlaystyle`, `RpgStatusProbWeightProfiles`, `NewRpgStatus`, and RPG state transitions — `09-playstyles.md:10-15, 54-56, 66`. These are not demonstrated to exist in upstream Playerbots.
- **Database assumptions:** the schema probe uses `information_schema` and the current database — `09-playstyles.md:95-100`. Portability to other DB engines or schemas is unknown.
- **Concurrency and freshness:** cache is file-local, mutex-protected, keyed by bot GUID, with no documented invalidation on personality change or multi-process synchronization — `09-playstyles.md:84-85`.
- **Tick-thread latency:** the database query occurs on the map-update thread path — `09-playstyles.md:43-56`.
- **Configuration lifecycle:** profiles are loaded at initialization; reload behavior is not described — `09-playstyles.md:12-15`.
- **Silent fallback:** missing playstyle silently uses the global table, which can mask integration failures — `09-playstyles.md:30-31`.

## Tests

No tests, test files, or verification steps are described in the excerpt.

Recommended tests for an independent implementation:
- Profile lookup: hit, miss, missing table/column, database error, fallback.
- Weight handling: zero weights, zero total weight, boundary values, candidate unavailability.
- Determinism: fixed seed and stable candidate ordering produce repeatable choices.
- Bounded cache: capacity limit, eviction, invalidation on personality change, concurrent access.
- Integration without `mod-ollama-chat`; missing schema; empty configuration.
- Separate specifications and tests for sentiment, guild, and quest-help, none of which are derivable from this excerpt.

## Limitations

The excerpt is truncated at line 100, so cache insertion, return behavior, profile-loading details, and weight definitions are not visible. No source code, tests, licenses, or runtime configuration were supplied. This report should not be treated as a complete audit.