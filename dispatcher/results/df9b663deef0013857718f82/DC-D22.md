# DC-D22 Titan

Unverified candidate findings from limited excerpts.

# Read-only window audit — `DemonCore-Legion/DemonCore/src/server/game/World/World.cpp` @ `61c1efc5f922f9deed17016c6a1ff4464e9291d3`, lines 2917–2961

**Scope disclaimer:** This is a 45-line window of one function (apparent ban-account handling, TrinityCore-lineage idiom). It is *not* a complete audit; commit path, prepared-statement SQL, schema, the syntax-validation block ending at line 2917, and everything after line 2961 are outside the window and unverifiable here. No donor README was supplied in the DATA, so no README comparison is possible; upstream lineage is inferred only from code idiom and is **not** license evidence.

---

## Primary reproducible safety hypothesis (unverified — needs integration evidence)

**TOCTOU race between the synchronous ban-existence check and deferred transactional writes.**

- Native evidence: the existence check for an active ban is issued as an *immediate* query (lines 2940, `LOGIN_SEL_ACCOUNT_BANNED`), while the branch taken from its result appends only *deferred* statements to a transaction opened at line 2929 (`LOGIN_UPD_ACCOUNT_BANNED` at 2943–2947, or `LOGIN_INS_ACCOUNT_BANNED` at 2951–2956). The commit occurs beyond the window.
- Hypothesis: two concurrent invocations targeting the same account (e.g., two GM commands) can both observe "no active ban" via the immediate read at 2940 and both take the INSERT branch (2948–2957), yielding **two active ban rows** and defeating the stated invariant at line 2937 ("make sure there is only one active ban"). Subsequent UPDATEs at 2943 would then touch only one row, potentially leaving a stale, divergent second active ban.
- Status: **hypothesis, not a demonstrated defect.** Actual impact depends on (a) where/whether the transaction commits, (b) uniqueness constraints on the `account_banned`-style table, and (c) DB-layer serialization of the read — none visible in this window.

## Secondary observations (unverified from window)

1. **Update path silently drops new author/reason** (lines 2943–2947 set only a duration and the account; author/reason are set only on the INSERT branch at 2954–2955). Behavioral/semantic gap, plausibly inherited from upstream; needs donor/upstream diff to classify as defect vs. legacy behavior.
2. **Parameter-order trust** (lines 2944–2945): the UPDATE binds a duration as parameter 0 and account as parameter 1. If the prepared statement's SQL defines the opposite order, the update is silently wrong. Cannot be checked without the statement definitions — flagged as a static-verification gap.
3. **`duration_secs` as `uint32`** (lines 2944, 2953): if a permanent-ban sentinel is negative upstream of the window, a narrowing cast could yield an unintended finite/huge duration. Computation site is outside the window — pure hypothesis.
4. **IP-mode early return semantics** (lines 2920–2926): `BAN_SUCCESS` for `BAN_IP` with no affected accounts presumes the IP-ban insert happened *earlier* in the function (pre-window, per the comment at 2923). Whether that insert is transactional or already committed is unverifiable here; the window cannot prove the IP ban actually persisted.
5. **Multi-account disconnect loop** (2930, gated at 2960 by `!queued`): for `BAN_IP` the loop can affect many accounts (shared/NAT IPs). Scope/design characteristic, not a defect claim; session-iteration safety is beyond line 2961.
6. **Single transaction, N statements, no per-account error handling visible**: a constraint violation on one account could roll back all accumulated writes while the function continues iterating/disconnecting — outcome depends entirely on commit handling outside the window.

## Compatibility gaps

- Depends on enum IDs `LOGIN_SEL_ACCOUNT_BANNED`, `LOGIN_UPD_ACCOUNT_BANNED`, `LOGIN_INS_ACCOUNT_BANNED` and matching `auth`-side schema; none verifiable in-window.
- DB layer transaction semantics (`BeginTransaction`, deferred `Append`, commit site) not visible.
- Reason/author length limits vs. column widths unknown; the syntax gate ending at 2917 may enforce limits — outside window.

## License uncertainty

No license text appears in the window; no donor README supplied. Code idiom strongly resembles GPL-2.0-lineage server cores, but **license metadata or resemblance is not clearance** — provenance, license file, and third-party obligations must be verified against the actual repository tree and legal review before any reuse. Nothing here constitutes a compatibility or clearance determination.

## Proposed isolated boundary tests (no native gameplay changes)

- **T1 (race):** Two threads invoke the ban path for one account with no pre-existing active ban; assert exactly one active row exists post-commit. Directly tests lines 2940 vs. 2951–2956.
- **T2 (update-path fidelity):** Pre-seed an active ban; invoke with distinct author/reason; assert observed column effects vs. expected semantics.
- **T3 (duration bounds):** Boundary values (0 / uint32 max / any permanent sentinel as defined pre-window) through the write path; assert resulting expiry arithmetic does not wrap.
- **T4 (reason length):** Reasons at and one past the schema column limit; assert truncate/reject/fail behavior is deterministic and matches the pre-window syntax gate.
- **T5 (IP-mode persistence):** Empty account result with `BAN_IP`; assert the pre-window IP-ban insert actually persisted (requires instrumenting the full function, not this window).
- **T6 (batch atomicity):** N-account result set with mixed banned/unbanned accounts; assert statement sequence and single commit; observe behavior on injected constraint failure.
- **T7 (static param order):** Cross-check `LOGIN_UPD_ACCOUNT_BANNED` SQL parameter order against the bindings at 2944–2945.

## Bottom line

One concrete, testable hypothesis (T1 TOCTOU duplicate active bans) and several unverified behavioral/semantic gaps. No defect is claimed as confirmed; all conclusions require full-function and schema evidence beyond the supplied window. No native gameplay changes are proposed or endorsed on this evidence.