# DC-D68 Titan

Unverified candidate findings from limited excerpts.

# Read-only Audit Report — DemonCore World.cpp @ 61c1efc5 (lines 4675–4718)

**Scope & limitations.** Analysis is confined to the 44-line pinned window only. No donor README or LICENSE text was supplied with the window, so no context comparison or provenance confirmation is possible. This is not a complete audit; trigger logic, callers, type definitions, and constant values referenced here all live outside the window and remain unverified.

## Window inventory
- **4675–4681:** Tail of a restart-time initializer (function name and the code that sets `m_NextServerRestart` are above the window).
- **4683–4691:** `World::AutoRestartServer()` — 60 s shutdown, then advances schedule by one day.
- **4693:** File-scope mutable global `Realm realm;` (external linkage).
- **4695–4703:** Realm address/id accessors over that global.
- **4705–4715:** `CliCommandHolder` manual heap ownership (`new char[]` / `delete[]`).
- **4717–4718:** `GlobalMessageData` ctor copying a packet by value, storing a raw `WorldSession*`.

## Primary reproducible safety hypothesis (unconfirmed defect)
**Stale persisted restart time causes boot-time auto-restart / possible consecutive-restart loop.**
- Evidence: World.cpp:4677–4678 applies a **single** `+= DAY` correction only when `curTime + HOUR >= m_NextServerRestart`; World.cpp:4689 likewise advances by exactly one day per firing.
- Consequence: if the persisted `WS_AUTO_SERVER_RESTART_TIME` (line 4680) is more than ~24 h in the past — e.g., after extended downtime, a restored database, or a system-clock regression — one `+= DAY` cannot bring the schedule into the future. The schedule remains in the past, and each firing at 4689 advances from the stale base, so the persisted time may never catch up.
- Status: **hypothesis.** The periodic comparison that invokes `AutoRestartServer` is outside the window; whether it re-fires immediately after each boot cannot be confirmed here. The non-looping one-shot correction is, however, directly observable at 4677–4678.

## Secondary hypotheses (unverified)
- **Canceled/failed shutdown divergence (4687 vs 4689–4690):** the schedule is advanced *after* initiating a 60 s countdown. If the shutdown is aborted or the call fails, the next restart is silently skipped by a day. Cancellation path is outside the window.
- **Null-input crash in `CliCommandHolder` (4707):** `strlen(command)` with a null pointer is undefined behavior; no guard is visible. Copy/assignment semantics are not visible in the window — if copy operations are not suppressed elsewhere, the raw `m_command` implies a double-free risk (rule-of-three gap).
- **`GlobalMessageData` lifetime (4717):** dereferences `_packet` without a null check and retains a raw `self` session pointer; dangling-session risk depends entirely on queueing/processing code outside the window.
- **Global mutable `realm` (4693):** externally linked mutable global with no visible synchronization; a data race requires identifying writers outside the window. Also an ODR/link-collision surface if any other TU defines `realm`.

## Actual within-window observations (confirmed)
- **Comment/code mismatch, 4676 vs 4678:** comment says "move the restart date **back** 1 day" while the code moves it **forward** (`+= DAY`). Wording defect only; behavior appears intentional (postponement).
- Inclusive boundary at 4677: a restart exactly at `curTime + HOUR` is postponed (`>=`).
- Hard-coded 60 s restart lead time at 4685/4687 — design choice, not a defect, but not configurable in this window.
- Redundant `time_t(...)` cast at 4689 — cosmetic.

## Proposed isolated boundary tests (no native gameplay changes)
1. **Scheduling predicate harness:** extract/replicate the 4677–4678 comparison with injected clock and schedule values; probe boundaries at exactly +1 h, +1 h − 1 s, and a schedule stale by 25 h / 48 h (the latter documents the gap without fixing it).
2. **Re-entrancy/failure harness:** stub the shutdown call to abort or fail between 4687 and 4689; verify whether schedule state advances and whether a second firing is possible during the 60 s window.
3. **Constructor robustness (sanitizer builds, test-only):** construct `CliCommandHolder` with empty and null command strings; construct `GlobalMessageData` with null packet under UBSan/ASan; enqueue with a session pointer, destroy the session, drain under ASan.
4. **Concurrency probe:** TSan run of repeated `GetRealmId`/`GetVirtualRealmAddress` readers against an identified writer (requires outside-window writer confirmation first).

## Compatibility gaps
- `HOUR`, `DAY`, `SHUTDOWN_MASK_RESTART`, `RESTART_EXIT_CODE`, `WS_AUTO_SERVER_RESTART_TIME` all resolve outside the window; the logic assumes second-granularity time constants — a fork redefinition to milliseconds would break it silently.
- External-linkage `Realm realm;` requires consistent extern declarations in other TUs; unverified.
- Raw-pointer ownership in `CliCommandHolder`/`GlobalMessageData` conflicts with any modernization (smart pointers, `std::string`) elsewhere in the fork.

## License uncertainty
The window carries no license header or metadata. Identifiers (`TC_LOG_INFO`, `ShutdownServ`, `World::`, `CliCommandHolder`) are consistent with a TrinityCore-lineage codebase (historically GPL-2.0), but `GlobalMessageData` is not a recognized stock construct — it may be fork-added or imported from another project of unknown provenance and unknown license compatibility. **License metadata is not clearance**; redistribution would require header/SPDX verification and provenance tracing for `GlobalMessageData` specifically.

## Verdict
No defect is provable from the window alone. One high-value reproducible hypothesis (stale restart time → boot-time restart/loop) is supported by the one-shot `+= DAY` at 4677–4678 and 4689, but confirmation requires the trigger code outside the window. Recommend the isolated tests above before any native change; no gameplay or scheduling modifications should be made without full integration evidence.