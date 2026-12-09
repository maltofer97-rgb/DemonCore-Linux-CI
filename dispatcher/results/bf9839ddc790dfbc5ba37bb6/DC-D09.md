# DC-D09 Atlas

Unverified candidate findings from limited excerpts.

# Research Report: Auction / Prices / Inventory / Gold Sinks

**Scope actually available for review:** one artifact — `electrobutterfly/mod-playerbots-auctioneer/README.md`, blob `43ef3c045c69ce70b594324421a97f73ab4b3c92`, lines 1–100 only. No source files, SQL, config schemas, or test files were supplied. This is **not a complete audit**; every claim below is documentation-level evidence only.

## 1. Evidence located (paths + line numbers)

**Auction transactions**
- Auction lifecycle claimed: sell, buy, bid, defend, collect mail, relist — `README.md:22`.
- Bid persistence and outbid re-evaluation with per-item retry cap after which items fall to vendor/destroy — `README.md:35–36`.
- GM-only commands `ah bid`, `ah sell`, `ah buypick`, `ah sellpick` with rejection logging — `README.md:51`.

**Prices**
- Reference band `price_low` / `price_median` / `price_high`, rationale that a bot-only economy collapses to vendor floor without it — `README.md:37`.
- Observed MINBID/BUYOUT ratio for starting bids — `README.md:38`.
- Bounded-percentage undercutting, live-market + optional reference pricing — `README.md:33`.
- Multi-snapshot trend over a 90-day retention window — `README.md:40`.
- Pricing benchmarked against mod-ah-bot-plus `CalculateItemValue` — `README.md:55`.
- Mode selection by a single config key with legacy fallback — `README.md:50`.

**Inventory sourcing**
- Crafted goods and surplus listed; soulbound/cheap loot/below-floor materials to vendors — `README.md:23`, `README.md:44`.
- Disenchant-before-vendor for Enchanting bots — `README.md:45`.
- Craft arbitrage reserves reagents when output > reagent cost; **off by default** — `README.md:39`.
- Bag sourcing via loot/vendor/AH/professions; `Playerbots.RandomBotStarterBagMode` values `1` and `2` — `README.md:59–64`.

**Gold sinks / sources**
- Gold **sources**: bot AH sales and vendor sales — `README.md:22–23`, `README.md:44`.
- **No gold sink is documented anywhere in lines 1–100.** No mention of auction house cut/tax, mailbox fees, repair costs, or destruction penalties. Repair is only implied at `README.md:72`. This is the largest substantive gap for a "gold sinks" audit.

## 2. Acceptance criteria status

| Criterion | Status | Basis |
|---|---|---|
| Conservation ledger | **Not evidenced** | No ledger, journal, transaction ID, rollback, or invariant language in lines 1–100. Cannot confirm gold/items are conserved across buy/sell/bid/refund/mail. |
| Idempotence | **Not evidenced** | Retry cap at `README.md:36` implies re-delivery of auction mail, but no deduplication key, replay protection, or "exactly-once" semantics are described. |
| Concurrent auction regression | **Not evidenced** | No concurrency, locking, race, or "bids on same auction simultaneously" discussion. Abuse prevention at `README.md:74` addresses altbot farming, not races. |

## 3. License uncertainty

- No LICENSE file, SPDX identifier, or license header appears in the supplied data. **License unknown.**
- `README.md:16` states the project is a "heavily modified fork" of `mod-playerbots`; the upstream license and any copyleft/attribution obligations are unresolved from this evidence.
- Dependencies with unstated licenses: `mod-ah-bot-plus` (`README.md:4`, `README.md:55`), the required AzerothCore fork (`README.md:90–100`), and `mod-playerbots` itself (`README.md:16`).
- Redistribution terms for `assets/banner.jpg` (`README.md:9`) are also unspecified.

## 4. Compatibility gaps

- **Hard fork dependency:** must clone the specific AzerothCore fork; upstream `mod-playerbots/azerothcore-wotlk` will "most likely not compile" (`README.md:90–97`). Fork pins are stated as commit-specific but no commit hashes are given in the extract.
- **Coupled pricing implementation:** buyer/seller logic benchmarks against mod-ah-bot-plus `CalculateItemValue` (`README.md:55`) — version skew risk.
- **Conditional integration:** `Playerbots.Auction.AhBotGUIDs` may be empty if mod-ah-bot-plus is absent (`README.md:57`); reference tables may be empty/missing with legacy fallback (`README.md:50`).
- **Behavior-changing config:** `Playerbots.Auction.AllowAltBots` default `0` excludes altbots/addclass bots from AH automation but not vendors (`README.md:68–72`); `Playerbots.RandomBotStarterBagMode` changes starting inventory (`README.md:61–64`).
- **Truncated evidence:** lines 18, 37, 55, 57, 61, 70, 74, and 100 end mid-sentence, confirming the supplied extract is incomplete and further caveats likely exist beyond line 100.

## 5. Tests

**Supplied: none.** No test files, CI config, or test documentation appear in the data.

Recommended tests mapped to acceptance (to be run once source is available):
1. **Conservation ledger:** across a scripted sequence of list → bid → outbid → buyout → expired mail → relist → vendor fallback, assert total gold per character and total item counts match a running invariant; assert no gold or item is created or destroyed.
2. **Idempotence:** replay an identical transaction/mail-collection event twice; assert single application of effect (gold delta and item delta zero on second pass), given the retry behavior implied at `README.md:36`.
3. **Concurrent auction regression:** two bots bid or buy out the same auction in the same tick; assert exactly one winner, no negative balances, no duplicated item, and persisted bids remain consistent (`README.md:35`).
4. **Pricing band bounds:** assert listed prices remain within `price_low`/`price_high` and undercut stays within the configured bounded percentage (`README.md:33`, `README.md:37`).
5. **GM restriction:** non-GM attempts at the four `ah` commands are rejected and logged (`README.md:51`).

**Confidence:** high for what lines 1–100 do and do not say; no confidence on implementation behavior, since no source, schema, or tests were provided.