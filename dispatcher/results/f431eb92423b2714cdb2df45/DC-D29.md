# DC-D29 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Economy Audit — Pinned Source Windows

**Scope:** two pinned blobs only. Not a complete audit; no behavioral or integration claims beyond these windows.

## 1. Artifacts examined

| Artifact | Ref | Window |
|---|---|---|
| `DemonCore-Legion/DemonCore/src/server/game/Handlers/AuctionHouseHandler.cpp` | `947daac3…92547` | lines 219–263 |
| `electrobutterfly/mod-playerbots-auctioneer/README.md` | `43ef3c04…3c92` | lines 1–80 |

## 2. Native evidence (cited)

- L219 — item resolved from player by client-supplied `packetItem.Guid`; **no null check visible inside the window** (may exist before L219).
- L221 — `auctionTime` derived from `packet.RunTime` × world rate; **no validation of `packet.RunTime` visible in-window** (may exist earlier in the handler).
- L222 — auction map chosen from `creature->getFaction()`; L224 deposit computed from `auctionHouseEntry`, a symbol **not defined in this window**.
- L225–229 — affordability check precedes deduction; early return on insufficient funds.
- L231 — deposit debited before `AuctionEntry` is fully populated (L233–234).
- L236–237 — neutral-house branch (`CONFIG_ALLOW_TWO_SIDE_INTERACTION_AUCTION`) **bypasses** the auctioneer DB-lookup validation at L240–258.
- L241–248 and L250–258 — two explicit refund + `delete AH` error paths (L245–246, L255–256).
- L260–263 — a **third** failure branch (`!AHEntry`); the window ends at L263, so its refund/deallocation lines are **not observable here**.

## 3. Specific reproducible safety hypothesis (UNVERIFIED — not a defect)

**H1: Deposit-refund completeness is branch-dependent.** Every early-return after the L231 debit must restore the exact deposit amount and release the allocated `AuctionEntry`. Two branches demonstrably do (L245–246, L255–256); the branch opened at L261–263 is truncated and cannot be confirmed from this window. *Prediction to test:* net balance delta after triggering the `!AHEntry` path equals zero and no allocation remains reachable.

**H2 (secondary, unverified):** L236–237 assigns `AUCTIONHOUSE_NEUTRAL` while L222 derived the map from the creature faction — possible mismatch between the house used for deposit computation and the house the entry is filed under. Could be intentional design; no in-window evidence either way.

**H3 (secondary, unverified):** null `item` reaching L224, and unvalidated `packet.RunTime` at L221 — both plausibly guarded outside the window.

No line in this window constitutes an observed defect. All three are hypotheses pending the untruncated handler and integration evidence.

## 4. Donor README — context only (no code, no retail inference)

Contextual only: describes autonomous bot AH/vendor economy (L16–25), pricing/reference bands (L33–40), GM-only command gating (L51), and an explicit abuse-prevention default (`Playerbots.Auction.AllowAltBots = 0`, L66–76). Several supplied README lines are truncated mid-sentence (L19, 37, 55, 57, 61, 70, 74, 80), so its claims are **partially observable at best**.

## 5. Compatibility gaps

- **Core mismatch:** README targets an AzerothCore Wotlk playerbots fork (L2, L16); the audited handler is Legion-era DemonCore. Config keys, APIs and lifecycle semantics are not shown to correspond.
- **Layer mismatch:** README describes bot-side automation; the audited file is core server packet handling. No shared surface is evidenced in either window.
- **Window truncation:** handler ends mid-branch at L263; README ends at L80 with an unresolved "fly or go through wall" note (L78–80) attributed to the underlying mod.
- **Behavior claims untestable here:** README assertions about selling, bidding, mail collection and pricing are not corroborated by any supplied source window.

## 6. License uncertainty

Neither supplied window contains license headers, `LICENSE` references, or SPDX markers. **License metadata absent → no clearance.** Redistribution, modification, and derivative-use status for both artifacts remain unresolved pending separate license-file review.

## 7. Proposed isolated boundary tests (design only; no commands, no gameplay changes)

1. **Refund invariant per branch:** for each early-return after the debit (insufficient funds, missing `CreatureData`, missing `CreatureTemplate`, `!AHEntry`), assert player balance returns exactly to pre-call value and no `AuctionEntry` remains allocated.
2. **Affordability boundary:** deposit equal to balance (must succeed), deposit one above balance (must fail with no state change), deposit of zero.
3. **Null/absent item GUID:** confirm the handler rejects before any deposit computation or debit.
4. **RunTime bounds:** minimum and maximum duration plus rate-multiplied overflow, asserting clamping or rejection before L221's arithmetic.
5. **Neutral-house consistency (H2):** with two-side interaction on and off, assert the deposit basis and the filed `houseId` agree, and that no auctioneer DB lookup is required where the code path skips it.
6. **Regression gate:** run these against the untruncated handler before any conclusion; **no native gameplay change without full integration evidence.**