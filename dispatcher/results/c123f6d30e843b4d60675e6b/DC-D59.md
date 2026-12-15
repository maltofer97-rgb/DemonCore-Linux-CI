# DC-D59 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Economy Audit — AuctionHouseHandler.cpp (pinned window)

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Handlers/AuctionHouseHandler.cpp` @ `947daac3e9f0de77b37252407d58f4a73ab92547`, lines 560–604 only. Not a complete audit. No donor README, LICENSE, or commit message was supplied with this window; only the code blob is present.

---

## 1. Evidence found in-window (native file/line)

| Lines | Observation |
|---|---|
| 560–562 | Defensive branch annotated "this code isn't possible ... maybe there should be assert"; logs a CHEATER line and returns. Any `trans` declared before line 560 (outside window) is dropped on this path — cleanup behavior unverifiable here. |
| 566 vs 570–572 | `SendAuctionCommandResult(... AUCTION_CANCEL, ERR_AUCTION_OK)` is emitted **before** `SaveInventoryAndGoldToDB(trans)` → `auction->DeleteFromDB(trans)` → `CharacterDatabase.CommitTransaction(trans)`. Notification precedes durable commit. |
| 574–576 | `auction->itemEntry` and `auction->itemGUIDLow` are read **after** the commit at 572, and `RemoveAuction` at 576 releases the object. Ordering is currently read-then-release, but liveness of `auction` across `DeleteFromDB`/`CommitTransaction` is a callee contract not visible here. |
| 571 vs 576 | Item reclamation/mailing to the original owner is not visible in this window; only `DeleteFromDB` + `RemoveAuction` appear. Return-of-item path is outside the window. |
| 583–588 | Client-supplied `packet.Auctioneer` is gated by `GetNPCIfCanInteractWith(...)`; failure path returns without a packet (good). Depth of distance/faction/flag checks is in the callee, not visible. |
| 590–591 | If `UNIT_STATE_DIED`, `SPELL_AURA_FEIGN_DEATH` is removed — an aura/state mutation triggered by a read-only list request. |
| 593 vs 597–598 | `GetAuctionsMap(creature->getFaction())` result is dereferenced at 598; **no null/validity check** appears between 593 and 598. Pointer is also captured outside the lock taken at 597 (TOCTOU window, likely benign if auction maps are process-lifetime — unverified). |
| 597 | `std::lock_guard<std::recursive_mutex>` around `BuildListBidderItems` — correct pattern. The corresponding lock scope for the cancel path is **not** visible in this window. |
| 600–601 | `DesiredDelay = 300` suggests server-side pacing, but no per-session rate/paging bound is visible for list requests in this window. |
| 604 | Window truncates at the declaration of `HandleAuctionListOwnerItems` — owner-list body unaudited. |

---

## 2. Specific reproducible safety hypothesis (UNVERIFIED — not a confirmed defect)

**H1 — success/persistence divergence on cancel:** If `CharacterDatabase.CommitTransaction(trans)` at line 572 fails or throws after the client was told `ERR_AUCTION_OK` at line 566, the client believes the auction is canceled while (a) the DB row may persist and (b) the in-memory object is released at line 576. Expected observable: an auction that reappears after restart, or an item simultaneously mailed and still auctioned.

Reproducibility condition: fault injection at the commit boundary between lines 566 and 576. **Depends on callee behavior (rollback semantics of `DeleteFromDB`, exception policy of `CommitTransaction`) that is outside this window — therefore hypothesis, not defect.**

**H2 — post-commit lifetime of `auction` (lines 574–576):** reads of `auction->itemEntry`/`itemGUIDLow` after `CommitTransaction`. Safe under the current "read then `RemoveAuction`" ordering *if* neither callee invalidates the object. Fragile ordering, not proven unsafe.

**H3 — null `auctionHouse` (line 593 → 598):** no guard visible; needs `GetAuctionsMap` callee evidence before promotion to defect.

**H4 — feign-death aura stripping (line 591):** a *list* packet mutates aura state; needs spell/aura-system evidence to assess impact.

No defect is claimed. Every item above is gated on code outside lines 560–604.

---

## 3. Isolated boundary tests (no native gameplay changes)

1. **Commit-failure injection (H1):** cancel an auction with a forced DB commit failure between lines 566 and 572. Assert: no success packet precedes durable commit; memory and DB agree after recovery/restart.
2. **Pre-commit early return:** cancel with a nonexistent or foreign `AuctionItemID`. Assert: line 561 log emitted, no packet at 566, no DB write, no in-memory removal, no leaked/pending transaction.
3. **Auctioneer gate:** list-bidder request with a non-auctioneer, wrong-faction, out-of-range, or nonexistent `packet.Auctioneer`. Assert: early return at 587 with zero packets and zero aura mutation.
4. **Auction-map guard (H3):** exercise line 593 with a creature faction that yields no/invalid auction map. Assert: no dereference at 598.
5. **Concurrency sweep:** hammer cancel (path of lines 560–577) against list-bidder (579–602) and list-owner. Assert: lock coverage of the cancel path equals that of line 597; no torn reads of `itemEntry`/`itemGUIDLow`.
6. **Feign-death state (H4):** hunter in feign death issues list-bidder. Assert: aura removal at 591 produces no desync between `UNIT_STATE_DIED` and aura table.
7. **Volume/pacing:** sustained list-bidder requests with maximal result sets. Assert: `DesiredDelay = 300` actually bounds server cost.

---

## 4. License / provenance uncertainty

- No LICENSE file, SPDX header, copyright line, or donor README accompanies this window. **License metadata is not clearance**; provenance of this blob relative to upstream TrinityCore (GPLv3 lineage expected for this file family) is unverified.
- Absence of a donor README means no compatibility, branch, or patch-stacking context could be cross-checked — README comparison was not possible from supplied data.

## 5. Compatibility gaps (unverified, needs build/integration evidence)

- `GetNPCIfCanInteractWith`, `GetAuctionsMap`, `SendAuctionCommandResult`, `BuildListBidderItems`, `SaveInventoryAndGoldToDB`, `DeleteFromDB`, `CommitTransaction` signatures and return/exception contracts are outside the window.
- GUID width: `packet.Auctioneer.GetGUIDLow()` narrowed to `uint32` in the log at 586 — consistent with Legion-era types, but a mismatch with 64-bit GUID builds would be a compile/runtime gap.
- `WorldPackets::AuctionHouse::AuctionListBidderItemsResult` fields (`TotalCount`, `DesiredDelay`, `Write()`) and the `AUCTION_CANCEL`/`ERR_AUCTION_OK` enums must exist in this tree.
- `std::recursive_mutex` usage implies a specific core threading model; no evidence of lock coverage for lines 568–576.

**No native gameplay changes are proposed.** Promotion of any hypothesis above to a defect requires full integration evidence including callee bodies and the cancel-path lock scope.