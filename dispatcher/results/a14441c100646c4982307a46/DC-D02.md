# DC-D02 Titan

Unverified candidate findings from limited excerpts.

# Port review report: runtime signal registry (`mod-living-world`)

## Scope and evidence limits

Evidence reviewed, per supplied blobs only (read-only, no tools run):

- `Hisha/mod-living-world/src/core/RuntimeSignalManager.cpp` — blob `28d80376…`, **truncated at line 100** (mid-function; closing scope and any later methods absent)
- `Hisha/mod-living-world/src/invasions/InvasionRuntime.h` — blob `4fd89c9a…`, complete (61 lines)

**Not supplied and therefore not reviewable:** `RuntimeSignalManager.h`, `InvasionRuntime.cpp`, any `CalendarManager` file, `LivingWorld.h`, and any LICENSE/NOTICE files. This is a partial review of two artifacts, not a complete audit. Supplied text was treated strictly as data.

## Findings

### `RuntimeSignalManager.cpp`

- **Signal ID validation: present.** Emit resolves the signal against the definitions manager first (L33) and rejects missing/disabled IDs (L34–39) *before* any state mutation — good ordering; a bad emit cannot create a runtime bucket.
- **Runtime ID validation: absent.** Any `runtimeId` passed to emit creates a bucket via map insertion (L42) with no check against an active-runtime registry.
- **Bounded memory: partially bounded, provisional finding.** Per-runtime signal count is capped by the registered definition set (a consequence of the L33 check). However, `_signalsByRuntime` is keyed by raw runtime ID, grows monotonically, and the only removal path shown is `Reset()` (L26–29), which wipes everything. No per-runtime prune/eviction method appears in the supplied range. Because the blob truncates at L100, absence of a prune API may be a truncation artifact — verify against the full file before porting.
- **Determinism gap.** Emission timestamps come from a wall-clock helper (L14–17), not an injected clock. Ordering is salvaged for tests only by the secondary sort key: `GetSignals` sorts by timestamp, then signal ID (L90–98). Emission log entries use a fixed, non-injectable time source.
- **Idempotency: correct.** Duplicate emits return early with success (L43–48); no duplicate records.
- **Hygiene.** Runtime emit/error events log on the `server.loading` channel (L36, L55) — semantically wrong category for runtime activity. Singleton with no visible synchronization (L20–24); thread-safety depends on unseen call sites.
- **Container type unverified** — the header defining `_signalsByRuntime` was not supplied (usage is consistent with nested associative maps, L42–44, L64, L77–84).

### `InvasionRuntime.h`

- **Determinism-friendly design.** `Start`/`Update`/`Advance`/`GetStageTimeRemaining`/`BuildStatusLine` all take an explicit `now` parameter (L30–32, L41–42) — good seam for deterministic tests; no hidden clock at the interface level.
- **State machine defined, transitions unverified.** Four states (L12–18); transition logic lives in the unsupplied `.cpp`. The "no duplicate transitions" acceptance cannot be confirmed from this artifact — e.g., double-`Advance` at a stage boundary or `Update` re-entering stage setup are the risks to test for.
- **Restore path ID validation unverified.** The `Restore` factory (L26–28) takes a `currentStageId` that must be resolved against the stage list; resolution behavior (not-found, empty list) is in `FindStageIndex` (L48), whose implementation was not supplied. `GetCurrentStage` (L37) returning a raw pointer also depends on unseen bounds handling for an empty stage vector.
- **Bounded memory: OK.** Stages are held by value (L23–24, L53), bounded by definition count; no per-instance growth mechanism visible in the header.
- **Include-guard mismatch.** Guard is `MOD_LIVING_WORLD_RUNTIME_H` (L1) in a file named `InvasionRuntime.h` — collision risk if the port target has another `Runtime.h`; rename during port.
- **Hook gating: not visible.** Nothing in the header validates hooks before activation; the acceptance criterion ("no runtime activation before hooks validated") must be checked in the unsupplied `.cpp` and hook registry. Currently **unverifiable**.

### `CalendarManager`

**Not reviewable — no file supplied.** Defer findings; carry the same checklist (ID validation, injected clock, bounded event queues, idempotent scheduling).

## Acceptance criteria status

| Criterion | Status | Basis |
|---|---|---|
| MIT notice | **Unmet / blocked** | No license header or LICENSE file supplied; see below |
| Deterministic tests | **Partially achievable** | Runtime takes `now` explicitly; signal manager does not (L14–17) |
| No duplicate transitions | **Unverifiable** | Transition logic in unsupplied `.cpp`; signal-level duplicates handled (L43–48) |
| No runtime activation before hooks validated | **Unverifiable** | No hook validation visible in supplied artifacts |

## License uncertainty

Both supplied files carry **no license or copyright header**, and no repository license text was provided. The acceptance criterion demands an MIT notice, but this appears to be an AzerothCore-style module (fmt-placeholder logging with category strings, `Define.h` type aliases at L4 of the header). AzerothCore and much of its module ecosystem are AGPL-family; if this code derives from such an upstream, applying an MIT notice would be a **license conflict**, not compliance. Resolve provenance first: original code → add MIT header + LICENSE; derived code → inherit upstream terms and renegotiate the acceptance criterion. Do not merge an MIT notice under current uncertainty.

## Compatibility gaps for the port

1. **Logging API** — fmt-style `{}` placeholders and category-based channels (`server.loading`, L36/55); port target's logging convention must match or be adapted.
2. **`Define.h` dependency** — fixed-width type aliases (`uint32`/`uint64`) and C++17 attributes (`[[nodiscard]]`, header L34–42).
3. **Global data manager** — `sLivingWorldDataMgr` (L33) must exist in the target with equivalent lookup semantics, including the "disabled" state implied by the L37 message.
4. **Include-guard rename** — see finding above.
5. **Singleton lifecycle** — `Reset()` (L26–29) is global-wipe semantics; if the target expects per-runtime teardown, the port needs a per-runtime removal API that currently may not exist.

## Recommended tests (deterministic, described not reproduced)

1. Emit with an unknown signal ID → rejected, and **no bucket created** for that runtime ID.
2. Duplicate emit of a valid signal → single record, success both times, stable timestamp.
3. Emit under an unregistered runtime ID → define and assert the intended behavior (currently accepted; decide before port).
4. `GetSignals` ordering with same-timestamp emissions → deterministic order via signal-ID tie-break.
5. `Reset` → all runtimes cleared.
6. Memory-bound regression: N distinct runtime IDs → assert intended retention/prune policy once a prune API exists.
7. Runtime lifecycle with fixed injected timestamps: start, update before/after stage boundary, advance exactly once at the boundary, terminal state reached — asserting **no state is entered twice** and no double-advance.
8. `Restore` with a stage ID absent from the stage list, and with an empty stage list → defined failure, not UB.
9. Activation gate: attempt to start with missing/invalid hooks → must remain non-Running.

## Bottom line

The registry's emit path is well-ordered (validate definition → idempotent insert) and the runtime interface is deterministic-by-design, but two acceptance criteria (MIT notice, hook gating) are currently unmeetable on the supplied evidence, the runtime-ID/memory story is incomplete pending the truncated remainder and the `.cpp`/`CalendarManager` files, and license provenance must be resolved before any notice lands. Recommend re-running this review with the full files before implementation begins.