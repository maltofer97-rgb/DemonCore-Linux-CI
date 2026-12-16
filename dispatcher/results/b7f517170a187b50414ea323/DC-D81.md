# DC-D81 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Window Audit — `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp` @ `e3b70833795f68f556d42cb57f0f30cb6f491be2`, lines 2852–2896

Scope note: this is a single-window inspection, **not a complete audit**. All items below are **unverified hypotheses** unless stated otherwise; no native defect is confirmed from this window alone, and no gameplay change is proposed.

## 1. Window inventory (native evidence)

- **L2852–2862** — tail of a serialization loop appending `ItemList[i].ItemIDH/ItemIDA/ItemCount` to a stream, then `setString(index++)` and `setUInt32(index++, typeReward)`, then `trans->Append(stmt)`.
- **L2864** — `CharacterDatabase.CommitTransaction(trans)` immediately after the loop body ends.
- **L2867–2892** — `CleanupExpiredWorldQuestStates()`: iterates `_worldQuest` (nested map), gated on `ResetTime && ResetTime <= now` (L2876); clears world states (L2879–2880), conditionally zeroes `WorldLegionInvasionZoneID` (L2882–2883), calls `RemoveWorldQuestTask(worldQuest->quest)` (L2885), logs (L2887–2888).
- **L2894–2896** — `ResetWorldQuest()` begins by setting `needWait = true`.

## 2. Specific reproducible safety hypotheses

**H1 — null/unvalidated `quest` handle at L2885 (highest-priority hypothesis).**
L2882 guards `worldQuest->quest &&` before dereferencing, but L2885 passes `worldQuest->quest` unconditionally to `RemoveWorldQuestTask`. If a `WorldQuest` can exist with a null/removed quest template (quest data unload, DBC absence), behavior depends entirely on `RemoveWorldQuestTask`'s internal null handling, which is **outside this window**. Reproducible via: construct expired `WorldQuest` with null `quest`, invoke cleanup, observe crash vs. no-op.

**H2 — non-erasure of expired entries → repeated side effects.**
Within L2871–2891 no erase from `_worldQuest` is visible. If removal happens only elsewhere (`ResetWorldQuest`, L2894, sets only `needWait`), then on every subsequent call the L2876 branch re-fires: `SetWorldState(...,0)` repeated, `RemoveWorldQuestTask` repeated, log spam. Reproducible: invoke cleanup twice with the same expired entry; assert whether side effects occur once or twice. **Unverified** — erasure may occur out of window.

**H3 — iterator/reentrancy hazard on `_worldQuest`.**
L2880 calls into `sWorldStateMgr.SetWorldState` while holding iterators into `_worldQuest` (L2871–2875). If that call (or `RemoveWorldQuestTask`, L2885) re-enters and mutates `_worldQuest`, this is iterator invalidation / UB. Requires callback-mutation evidence — **unverified**.

**H4 — single global `WorldLegionInvasionZoneID` clobber (L2883).**
Zeroing one global when *any* legion-invasion world quest expires assumes at most one active invasion zone. If overlapping invocations are possible, expiry of one clears another's zone ID. **Unverified** — needs concurrency/state-ownership evidence.

**H5 — format/ABI mismatch in the log (L2887–2888).**
`ResetTime` is printed with `%u` while `now` (a `time_t`, L2869) uses `%ld`. If `ResetTime` is `time_t` (64-bit on Linux/Win64), this is a varargs format mismatch (UB; `-Wformat` diagnostic). Type of `ResetTime` is not declared in-window. Also `%ld` for `time_t` breaks where `time_t` is `long long` (MSVC). **Portability/compat gap.**

**H6 — serialization bounds and parameter ordering (L2852–2859).**
The loop's bound and the `ItemList` size check lie **above L2852** and are not visible; a mismatch between iteration count, stream contents, and the `index++` sequence vs. the prepared-statement parameter layout is unverifiable here. Boundary case: empty `ItemList`.

**H7 — concurrency on `needWait` (L2896) and cleanup timing.**
`needWait` and the `_worldQuest` mutation vs. `GameTime` snapshot (L2869) suggest cross-thread exposure; no synchronization is visible in-window. **Unverified.**

## 3. License / provenance uncertainty

- **No LICENSE, NOTICE, or README was supplied in this window**, so no donor context comparison is possible; I cannot cite a license file or grant.
- Tree name indicates a Legion-era TrinityCore-derived emulator lineage, but **license metadata is not clearance**: redistribution, derivation obligations, and asset/DB-schema rights remain **unconfirmed**. Any downstream use requires independent license-file verification at repository root and per-directory level (not performed here).

## 4. Compatibility gaps

- Legion-only surface (`IsLegionInvasion`, `WorldLegionInvasionZoneID`, `sWorldStateMgr`) — not portable to non-Legion cores without redesign.
- Character-DB prepared-statement schema (`setString`/`setUInt32` column order at L2858–2859) must match the DB definition, which is not in-window.
- `time_t` format assumptions (H5) differ between Linux64 and Windows builds.
- `GameTime::GetGameTime()` (L2869) vs. wall-clock reset semantics of `ResetTime` — clock-source consistency unverified.

## 5. Proposed isolated boundary tests (no native changes; no commands)

1. **Null-quest expiry** (H1): expired `WorldQuest` with `quest == nullptr` → call cleanup → expect no crash; document `RemoveWorldQuestTask` null contract.
2. **Inclusive time boundary** (L2876): `ResetTime == now` → exactly one cleanup; `ResetTime == now + 1` → no cleanup.
3. **Idempotency/erasure** (H2): two consecutive invocations on the same expired entry → assert single vs. repeated `RemoveWorldWorldQuestTask`/`SetWorldState` side effects and whether the entry is retained.
4. **Reentrancy** (H3): instrument `SetWorldState` to mutate `_worldQuest` during iteration → assert no invalidation.
5. **Empty/oversized `ItemList` serialization** (H6): empty list and max-size list → assert parameter count and stream length agree with the prepared-statement layout.
6. **Format compliance** (H5): build with strict format warnings on Linux64 and Windows64 → surface `time_t`/`%u` diagnostics.
7. **Overlapping invasions** (H4): two concurrent legion-invasion expirations → assert `WorldLegionInvasionZoneID` is not zeroed while another invasion remains active.

## 6. Verdict

No defect is confirmed from this window alone; items H1–H7 are **hypotheses requiring evidence beyond lines 2852–2896** (notably `RemoveWorldQuestTask`, `_worldQuest` erase sites, `ResetTime`'s declaration, and prepared-statement schema). Recommended next step: extend the read-only window to those definitions before any integration decision. **No native gameplay changes proposed.**