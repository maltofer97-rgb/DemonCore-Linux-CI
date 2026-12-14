# DC-D56 Titan

Unverified candidate findings from limited excerpts.

# Read-only audit report — Creature.cpp loot-recipient window

**Scope:** Single pinned window only (DemonCore-Legion/DemonCore/src/server/game/Entities/Creature/Creature.cpp, blob `1c32d4e…`, lines 1756–1800). Not a complete audit; no call sites, headers, or donor README were supplied, so several findings remain **unverified hypotheses** rather than confirmed defects.

## Observed behavior (native line evidence)

- L1759–1761: `GetLootRecipientGroup()` resolves a stored group GUID via `sGroupMgr`; returns null safely if empty or group no longer exists.
- L1766–1768: `GetOtherRecipient()` resolves `m_LootOtherRecipient` via `ObjectAccessor` with no eligibility filtering at read time.
- L1771–1774: `SetOtherLootRecipient()` stores any GUID **verbatim** — no player/vehicle/owner validation, no flag updates, in contrast to the guarded path below.
- L1782–1788: null-input branch clears `m_lootRecipient` and `m_lootRecipientGroup` and removes `UNIT_DYNFLAG_LOOTABLE | UNIT_DYNFLAG_TAPPED`. It does **not** touch `m_LootOtherRecipient`.
- L1790–1791 / L1793–1795: non-null but ineligible inputs (non-player/non-vehicle, or no controlling player) return **silently without clearing prior tap state** — asymmetric with the null branch.
- L1797–1799: recipient player GUID stored; group GUID captured **at tap time only**.

## Primary safety hypotheses (reproducible, unverified)

1. **Stale "other recipient" across resets/respawn.** The reset branch (L1782–1788) clears two of three recipient members; `m_LootOtherRecipient` (L1773) survives. If creature objects are reused on respawn and no other reset path clears it (unknown — outside window), a prior player's GUID could persist and influence loot rights on a respawned creature. **In-window fact:** the member is untouched by the reset path. **Harm:** unverified pending respawn/cleanup-path review.
2. **Tap-state retention on ineligible reassignment.** A previously tapped creature re-called with a non-eligible unit (L1790–1795) keeps its old recipient and flags. If any caller assumes SetLootRecipient overwrites unconditionally, prior-tap privileges persist — a possible stale-privilege condition. Intent must be confirmed at call sites.
3. **Group staleness.** Group membership is frozen at tap time (L1798–1799) and re-resolved without player-membership revalidation (L1759–1761). A player leaving the group post-tap may still resolve via the old group GUID. Downstream loot-eligibility checks (Loot/Group code, not supplied) may mitigate.
4. **Pet exclusion.** The gate at L1790 admits vehicles (owner resolved at L1793) but rejects player-owned pets/charmed units outright. If a caller passes a killing-blow pet directly, no tap is recorded. Unknown whether callers pre-resolve owners.

**Confirmed defects within the window: none** — all four are behavior asymmetries visible in the window whose exploitability depends on unsupplied call sites and reset paths.

## Isolated boundary tests (no gameplay changes; stub `sGroupMgr`/`ObjectAccessor`)

- T1: Precondition: all three recipient members set + tap flags raised; call `SetLootRecipient(nullptr)`; assert two members cleared, flags removed, **`m_LootOtherRecipient` retained** (expected per L1782–1788).
- T2: Precondition: tapped state; call with a plain creature unit; assert state unchanged (expected per L1790–1791).
- T3: Same, but with an empty vehicle (owner resolution null); assert state unchanged (expected per L1793–1795).
- T4: Grouped player set → simulate disband vs. player-leave; assert `GetLootRecipientGroup()` result in each case; cross-check intended semantics.
- T5: `SetOtherLootRecipient` with a non-player GUID; assert stored verbatim and `GetOtherRecipient()` resolves it; audit all callers for provenance of the GUID.
- T6: Respawn/reset sequence test: verify whether any lifecycle path clears `m_LootOtherRecipient`; absence converts Hypothesis 1 into a defect candidate.

## License uncertainty & compatibility gaps

- No license header or text appears in the window; no donor README was supplied, so no donor comparison is possible. Directory layout (`src/server/game/…`) is consistent with TrinityCore-lineage trees (typically GPL-2.0), but this is **lineage inference, not clearance**; the fork's actual license, history, and any relicensing must be verified before reuse, especially for proprietary or hosted-commercial deployments.
- Compatibility: the code assumes `ObjectGuid` clear/emptiness semantics, `sGroupMgr` global lookup, and legacy dynamic-flag constants; Legion-era forks may carry widened GUID or flag-set changes not verifiable from this window. No retail behavior is inferred.

**Recommendation:** treat the three asymmetries (reset-path omission, silent ineligible retention, unvalidated other-recipient) as audit threads requiring call-site and lifecycle evidence before any native change; run T1–T6 in isolation first.