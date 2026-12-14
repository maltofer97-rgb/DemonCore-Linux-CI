# DC-D48 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Economy Audit — AuctionHouseHandler.cpp (DemonCore-Legion)

Scope: single pinned window only (lines 331–375, blob `947daac…`). Lines <331 (packet validation, deposit/gold deduction, clone construction) and >375 (rollback/error paths) were **not supplied**, so no defect below is confirmed. This is not a complete audit.

## 1. Path / window / license

- File: `DemonCore-Legion/DemonCore/src/server/game/Handlers/AuctionHouseHandler.cpp` @ `947daac3e9f0de77b37252407d58f4a73ab92547`, lines 331–375.
- **License uncertainty:** no license header, LICENSE file, or attribution metadata appears in the supplied data. License metadata (if any, elsewhere) is not clearance. Redistribution/compatibility obligations are unverified.
- **Donor README:** not present in supplied data; no donor context available for comparison. Nothing in this report is derived from a donor README.

## 2. Native evidence (line-cited observations)

| Lines | Observation |
|---|---|
| 347, 350 | `GetItemByGuid` result dereferenced at 350 with no null check visible in-window. |
| 350 vs 359 | Exact-equality branch at 350; the `else` at 359 computes `GetCount() - v.UseCount` with no in-window comparison of `UseCount ≤ GetCount`. |
| 350–361 | Quest-removal check (`ItemRemovedQuestCheck`) appears only on the partial-stack path (361); full-stack delete path (352–355) shows no equivalent call in this window. |
| 340–341 vs 343–370 | Auction + item registration (`AddAItem`, `AddAuction`) occurs **before** the DB transaction is opened (343) and committed (370). No compensating action visible within 331–375. |
| 336 | `expire_time` derives from `auctionTime`, computed upstream (not in window). |
| 345, 355 | Loop iterates `packet.Items`; same-GUID entries are not de-duplicated within the window; a fully deleted `item2` is freed at 355 while the loop continues. |
| 372–375 | Success response and achievement criteria fire after commit (370); no failure branch visible in-window. |

## 3. Unverified hypotheses (NOT confirmed defects)

- **H1 — null/UAF deref:** a GUID absent from inventory, or duplicated across `packet.Items` entries (first entry frees at 355, later lookup at 347), yields a null or stale pointer dereferenced at 350. Upstream validation (lines <331) may already reject this.
- **H2 — unsigned underflow:** if `UseCount > GetCount` reaches line 359, the stack count wraps to a near-maximal value → economy inflation. Depends entirely on validation not supplied in this window.
- **H3 — partial atomicity:** registration at 340–341 is outside the transaction begun at 343; a mid-loop or commit failure could leave an auction referencing an item whose source-stack deletion is incomplete (or vice versa). Rollback handling lives outside the supplied window.
- **H4 — deposit/gold consistency:** gold deduction is not visible in 331–375; atomicity of gold vs. item movement is unverifiable here.
- **H5 — quest-credit divergence** between full- and partial-stack branches (352–355 vs. 361).
- **H6 — `UseCount == 0`** or extreme `auctionTime` producing degenerate auctions/expiry, if not rejected upstream (336).

No item above is asserted as an actual defect; each requires upstream-window evidence plus test confirmation.

## 4. Compatibility gaps

- API surface: `GameTime::GetGameTime()`, `ObjectGuid::Empty`, `CharacterDatabaseTransaction`/`BeginTransaction`, `sAuctionMgr`, `AuctionHouseEntry`, `AUCTION_SELL_ITEM`, `CRITERIA_TYPE_CREATE_AUCTION` — modern-TrinityCore-style conventions on a Legion (7.x) fork; porting to older/other cores requires nontrivial API mapping.
- Protocol: `packet.Items` with per-entry `Guid`/`UseCount` implies a multi-entry sell packet. Client build ↔ packet layout compatibility is unverified; no inference about retail client behavior is made here.
- Fork divergence: multi-item auction selling cannot be assumed to match any other implementation; treat as fork-specific until protocol evidence exists.

## 5. Proposed isolated boundary tests (no gameplay changes)

1. **Missing GUID:** submit a sell referencing a GUID not in inventory → expect clean rejection; crash confirms H1.
2. **Duplicate GUID:** two entries with the same GUID in one request (one full-stack, one partial) → observe crash/double-decrement; confirms H1/H2 interaction.
3. **UseCount boundary:** `UseCount == GetCount` (line 350 exact boundary), `UseCount == 0`, `UseCount = GetCount + 1` → check for wrapped stack count (H2).
4. **Transaction failure injection:** abort/fail the commit after 343, before 370 → verify whether auction registration at 340–341 is compensated (H3).
5. **Gold atomicity:** force failure between deposit charge and commit → verify refund path (H4).
6. **Quest item split:** auction a partial stack of a quest-relevant item vs. a full stack → compare quest-credit outcome (H5).
7. **Expiry extremes:** minimum/maximum permitted `auctionTime` → verify `expire_time` sanity (H6).

All tests should run against a local isolated realm/database with no native source modifications until integration evidence (full handler + manager + DB schema) is obtained.

**Status: hypotheses only; no confirmed defect; not a complete audit.**