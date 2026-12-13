# DC-D46 Titan

Unverified candidate findings from limited excerpts.

# Read-only source review — DemonCore World.cpp (pinned window)

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/World/World.cpp` @ `61c1efc5f922f9deed17016c6a1ff4464e9291d3`, lines 3773–3817 only (daily/weekly instance reset scheduling). Window is truncated mid-function at 3817; everything beyond the supplied lines, including `AddLocalDays`, `NextWeeklyResetTime`, `ResetOrWarnAll`, call sites, and config validation, is **not in evidence**. This is a partial review, not a complete audit.

## Evidence summary
- Daily reset advances a stored timestamp by a configurable day count, then catches up in a loop until it exceeds current game time (World.cpp:3777–3781).
- A world-state marker is written before the character-DB transaction is built and committed (World.cpp:3783 vs. 3785–3801).
- All map/difficulty pairs are iterated; invalid map IDs are skipped via a null-check guard (World.cpp:3790–3795) — a defensive positive.
- Only non-raid dungeons enter the reset transaction; raids are excluded from the daily path (World.cpp:3797–3798).
- A conditional world-quest generation hook runs after the commit call, outside the transaction (World.cpp:3803–3804).
- Weekly path begins at 3807–3810 using a different time-advancement helper; the window ends mid-loop at 3817 — **no weekly conclusions possible**.

## Hypotheses (none confirmed as defects within the window)
- **H1 — Non-termination risk (highest safety relevance).** The catch-up loop at 3780–3781 has no visible iteration bound. If the day-count config can be set to 0 or negative (validation is outside the window), the loop may never exit and stall the world update thread — an availability/DoS-class failure. *Status: hypothesis; depends on unverified config clamping and `AddLocalDays` semantics.*
- **H2 — State/DB divergence.** The world-state marker (3783) is written before the transaction commits (3801). A crash or commit failure between these points could leave persisted reset scheduling inconsistent with instance saves. *Status: hypothesis; `setWorldState` persistence timing unverified.*
- **H3 — Premature schedule advancement.** The advance-then-catch-up shape (3778 plus 3780–3781) advances the schedule at least one full period on *every* invocation, even if invoked before the due time. Whether callers gate invocation is outside the window. *Status: hypothesis.*
- **H4 — Lock/performance hazard.** One transaction spans all eligible map/difficulty pairs (3785–3801); failure propagation and transaction size are unverified. *Status: hypothesis.*
- **H5 — Ordering of the world-quest hook (3803–3804) relative to commit success is unverified.** *Status: hypothesis.*
- **H6 — Timezone/DST sensitivity.** "Local days" arithmetic may shift reset times across DST transitions; `AddLocalDays` implementation is outside the window. *Status: hypothesis.*

No defect is provable from this window alone; H1 is the most specific reproducible safety hypothesis.

## Proposed isolated boundary tests (no native gameplay changes)
- **T1 (H1):** Extract the advancement logic into a harness; drive with config values {0, −1, 1, large} under a watchdog; assert bounded iterations or document non-termination.
- **T2 (H3):** Seed the stored timestamp in the future; invoke once; assert whether it advances (documents do-while semantics for call-site review).
- **T3 (H2):** Inject commit failure at the commit point; assert world-state marker and character-DB state agree after rollback.
- **T4 (guard regression):** Feed a difficulty map containing an invalid map ID; assert skip behavior matches 3793–3795.
- **T5 (H6):** Repeat advancement across simulated DST-forward/fallback days; assert reset spacing.
- **T6 (gap):** Weekly path tests deferred until lines beyond 3817 are pinned.

## Compatibility gaps
- API set (DB2 manager iteration, game-time service, world-state constants) ties the window to this fork's Legion-era core; identifiers suggest fork-specific extensions. Porting or diffing against other cores requires symbol-by-symbol reconciliation, not assumed equivalence.
- Window truncation (3817) is itself a coverage gap for the weekly path.

## License uncertainty
- No license header or text appears in the window. Lineage-based expectations (TrinityCore-family GPL heritage) are context only — **license metadata is not clearance**. Clearance requires verifying LICENSE/COPYING and third-party notices at the pinned commit.
- **Donor README:** not supplied; no donor-context comparison was possible.

## Conclusion
Within lines 3773–3817 the code shows one defensive guard and several scheduling/consistency hazards, the strongest being the unbounded catch-up loop (H1). All findings are hypotheses pending tests T1–T5 and call-site/integration evidence. No native gameplay or behavioral changes should be made on this window alone.