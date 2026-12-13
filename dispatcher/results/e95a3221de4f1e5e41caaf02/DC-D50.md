# DC-D50 Titan

Unverified candidate findings from limited excerpts.

# Read-Only Window Audit — World.cpp @ 61c1efc5 (lines 4206–4250)

**Scope limitation:** Single pinned window only. Lines 4222 and 4227 are truncated mid-column-list in the supplied text; the initialization of `previous`/`pending`, the query producing `states`, the schema, and the use of `savedSlot`/`live`/`pending` after line 4250 are all outside evidence. This is **not** a complete audit.

## Primary reproducible safety hypothesis (line-evidenced, outcome unverified)

**Silent DB failure is conflated with "empty snapshot", triggering a destructive mass rating reset.**

- Lines 4214–4215: the row-count helper returns `0` both when the table is empty *and* when the query itself fails (missing table, schema drift, revoked SELECT). Failure and emptiness are indistinguishable.
- Line 4242: `known` is derived solely from that count.
- Lines 4247–4248 + 4232–4233: `known == false` routes to `reset()`, which zeroes rating, best, bestWeek, games, wins, weekly counters for **every row** and stamps MMR with the configured start value.
- Lines 4249–4250: the log then reports "the new season starts from zero" — a misleading message if the real cause was a failed read of an existing snapshot.

**Reproduction sketch (isolated DB, prose steps):** seed the world-state row so `previous != season` for a season whose snapshot table contains real data; then make the snapshot table unreadable (drop it or deny SELECT) before startup. Predicted per the visible logic: all live ratings are wiped. Whether the real binary reproduces this depends on code outside the window — **hypothesis, not a confirmed defect.**

## Secondary hypotheses (unverified)

- **H-A — Uncontrolled default of `previous` (lines 4240–4244):** the transition branch fires purely on `previous != season` and unconditionally writes a snapshot under `previous`'s slot before resetting/restoring. If a missing world-state row leaves `previous` at a sentinel default, first boot could both pollute a bogus season slot (line 4243) and mass-reset. Depends on initialization outside the window.
- **H-B — Destructive snapshot overwrite (lines 4221–4222, 4243):** `save` always deletes existing rows for a season slot before re-inserting current live data; snapshots are unversioned. If world-state manipulation ever makes `previous` revisit an already-archived season, the historical snapshot is irrecoverably replaced. The destructive-overwrite property itself is **actual in-window behavior**; its reachability is unverified.
- **H-C — Destructive restore (line 4226):** restore deletes the entire live table without a predicate before re-inserting from the snapshot. A partial/stale snapshot therefore becomes the whole live table; rows absent from the snapshot are lost. Actual in-window semantics; defect status depends on intent and on whether any non-transactional writer can create partial snapshots (unverified).
- **H-D — Ternary state parsing (lines 4206–4208):** any result row whose state id is not `WS_PVP_SEASON_APPLIED` is written into `pending`; duplicates are last-wins with no visible ordering guarantee. Safe only if the upstream query is tightly scoped to the two expected state rows — the query is outside the window.
- **Latent hardening note, not a defect:** the count helper interpolates its argument into the FROM clause (line 4214), and one caller (line 4236) already passes a full WHERE fragment. All in-window call sites are constants or formatted from a `uint32`, so no injection is demonstrated; the sink is fragile for future callers.

## Proposed isolated boundary tests (no gameplay or native changes)

1. **Failure-vs-empty:** empty snapshot table vs. unreadable snapshot table, same world state; compare outcomes — this directly tests the primary hypothesis.
2. **Missing state row:** run with the `WS_PVP_SEASON_APPLIED` row absent, present once, and duplicated; record `previous`/`pending` outcomes and whether an unintended reset fires.
3. **Slot overwrite:** pre-seed season slot N with snapshot S1, live data D2, world state pointing back at N; assert whether S1 survives.
4. **Partial restore:** snapshot with a strict subset of live guids; assert live table equals snapshot exactly post-commit (tests H-C).
5. **Commit atomicity:** force a constraint failure inside the transaction; assert no partial application (live table untouched, no snapshot written).
6. **Extremes:** season values 0 and UINT32_MAX via world state; assert no sentinel collision and no malformed SQL.
7. **Schema drift:** run against a snapshot table lacking `archived` or `bestWeekLast`; assert the transaction aborts cleanly and check for a startup retry loop (world-state update path is outside the window).

## Compatibility gaps

- Runtime dependency on two tables with an exact 13-column layout (`season`, ten stat columns, `archived`) — the migration is outside the window; absence means SQL failure at commit.
- `UNIX_TIMESTAMP()` (line 4222) is MySQL-specific; portability depends on the DB layer's supported backends.
- `CONFIG_ARENA_START_MATCHMAKER_RATING` and `WS_PVP_SEASON_APPLIED` must exist; their definitions are outside the window.
- Truncated column strings at 4222/4227 cannot be arity-checked against the schema from this evidence.

## License uncertainty / donor context

No LICENSE file or donor README was supplied with this window. Trinity-style identifiers (`TC_LOG_INFO`, `CharacterDatabase`) suggest TrinityCore (GPL-2.0) heritage, but that is metadata-level inference from naming, **not clearance**; "Legion"-era forks frequently merge sources of mixed provenance. Independent license verification is required before any redistribution or code reuse.

## Recommendation

No native changes proposed — the primary hypothesis and H-A through H-D each require integration evidence (upstream query, state initialization, post-4250 verification logic, schema) before any fix is justified. Run the isolated tests above against a scratch database first.