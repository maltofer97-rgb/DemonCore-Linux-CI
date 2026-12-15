# DC-D75 Titan

Unverified candidate findings from limited excerpts.

# Read-only source audit — pinned window only

**Target:** `DemonCore-Legion/DemonCore/src/server/game/Globals/ObjectAccessor.cpp` @ `0bd0b4b8afc25023f8739ab0ff64a1974a78a0a0`, lines 266–310.
**Limits:** This is a window audit, not a complete audit. Decisive dependencies (`HashMapHolder::Visit` lock semantics, `WorldObject/Player::AddDelayedEvent` cancel semantics, `Player` destructor, `WithPlayer`) are outside the window. No donor README was supplied in the data, so no README comparison is possible. No runtime or integration evidence was gathered.

## Primary safety hypothesis (reproducible, unverified)

**H1 — TOCTOU deferred-execution lifetime hazard in `PostToPlayer` (L268–281).**
- Evidence: delete-state guards (`IsDelete`/`IsPreDelete`, L272–273) and the in-world guard (L275–276) are evaluated only at **enqueue** time, under the holder visit (L270). A raw `Player*` is then captured by value into a deferred callback (L278) with a caller-controlled `delay` (L268, L278).
- Hypothesis: with `delay > 0` (or any dispatch that occurs after the enqueue tick), a player may enter pre-delete/delete state, leave the holder, or be destroyed between L272–276 and execution of the L278 lambda. `action(player)` would then run against stale/invalid state **unless** `AddDelayedEvent` guarantees cancel-or-flush-on-destroy. That guarantee is not visible in this window.
- Status: **hypothesis, not an established defect.** The structural gap (check under lock at enqueue, use outside that moment at dispatch) is real; whether it is exploitable depends entirely on out-of-window code.
- Secondary note: the return value (L270, L279–280) means "enqueued", not "executed" — an API semantics trap for callers.
- Micro-note: `action` is moved into the inner lambda (L278); any `Visit` semantics permitting re-entry of the visitor would consume a moved-from function — no evidence of that here.

## Secondary hypotheses (lower confidence, unverified)

- **H2:** `SendToPlayer` (L283–286) and `IsPlayerOnline` (L288–291) delegate to `WithPlayer` (out of window). If `WithPlayer` lacks the `IsDelete`/`IsPreDelete` checks applied at L272–273, these paths may act on deleting players, and holder-based "online" (L290) may diverge from session-based status for logging-out players.
- **H3:** `FindUnit`/`FindGameObject`/`FindCreature` (L293–306) return raw in-world pointers with no lifetime contract in the window; validity is presumably frame-scoped. Standard hazard, not a defect by itself.
- **H4:** `FindPlayerByName` (L308–310) normalizes the name via `sObjectMgr->GetRealCharName` **before** lookup (L310) — defensively good against case/alt-character name spoofing. But the lookup body and empty-normalization handling lie beyond L310 and cannot be assessed here.
- **H5 (performance surface):** `IsPlayerOnline` (L288–291) performs a lambda construction plus holder visit per call; if invoked from hot or network-triggered paths, it is heavier than a direct membership check. Call sites are outside the window.

## Actual defects

None demonstrable from this window alone. The guards at L272–276 show defensive intent; no memory-safety claim can be made without the `AddDelayedEvent`, `Visit`, and `WithPlayer` implementations.

## License uncertainty

- No license notice appears in the window; no LICENSE file or donor README was supplied.
- Lineage context only: this is a Legion-era TrinityCore-derived fork, so GPL-2.0-class upstream obligations plausibly apply, but fork history and upstream relicensing are unverified. **License metadata is not clearance** — treat this code as uncleared for redistribution/integration until the repository's actual LICENSE and provenance are pinned.

## Compatibility gaps

- Fork-specific APIs with no guarantee of portability: `PlayerScope` (L268, L275), `IsPreDelete()` (L272), `AddDelayedEvent(uint64, lambda)` (L278), Legion-era `ObjectGuid` usage throughout.
- `GetRealCharName` (L310) is `ObjectMgr`-dependent; name-normalization behavior differs across cores, so lookup results may not be portable.
- Backporting these lines to other core generations (different ObjectAccessor/event-processor idioms) would not be drop-in and would require re-auditing the destination lifecycle model.

## Proposed isolated boundary tests (fakes/harness only; no gameplay changes)

1. **T1 (control):** Player in holder, not deleting, in world → `PostToPlayer` returns true; exactly one deferred action enqueued (L270–280).
2. **T2 (decisive for H1):** Enqueue with `delay > 0`, then mark the fake player pre-delete/delete before dispatch → assert the action never executes on the stale player. Requires a fake `Player` exposing `AddDelayedEvent` to observe cancel/flush-on-destroy. T2's outcome is what promotes or demotes H1 to a defect.
3. **T3:** Enqueue, then remove the player from the holder before dispatch (logout completes) → action must not execute; prior `true` return must not imply execution.
4. **T4:** `scope = InWorld` with an out-of-world player → returns false, no enqueue (L275–276).
5. **T5:** `IsPlayerOnline` for a logging-out player still held → compare to session-based status; document divergence as H2 evidence (not necessarily a bug).
6. **T6:** `SendToPlayer` to a deleting-but-held player → check guard parity with L272–273 (needs `WithPlayer` source pinned first).
7. **T7:** `FindPlayerByName` with mixed-case/alt-character names and a normalizing-to-empty name → assert defined outcomes; unbounded until lines past 310 are pinned.

## Recommendation

No native code or gameplay changes. To resolve H1, pin companion windows first: `HashMapHolder::Visit` (lock scope), `WorldObject/Player::AddDelayedEvent` (cancel semantics), the `Player` destructor/delayed-event drain, and `WithPlayer`. Until then, treat `PostToPlayer` with nonzero delay as carrying an unresolved lifetime assumption; any mitigation (e.g., re-checking delete state at dispatch time) requires full integration evidence.