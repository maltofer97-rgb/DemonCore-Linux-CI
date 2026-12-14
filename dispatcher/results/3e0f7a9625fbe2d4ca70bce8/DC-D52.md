# DC-D52 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Economy Audit — `HandleAuctionRemoveItem` window (partial, not a complete audit)

## Scope
- Path: `DemonCore-Legion/DemonCore/src/server/game/Handlers/AuctionHouseHandler.cpp`
- Blob: `947daac3e9f0de77b37252407d58f4a73ab92547`, lines 496–540 only.
- Donor README: not supplied in the data; no context comparison performed.
- Window is truncated mid-function (line 540 ends the supplied text); conclusions about control flow after line 540 are unavailable.

## Native evidence (observations, not defects)
1. Lines 496–509: tail of a preceding handler. Mails are written under one transaction (497–499), the auction row is deleted (501), then in-memory state is mutated — `RemoveAItem` (504) and `RemoveAuction` (505) — *before* inventory/gold save (507) and `CommitTransaction` (508). The comment at 496 explicitly states intent to keep mails transactional.
2. Line 511: handler entry; line 515 validates `packet.Auctioneer` via `GetNPCIfCanInteractWith` (untrusted packet field gated by NPC flag/distance check); failure logs and returns (516–520).
3. Lines 522–523: a gameplay mutation (removal of Feign Death aura) occurs on a validated-interaction packet, *before* any auction lookup (528) or transaction work.
4. Line 525: recursive auction-manager lock acquired; line 530: `BeginTransaction` opened while the lock is held; line 528 lookup uses `packet.AuctionItemID` directly (untrusted), scoped to the auctioneer's faction house (527).
5. Line 531: ownership gate (`auction && auction->Owner == player->GetGUID()`). Line 536: bidder-present branch; 538–540: auction-cut affordability check that can `return` after the transaction was already begun at 530 and while the lock is held (RAII releases the lock; the transaction object is not committed in the supplied lines).

## Specific reproducible safety hypotheses (unverified)
- **H1 — Abandoned transaction on early return:** if line 540 returns (owner lacks cut funds), or line 531's condition fails, the transaction begun at 530 is never committed in the visible window. If any statement had been queued before such a return (not visible here), state could diverge; if none, this is a benign no-op. Depends on transaction-destructor semantics not shown in this window.
- **H2 — Memory/DB divergence on commit failure (preceding handler):** if `CommitTransaction` at 508 fails or the process dies between 505 and 508, in-memory auction/AItem are already removed while DB rows (501) may still exist — auction row and cached item could disagree after restart. Hypothesis only; commit-failure handling is outside the window.
- **H3 — Side effect before validation:** line 522–523 aura removal occurs even when the subsequent lookup at 528 fails (bogus `AuctionItemID`), so an invalid auction packet still changes player state. Behavior, likely intended; not established as a defect.
- **H4 — Refund shortfall unknown:** lines 536–540 check only `auctionCut` against the owner's balance. Whether the bidder's full bid is also covered, and the ordering of those two debits, is beyond line 540 and cannot be assessed.
- **H5 — Lock-held transaction latency:** transaction open/commit under the global auction lock (525 vs 530) may serialize economy operations — performance hypothesis, not a safety defect.

**No confirmed defect is asserted from this window.**

## License uncertainty
No license header, SPDX tag, or COPYING reference appears in the supplied lines. TrinityCore-derived forks are commonly GPL-2.0, but that is inference, not evidence from this data. **License metadata absence is not clearance; no redistribution or derivative-use conclusion is offered.**

## Compatibility gaps
- Packet type `WorldPackets::AuctionHouse::AuctionRemoveItem` and the `AuctionItemID` width/endianness are not visible; a Legion-pinned struct may differ from other forks.
- `GetAuction`, `GetAItem`, `BeginTransaction`/`CommitTransaction` semantics and failure handling are referenced but not defined in-window.
- Post-line-540 control flow (cleanup, response packet, bidder refund) is truncated — any claim about complete handler behavior would be unsupported.

## Proposed isolated boundary tests (no gameplay changes; run in test harness only)
1. Nonexistent `AuctionItemID` with valid auctioneer → expect no transaction statements, no state change beyond 522–523.
2. Valid auction owned by another player → expect no mutation, no commit, log only (line 531 path).
3. Owner with balance below `auctionCut`, bidder present → exercise line 540 return; assert no partial mail, no inventory/gold delta, no orphaned transaction statements.
4. Owner with balance exactly equal to cut → assert both cut and (unknown) bidder refund settle atomically; fails until H4 is resolved from full source.
5. Feign Death active + invalid auction ID → assert aura removed (documents H3 as intended behavior or surfaces it as a defect).
6. Simulated commit failure after line 505 → assert DB/in-memory auction consistency on reload (tests H2).
7. Concurrent remove of the same auction from two sessions → assert lock at 525 yields a single winner, loser sees no partial state.

All results above are hypotheses pending full-source and integration evidence; no native code was modified or executed.