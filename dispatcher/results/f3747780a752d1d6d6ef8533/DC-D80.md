# DC-D80 Atlas

Unverified candidate findings from limited excerpts.

# Read-only audit report — GameEventMgr.cpp (pinned window)

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Events/GameEventMgr.cpp` @ `9b19a73e8ffc02bdf5f77e0c8f75425623ce5459`, lines 1490–1534 only. Partial window (`ChangeEquipOrModel` truncated at line 1534). Not a complete audit.

## Reproducible safety hypotheses (specific, isolated)

**H1 — Early return leaves partial unspawn state (control-flow fact + consequence hypothesis)**
Lines 1506–1510: the out-of-range guard on `internal_event_id` returns before the pool-despawn loop (1512–1515) *and* before the `NeedReSpawnPool` loop (1517–1518). By line 1504, creature/gameobject removal for `event_id > 0` has already been scheduled. **Observed in-window:** ordering + early `return`. **Unverified:** whether leaving pools alive while object spawns are queued for removal constitutes a user-visible inconsistency (depends on caller and pool/event coupling, outside window).

**H2 — Comment/behavior mismatch in pool handling (lines 1517–1518)**
The comment reads `// respawn` yet both branches call `DespawnPool`. **Observed:** comment and call disagree. **Unverified:** whether `NeedReSpawnPool` semantics make this correct (e.g., despawn-as-refresh), or whether this is a genuine missed respawn. Do not treat as defect without `PoolMgr` integration evidence.

**H3 — Unbounded index in `ChangeEquipOrModel` (line 1523)**
`mGameEventModelEquip[event_id]` has no visible bounds guard, unlike the explicit guard at 1506–1510. `event_id` is `int16`. **Unverified:** container may be pre-sized/validated by callers; no evidence in window. Candidate OOB read if `event_id` is negative or ≥ size.

**H4 — Log format/specifier mismatch (line 1508)**
`%u` is used for `internal_event_id`, whose signedness is implied by the `int32(...)` cast at 1506. Negative values would render as large unsigned. **Observed:** specifier vs. implied type. Severity: diagnostics-only; not memory-unsafe on common ABIs.

**H5 — Raw-pointer liveness in delayed removal (lines 1492, 1502)**
A 10 ms delayed lambda captures a raw `GameObject*`; the inner `if (pGameobject)` only tests non-nullness, not continued world membership or object liveness. **Unverified:** whether the scheduler guarantees object lifetime across the delay (typical for this codebase family, unproven here). Candidate use-after-free only if the object can be freed within the window without nulling this capture.

**H6 — Dispatch asymmetry (line 1496)**
`if (event_id > 0)` guards only the second removal block; the preceding block (1490–1494) has no visible `event_id` condition in the excerpt. **Unverified:** whether negative/zero `event_id` paths are fully covered elsewhere.

## Defect vs. hypothesis
- **Confirmed within window:** comment/call mismatch (H2), log specifier mismatch (H4), early-return ordering (H1 partial).
- **Unverified hypotheses:** H3 (OOB), H5 (lifetime), H6 (coverage), full consequences of H1.

## Isolated boundary tests (no production changes)
- **T1:** `internal_event_id` = `-1` and `= mGameEventPoolIds.size()` → expect logged skip, no crash; snapshot pool/GO state before/after to test H1.
- **T2:** `event_id` = `0`, `1`, max `int16` → verify which spawn containers are drained (H6).
- **T3:** Schedule removal, destroy/evict the object inside the 10 ms delay → ASan/UBSan run for H5.
- **T4:** Seed `NeedReSpawnPool`, assert pool visibility after the call → resolves H2.
- **T5:** `ChangeEquipOrModel` with `event_id = -1` and `= mGameEventModelEquip.size()` → bounds instrumentation for H3.
- **T6:** Capture the H1 log line with a negative `internal_event_id` to confirm rendering (H4).

## Compatibility gaps
- Window truncated at line 1534; `activate` branch and remainder of `ChangeEquipOrModel` unknown.
- `mGameEventModelEquip` sizing, `NeedReSpawnPool` construction, `PoolMgr::DespawnPool` behavior, and caller contracts for `event_id`/`internal_event_id` all outside evidence.
- Core lineage appears consistent with TC-derived cores (`TC_LOG_ERROR`, `ObjectAccessor`, `sPoolMgr`, `HighGuid`), but donor README was not supplied in DATA — no comparison performed.

## License status
No LICENSE file or header text is present in the supplied window; the pinned path/blob alone carries no clearance. License metadata (if any exists elsewhere) is not clearance. **Status: unknown / unresolved.**

*No code reproduced; no native gameplay changes proposed; no claim of a complete audit.*