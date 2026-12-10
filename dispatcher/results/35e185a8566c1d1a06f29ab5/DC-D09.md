# DC-D09 Atlas

Unverified candidate findings from limited excerpts.

# Report: Native Legion auction bid admission vs. isolated A013 fence

**Scope.** Evidence is limited to the single supplied blob (`DemonCore-Legion/DemonCore/src/server/game/Handlers/AuctionHouseHandler.cpp`, `947daac3…`) covering `HandleAuctionPlaceBid` at lines 379–475. The function is **truncated at line 475**; the buyout branch, transaction commit/rollback, and seller-notification tail are not visible. This is not a complete audit.

## 1. What the native path already guarantees (with line evidence)

| Guarantee | Evidence |
|---|---|
| Global serialization of auction state | `std::lock_guard` on the recursive auction-manager mutex at L396, held across lookup (L398–399), all validation, money mutation, in-memory state write, and DB statement append |
| Lookup/admission validity | Auction exists and bidder ≠ owner (L401–406); auction not expired (L408–413) |
| **Strict monotonicity of the bid value** | Rejects `BidAmount <= auction->bid` or below start bid (L424–426) — the native "revision" is the bid amount itself, checked under the same lock |
| Minimum increment / buyout bypass | L428–435 (`GetAuctionOutBid()` increment unless buyout) |
| Funds sufficiency **before** deduction | `HasEnoughMoney` at L437–442, evaluated under L396 |
| **No duplicate money changes per bid** | The three deduction branches at L446–460 are mutually exclusive: same-bidder delta (L450–451), outbid refund-by-mail + full debit (L454–456), first-bid full debit (L459–460). Exactly one debit per admitted request; refund goes to mail, not to an in-place credit |
| Single DB unit for the bid mutation | One `CharacterDatabaseTransaction` opened at L444; the `CHAR_UPD_AUCTION_BID` update (3 params: bidder, bid int64, auction id) appended once at L466–470; outbid mail statements appended into the *same* transaction (L455) |
| In-memory and statement state agree | `Bidder`/`bid` updated at L462–463 immediately before the statement is built from them (L467–468) |
| Explicit width/type note | L468 comment: bid persisted as `int64`, historical truncation of bids > 2^32 copper in `AuctionEntry::SaveToDB` — a known type hazard in this field |

## 2. Native gaps / uncertainties visible in the snippet

- **Silent rejection**: L425–426 returns with no `SendAuctionCommandResult`, unlike every other rejection (L404, L411, L433, L440). Client cannot distinguish this from success timeout.
- **Money change is not inside the DB transaction**: `ModifyMoney` (L451/456/460) mutates in-memory character state; only the auction row (and mail) is transactional. A DB abort after L460 would leave memory debited unless a compensating path exists beyond L475 — **not visible**.
- **`HasEnoughMoney` vs delta**: same-bidder branch debits only the delta but the check tests the full amount (L437 vs L451) — conservative, not a defect, but a predicate mismatch.
- **Account-sharing check is commented out** (L415–422), so cross-character bids by one account are admitted.
- **Lock scope is global, not per-auction**: correctness of the fence depends entirely on every other money writer (trainers, vendors, mail COD, other auction handlers) also taking L396. Concurrency with handlers that do not take this lock is **unverified here**.
- **Commit/rollback point, buyout affordability branch, and seller notification** are past the truncation (L475) — cannot be confirmed.

## 3. A013 as a standalone monotonic request/revision predicate

**It can guarantee:** admission ordering (accept only strictly greater revision), at-most-once acceptance of a given revision value, and rejection of equal/regressed revisions — *provided* check-and-advance is atomic with respect to the state it fences.

**It cannot guarantee (by construction):**
- Money correctness: no funds check, no debit, no refund/mail path, no protection against double-spend of the same balance.
- Atomicity with side effects: a predicate alone does not bind the admitted request to the single `ModifyMoney` + `CHAR_UPD_AUCTION_BID` pair; it cannot prevent duplicate money changes unless it is *inside* the same critical section as L444–470.
- Ownership, expiry, increment, or auctioneer-interaction checks (L386–435).
- Any DB durability: no transaction begins or commits inside a predicate.
- **It must not invent a transaction ID.** The native path has exactly two identity anchors: `auction->Id` (L469) and the opaque `CharacterDatabaseTransaction` (L444). A013 must key on one of these or on the packet's existing `AuctionItemID`; no synthetic tid, donor GUID, or external identifier may be introduced.
- It must not reuse `packet.BidAmount` as a revision: a client-supplied, money-denominated value (L381) is untrusted and its type is the historically truncated field (L468).

## 4. Compatibility gaps

1. **No revision/sequence column exists** in the evidence: `CHAR_UPD_AUCTION_BID` carries only 3 parameters (L467–469). A013 requires a schema/`SaveToDB` change not present in this blob.
2. **Semantic mismatch**: native monotonicity is enforced on a *currency amount* (L425) under a *global* lock (L396). A013's revision is a different domain; mapping bid→revision is not defined anywhere in the snippet.
3. **Lock-domain mismatch**: an "isolated fence" evaluated outside L396 races the in-memory `auction->bid` read/write at L425/L463.
4. **Width/signedness**: must match the `int64` convention at L468 and avoid the >2^32 truncation noted there.
5. **Behavioral change risk**: replacing the silent return at L425–426 with a fence result changes observable client traffic.

## 5. License uncertainty

No license header or `LICENSE` file was supplied. Path and API surface (`TC_LOG`, `CharacterDatabaseTransaction`, `CHAR_UPD_AUCTION_BID`) are consistent with a TrinityCore-derived codebase, which is commonly GPL-2.0, but **this is not verified from the evidence**. Any A013 patch's license compatibility is therefore undetermined; do not assume permissive terms.

## 6. Suggested tests (none executed; evidence-only)

1. Two concurrent bids on one auction under L396 → strictly one admission, monotonic `bid`.
2. Bid equal to current bid / below start bid → silent return, no money delta, no DB row change (L425).
3. Same-bidder re-bid → exactly the delta debited once (L451), prior bid not re-debited.
4. Different-bidder outbid → exactly one full debit for the new bidder, one refund statement to the old bidder, both in the same transaction (L455–456, L444).
5. Insufficient funds → no debit, no statement append (L437–442).
6. Expired auction and self-bid → no money change (L401, L409).
7. Transaction abort after L460 → verify memory vs DB consistency (gap in §2).
8. A013: equal revision rejected, regress rejected, revision > current accepted exactly once; confirm no new identifier appears in the persisted statement set.
9. Regression: buyout path and seller notification after L475 (blocked until full source is supplied).

**Limitations:** single truncated file; no tests run; no verification of commit semantics, buyout branch, lock interaction with other money writers, or licensing. Not a complete audit.