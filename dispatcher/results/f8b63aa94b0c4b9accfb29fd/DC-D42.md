# DC-D42 Titan

Unverified candidate findings from limited excerpts.

# Core Audit Report — `DemonCore-Legion/DemonCore/src/server/game/World/World.cpp` (blob `61c1efc5f922f9deed17016c6a1ff4464e9291d3`, lines 3419–3463)

**Scope:** Read-only review of exactly the supplied 45-line window. This is **not** a complete audit. No donor README was present in the supplied data, so README-based context comparison is unavailable (gap, not a finding). No gameplay/retail behavior is inferred.

## License uncertainty
- The window carries no license header or copyright notice. Structural and identifier parity with GPL-2.0 TrinityCore-lineage emulators is plausible but unverified from this window alone.
- Repo-level license metadata (not supplied, and not clearance in any case) cannot establish provenance of this code. Treat licensing as unresolved pending header/commit-history review.

## Evidence-based observations
- **World.cpp:3419–3420** — tail of a caller enqueueing an async character-count query with a member callback; `this`-lifetime assumption (World singleton) is lineage-typical, no defect evidenced.
- **World.cpp:3425** — null-result guard: empty result leaves the login DB untouched. Whether stale count rows can persist depends on the count query's (out-of-window) semantics; COUNT-style queries normally always return a row. **Unverified hypothesis, not a demonstrated defect.**
- **World.cpp:3429** — count read as 64-bit then narrowed to 8-bit: silent truncation above 255 is possible only if counts can exceed 255; per-realm caps and the auth schema column width are out of window. **Hypothesis.**
- **World.cpp:3431–3444** — delete-then-insert within a synchronous login-DB transaction; parameter indices assume statement definitions that live outside the window. Synchronous commit from the callback can stall the calling thread under DB latency — performance note only, lineage-typical.
- **World.cpp:3450–3452** — the in-source comment itself documents that non-7-day intervals cannot preserve the configured weekday; the visible branch behavior therefore appears intentional, not accidental.
- **World.cpp:3453–3461** — visible branch handles only non-7-day intervals with nonzero `previous`, stepping forward until past `now`.
- **World.cpp:3463** — window truncates mid-function: the 7-day/mktime path and the zero-`previous` initialization path are **unassessable**; overall reset correctness is out of scope.

## Primary safety hypothesis (reproducible, availability-only)
**H1:** Potential 32-bit unsigned wrap in the day-interval multiply at **3459–3460**. Products at/above ~49,711 days wrap modulo 2³², and intervals that are multiples of 2²⁵ days wrap the increment to zero — making the forward-stepping loop non-terminating on the calling (world-update) thread. Impact: world-thread hang at schedule computation. Exposure requires privileged config input, not network input. **Status: unverified** — pending test-side confirmation of the interval type, the seconds-per-day constant's width, `time_t` width, and any config-side clamp (all outside the window).

Secondary (lower confidence): **H2** — 8-bit narrowing at 3429 misreports counts >255 (needs schema/limit evidence). **H3** — 3425 null path leaves stale rows (needs query-definition evidence).

## Isolated boundary tests (no native changes; disposable fixtures only)
- **T1 (H1):** Pure-function harness replicating the visible branch with injected clock and captured constant widths, under a watchdog: intervals 0/1/6/7/8 (path selection), 49,710 vs 49,711 (wrap boundary), 2²⁵ and 2²⁶ days (zero-increment), `previous` = 0 (record-only; falls to out-of-window path), `previous` far past/future vs `now`.
- **T2 (H2/H3):** DB fixture test of the count callback against scratch auth+characters schemas: counts 0, 1, 255, 256, and a null result; assert stored fidelity and no stale row remains.
- **T3:** Callback-lifecycle test for pending/cancelled queries at shutdown against a scratch DB.
- **T4:** Test-side static width assertions for the interval type, day constant, and `time_t` to confirm or refute H1.

## Compatibility gaps (integration evidence required before any native change)
- Definitions/parameter orders of `LOGIN_DEL_REALM_CHARACTERS_BY_REALM` and `LOGIN_INS_REALM_CHARACTERS`; auth schema column widths.
- The character-count SELECT preceding 3419; full `NextWeeklyResetTime` after 3463; `GameTime` anchoring semantics; interval config parsing/clamping.

## Verdict
No defect is confirmed within the window. **H1** is the leading reproducible, availability-only hypothesis and is testable in isolation. **No native gameplay or scheduling changes are proposed**; full integration review (config path, constants, complete function, schema) is required first.