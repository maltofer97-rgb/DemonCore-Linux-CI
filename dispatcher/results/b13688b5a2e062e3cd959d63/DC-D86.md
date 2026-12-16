# DC-D86 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Window Audit — QuestData.cpp (e3b70833, lines 2926–2970)

Scope: single pinned blob window only. Not a complete audit. No gameplay behavior claims; retail parity unverified. License metadata absent from window — no clearance derived.

## Evidence (native file/line)

- `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp:2944-2947` — `SetQuestObjectiveBuggedState` bounds-checks `questId > _maxQuestId` but performs no visible null/validity check on the fetched template and no visible range check on `objectiveId` before delegating.
- `:2931` — debug log formats `GameTime::GetGameTime()` with `%ld`. Portability gap if the underlying type is 64-bit `time_t`/`int64` on LLP64 (Windows) targets; format/type mismatch is a compile-warning or UB risk depending on toolchain.
- `:2954-2955` — `TRUNCATE` issued on `world_quest` and `character_queststatus_world` immediately, before the loop at `:2959` and before the transaction built at `:2961-2969` is visibly committed (commit point not present in window).
- `:2957` — in-memory player state cleared via broadcast before any DB transaction in this function is seen to commit.
- `:2965-2969` — `character_queststatus` deletion is gated to `IsEmissary() || IsLegionInvasion()` only; other world-quest categories get no equivalent row cleanup in this window.
- `:2967-2969` — SQL assembled by string concatenation; the interpolated value derives from a numeric map key, so injection surface appears low but the pattern bypasses prepared statements.
- `:2932` — `erase(iter++)` during map iteration is a node-container-valid idiom; not flagged as a defect, noted only for completeness.

## Safety hypotheses (unverified — NOT established defects)

1. **Atomicity gap (H1):** MySQL `TRUNCATE` is DDL (implicit commit). Mixing it with a later app-side transaction (`:2961`) means a failure after `:2955` but before the loop's commit leaves world-quest tables wiped while `character_queststatus` rows persist → persistent inconsistency. Needs schema/engine confirmation (InnoDB behavior) and the out-of-window commit site.
2. **Null/out-of-range deref (H2):** `_questVTemplates[questId]` at `:2947` may be null or `objectiveId` may exceed template objective count if `_maxQuestId` and template population can diverge (e.g., partially loaded store, off-by-one on whether `_maxQuestId` is inclusive). Requires the container type and `SetObjectiveBuggedState` definition — outside window.
3. **Orphan rows (H3):** categories excluded by the predicate at `:2965` may leave stale `character_queststatus` rows after the TRUNCATEs. Depends on whether other cleanup exists outside this window.
4. **Memory/DB divergence (H4):** broadcast clear at `:2957` precedes commit; a subsequent crash leaves players' in-memory view reset but DB state partially uncommitted.
5. **Format specifier (H5):** `%ld` at `:2931` may mismatch the actual type on Windows targets.

## Compatibility gaps

- DDL/transaction mixing (`:2954` vs `:2961`) — engine-dependent atomicity.
- Async player broadcast ordering vs DB commit (`:2957`).
- printf-style format portability (`:2931`).
- Non-prepared SQL construction (`:2967-2969`).
- Transaction begin inside outer loop with no visible commit inside the window (`:2961`) — commit cadence unconfirmed.

## Isolated boundary tests (no native gameplay changes)

- **T1 (H2):** unit harness on `SetQuestObjectiveBuggedState` with `questId == _maxQuestId`, `questId == _maxQuestId + 1`, `questId == 0`, `objectiveId = 0/max/uint32max`, and a template slot deliberately left unpopulated. Assert no crash and defined behavior.
- **T2 (H1):** instrumented DB fixture; force a failure between the TRUNCATEs and the loop's commit; assert post-state consistency of `world_quest`, `character_queststatus_world`, `character_queststatus` (or document the accepted non-atomic contract).
- **T3 (H3):** seed one world quest per category; run `ClearWorldQuest`; assert row counts per category, including non-emissary/non-invasion.
- **T4 (H4):** fault-inject commit failure after the broadcast; assert player in-memory vs DB divergence is either prevented or reconciled on reload.
- **T5 (H5):** build window under MSVC/MinGW with `-Wformat`; confirm `%ld` vs actual type.
- **T6 (H1 ordering):** confirm `needWait` (`:2939`) cannot be observed false mid-function by a concurrent reader.

## License

No license text or SPDX marker inside this window. DemonCore lineage (TrinityCore-derived naming in logs) implies a copyleft family, but provenance of the world-quest modifications is unverified. License metadata ≠ clearance for integration.

## Status

All items above are hypotheses or compatibility observations from a 45-line window. No defect is confirmed without the definitions of `_questVTemplates`, `SetObjectiveBuggedState`, `ClearWorldQuest`'s tail, and schema/engine evidence. No native gameplay changes recommended without full integration evidence.