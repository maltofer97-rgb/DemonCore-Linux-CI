# DC-D47 Atlas

Unverified candidate findings from limited excerpts.

# Economy Audit — Read-Only, Partial Window

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Handlers/AuctionHouseHandler.cpp` @ `947daac3e9f0de77b37252407d58f4a73ab92547`, lines 285–329 only. This is **not** a complete audit: allocation of `AH`, deposit deduction, buyout/stack validation, `auctionTime` bounds, and post-329 auction registration all lie outside the window.

## Evidence (native file/line)

- **L285–290:** auction record fields initialized (`Bidder`, `bid`, `buyout`, `expire_time`, `deposit`, `auctionHouseEntry`); expiry derived from `GameTime::GetGameTime() + auctionTime` — arithmetic overflow behavior unverified (`auctionTime` source not in window).
- **L292–293:** full-stack path registers item (`AddAItem`) and auction (`AddAuction`) **before** inventory mutation at L295 — ordering hazard only if a later step can fail silently; unverified.
- **L297–302:** single `CharacterDatabaseTransaction` covers item DB delete, item save, auction save, inventory/gold save, then commit — atomicity depends on engine transaction semantics, not observable here.
- **L304–307:** success response and achievement criteria, then early `return`.
- **L309–317:** partial-stack path clones the item; on `CloneItem` failure: error response (L313), deposit refund via `ModifyMoney(int64(deposit))` (L314), `delete AH` (L315), return.
- **L319–320:** dead commented debug logging hard-coding entry `38186` — no runtime effect.
- **L322–326:** GM-only log gated on `GetSecurity() > SEC_PLAYER` and `CONFIG_GM_LOG_TRADE`; dereferences `newItem->GetTemplate()->GetName()->Str[GetSessionDbLocaleIndex()]`.
- **L328–329:** `itemGUIDLow`/`itemEntry` reassigned from the cloned item (continues past 329).

## Specific reproducible safety hypotheses (unverified, not defects)

1. **H1 — Null/OOB in GM log (L325):** `GetName()` returning null, or `GetSessionDbLocaleIndex()` returning `-1`/≥ array bound for a locale-less session, would produce UB. **Hypothesis only** — the localization struct and index contract are fork-specific and not in the window.
2. **H2 — Refund mismatch (L314):** the clone-failure refund assumes `deposit` was already deducted before L285. If deduction occurs after L329, this is a duplication; if before, correct. **Unverifiable from this window.**
3. **H3 — `delete AH` (L315) double-free:** safe only if `AddAuction`/`AddAItem` for the clone path happen after L329. If registration occurred before L285, deletion leaves a dangling registered pointer. Comment at L315 indicates a prior leak fix, which raises but does not prove this risk.
4. **H4 — `SendAuctionCommandResult(nullptr, ...)` (L313):** dereferences `AH` without an internal null guard in some forks. **Hypothesis.**
5. **H5 — L287/L288 unvalidated inputs:** buyout and duration validation presumably precede L285; absence in-window is not evidence of absence of checks.

**No confirmed defect is asserted.** All five require surrounding-context or runtime evidence.

## License

No license header, LICENSE file, or SPDX metadata appears in the supplied window. Fork lineage (TrinityCore-derived naming suggests GPL-2.0-family obligations) is **inference, not clearance**. License metadata ≠ redistribution or derivative-work permission. Third-party obligations in transitive dependencies are unexamined.

## Compatibility gaps

- Fork-specific APIs not portable upstream: `ObjectGuid::Empty` (L285), `GameTime::GetGameTime()` (L288), `CharacterDatabaseTransaction` (L297), `LOG_FILTER_EFIR` (L320), `GetPlayerName().c_str()` (L324), `ItemTemplate::GetName()->Str[]` localization struct (L325).
- `sLog->outCommand` signature and `ModifyMoney(int64)` parameter types vary across forks — silent narrowing or overload mismatch is possible when porting.
- `CloneItem(finalCount, _player)` arity differs upstream; L310 will not compile unmodified against most TrinityCore/AzerothCore revisions.

## Proposed isolated boundary tests (no gameplay changes)

1. **Clone-failure path:** force `CloneItem` to return null; assert single error response, exactly one deposit refund, zero auction rows, no entry in auction manager, clean under leak detection.
2. **Double-refund check:** instrument deposit ledger across the partial-stack failure path; assert net-zero gold delta.
3. **Locale bounds:** sell via GM session with locale index `-1`, `0`, and max valid index; assert no out-of-bounds read under sanitizers.
4. **Null auction handle:** assert `SendAuctionCommandResult(nullptr, ...)` does not dereference.
5. **Expiry arithmetic:** boundary `auctionTime` values near type maximum; assert no wrap in `expire_time`.
6. **Repeat-sell race:** submit two sell packets referencing the same item GUID concurrently; assert exactly one auction row persists (DB constraint dependent).
7. **Full-stack ordering (L292–302):** inject commit failure mid-transaction; assert auction manager state rolls back to match persisted DB.

**Gate:** none of the above justifies native gameplay changes without full integration evidence across the complete handler, auction manager, and persistence layers.