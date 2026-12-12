# DC-D28 Atlas

Unverified candidate findings from limited excerpts.

# Economy Audit — AuctionHouseHandler.cpp (DemonCore-Legion, pinned window)

**Scope:** Read-only review of the supplied blob window only (`DemonCore-Legion/DemonCore/src/server/game/Handlers/AuctionHouseHandler.cpp`, commit `947daac3e9f0de77b37252407d58f4a73ab92547`, lines 219–263). No repository checkout, no build, no runtime verification. This is **not** a complete audit; no actual defect is confirmed.

## Native evidence (path:line)

- `AuctionHouseHandler.cpp:219` — item resolved by GUID via `_player->GetItemByGuid(packetItem.Guid)`; **no null-check visible within the supplied window** before use at `:224`.
- `AuctionHouseHandler.cpp:221` — auction duration scaled by `RATE_AUCTION_TIME`.
- `AuctionHouseHandler.cpp:222` — auction house map selected from `creature->getFaction()`.
- `AuctionHouseHandler.cpp:224` — deposit computed from `auctionHouseEntry`, `packet.RunTime`, `item`, `finalCount` (note: `packet.RunTime`, not the scaled value from `:221`).
- `AuctionHouseHandler.cpp:225-231` — balance check precedes `ModifyMoney(-deposit)`; insufficient funds returns without mutation.
- `AuctionHouseHandler.cpp:233-234` — `AuctionEntry` allocated and ID generated **before** auctioneer-data validation.
- `AuctionHouseHandler.cpp:236-237` — under `CONFIG_ALLOW_TWO_SIDE_INTERACTION_AUCTION`, `houseId` is forced to `AUCTIONHOUSE_NEUTRAL` regardless of `:222`/`:224` inputs.
- `AuctionHouseHandler.cpp:240-247` and `:250-257` — both auctioneer-data failure paths refund the deposit and `delete AH`.
- `AuctionHouseHandler.cpp:260-263` — `AHEntry` lookup failure sends an error result; **the window ends at line 263 without showing refund or deallocation statements**.

## Safety hypotheses (unverified — not established defects)

1. **Truncated failure path (`:261-263`).** The `!AHEntry` branch shows error send but no visible refund/`delete` within the window. H0: deposit is not refunded and/or `AH` leaks on this branch (asymmetric with `:245`, `:255`). H0 rejected only if lines beyond 263 contain the refund — unverifiable from this window.
2. **Null item dereference (`:219` → `:224`).** If `GetItemByGuid` can return null at this point, `GetAuctionDeposit(..., item, ...)` may dereference it. H0: a preceding check outside the window (before line 219) guarantees non-null. Cannot confirm either way.
3. **Deposit/runtime mismatch (`:221` vs `:224`).** Duration is scaled by `RATE_AUCTION_TIME` but deposit uses raw `packet.RunTime`. H0: intentional (deposit priced on base duration). Potential economy skew if config ≠ 1.0 — hypothesis only.
4. **Deposit source vs. final house mismatch (`:222`, `:224` vs `:236-237`).** Deposit is derived from `auctionHouseEntry`/creature faction, but under two-side config the listing lands in `AUCTIONHOUSE_NEUTRAL`. H0: `auctionHouseEntry` is resolved consistently elsewhere; otherwise fee/routing divergence.

## License / metadata

No license text is present in the supplied window. License metadata (e.g., upstream TrinityCore GPL lineage) is **not clearance** for redistribution, derivative works, or retail-derived content. No LICENSE file, copyright headers, or contribution provenance was examined. License status: **uncertain**.

## Compatibility gaps

- Legion-era packet fields (`RunTime`, `finalCount`, `Auctioneer`) and config flag `CONFIG_ALLOW_TWO_SIDE_INTERACTION_AUCTION` may not exist in later cores; symbol/ABI drift untested.
- `GenerateAuctionID` sequencing and `AuctionHouseObject` ownership semantics differ across forks; cross-version port risk unverified.
- No evidence reviewed for how `sAuctionMgr->GetAuctionDeposit` handles the specific `item`/`finalCount` contract.

## Proposed isolated boundary tests (no native changes)

1. **T1 — AHEntry-null path:** force `GetAuctionHouseEntry` to fail; assert player balance unchanged (deposit refunded) and no leaked `AuctionEntry`. (Tests H1.)
2. **T2 — Invalid item GUID:** submit a sell with a non-existent GUID; assert graceful error and no crash. (Tests H2.)
3. **T3 — Rate matrix:** run with `RATE_AUCTION_TIME` at 0.5/1.0/2.0; assert deposit-vs-duration invariant holds as designed. (Tests H3.)
4. **T4 — Two-side config on/off:** assert deposit basis matches the house actually used for the listing. (Tests H4.)

## Verdict

No native gameplay changes. All items above are **unverified hypotheses** pending full-window context, integration evidence, and the boundary tests; none can be reported as an actual defect from this window alone.