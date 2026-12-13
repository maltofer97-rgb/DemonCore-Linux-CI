# DC-D44 Phantom

Unverified candidate findings from limited excerpts.

## Read-only audit note

Scope: `DemonCore-Legion/DemonCore-Playerbots/src/PlayerbotAI.cpp` @ `6441b4338e7d247ca2b9d03aaf95318c0862715c`, lines 2103–2147 only. This is not a complete audit. No donor README was supplied in the data, so no README comparison is possible. No license metadata is present in the window; path and blob pin are not license clearance.

## Native evidence

- Lines 2104–2108: skip logging deduplicates by `step` plus `reason`; repeated identical reasons are suppressed. This is diagnostic behavior, not a confirmed gameplay defect.
- Lines 2111–2112: the attack-order path is explicitly documented as intentionally skipping engage delay and never-pull checks because the owner selected the target.
- Lines 2115–2116: attack order validates non-null, in-world, alive, and valid attack target before proceeding.
- Lines 2118–2120: invalid attack order reports failure and returns before any assignment.
- Line 2122: successful attack order stores an ordered target GUID.
- Lines 2128–2137: assist mode branches mutate co-strategy/strategy state; the passive branch comment asserts the fight drops at once, but no explicit ordered-target or current-attack cancellation is visible in this window.
- Lines 2141–2143: assist acknowledgement text is derived from `_assist`; no assignment to `_assist` is visible in this function window.

## Specific reproducible safety hypothesis

Hypothesis: a passive assist transition may acknowledge passive mode while leaving an existing ordered attack active until `SetStrategy` or downstream AI state clears it. Evidence: line 2137 relies on `SetStrategy` for passive behavior, while line 2122 shows ordered target state is stored separately; lines 2136–2137 and 2143 describe immediate passive behavior and acknowledgement. This is unverified because `SetStrategy`, `ApplyFlags`, and order-consumption logic are outside the supplied window.

Isolated boundary test: with a fake bot/unit/order sender, seed an existing ordered target and active attack state, invoke passive assist, then inspect before the next AI tick whether current target/attack intent and ordered target are cleared and passive strategy is active. Falsification: if `SetStrategy` synchronously clears engagement and ordered state, the hypothesis is false.

Additional tests:
- Ack/state consistency: preset `_assist` to full/defend/passive, invoke each assist mode, and assert acknowledgement matches effective strategy. This checks whether lines 2141–2143 can report stale mode.
- Failed attack-order semantics: seed a prior ordered target, invoke attack order with empty/invalid selection, and assert documented intended behavior. Lines 2116–2120 return before line 2122, so the prior ordered target is not cleared by this path; whether that is a defect depends on command semantics and consumers outside the window.
- Skip-log dedupe: same step/reason twice should suppress the second log; a changed reason should emit. This is diagnostic only.

## Defect classification

No confirmed native gameplay defect is established from this window alone. The strongest visible safety-relevant concern is the unverified passive-transition cancellation/acknowledgement gap. The failed-attack-order non-clearance is visible behavior in the window, but defect status is unverified without order-consumer semantics. The skip-log dedupe is a diagnostic blind spot, not a demonstrated safety defect.

## Compatibility gaps

Missing from scope: definitions and bodies for `SetStrategy`, `ApplyFlags`, `_assist`, `_co`, `_orderedTarget` consumers, `OrderSender::selection`, `ObjectAccessor::GetUnit`, target validity semantics, AI tick/threading model, target despawn/GUID handling, and any donor README context. No retail behavior is inferred. No native gameplay changes should be made without full integration evidence.