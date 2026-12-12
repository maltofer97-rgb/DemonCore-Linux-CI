# DC-D33 Phantom

Unverified candidate findings from limited excerpts.

## Windowed read-only review

**Scope:** `DemonCore-Legion/DemonCore-Playerbots/src/PlayerbotAI.cpp` at blob `6441b4338e7d247ca2b9d03aaf95318c0862715c`, lines 1934–1978 only. This is not a complete audit.

### Native evidence

- `1939`: early return occurs only when there is no enemy, no heal target, and no dispel flag. With dispel true, execution can continue without either combat or heal target.
- `1966`: default step target becomes `healTarget` for Healer role and `enemy` otherwise. If a Healer has no heal target but still proceeds, the default target is null.
- `1973–1974`: explicit `Enemy` / `HealTarget` steps can still set null targets.
- `1976–1977`: `Tank` and `Owner` steps are forcibly null when neither enemy nor heal target exists. They do not independently guarantee a non-null target when one does exist.
- `1953–1962`: tank selection checks role and alive state at selection time; owner is used as fallback only if alive. The comment at `1952` says “on the bot’s map,” but the loop at `1955–1960` does not itself verify map membership.
- `1942–1950`: logging path looks up spell info and tolerates missing spell info by falling back to `"?"`; target names are guarded by target presence.

### Specific reproducible safety hypothesis

**H1 — null-target propagation through the dispel gate.** A Healer with no heal target, no enemy, and `rotation->dispel` true can pass the `1939` gate. Its default target is null by `1966`; `Tank`/`Owner` steps are null by `1976–1977`. A rotation step relying on the default target, or on `Tank`/`Owner` while the only active condition is dispel, can therefore receive a null target. Whether this is unsafe depends on downstream cast handling not present in this window.

This is a **reproducible boundary hypothesis**, not a confirmed defect. It can be tested with mocked rotation state and target mapping without native gameplay changes.

### Other unverified hypotheses / gaps

- **Map-scope mismatch:** comment `1952` vs loop `1955–1960` is unverified because `members` may already be map-filtered.
- **Tank alive asymmetry:** `1956` checks alive at selection; `1976` does not recheck alive at step assignment, while owner rechecks at `1977`. No actual defect proven without downstream lifecycle evidence.
- **Null rotation precondition:** `1939` dereferences `rotation` without a null guard in this window. Caller contract not supplied.
- **`FindLowestHpAlly` threshold order:** `1934` passes three threshold values; signature is not in the window, so argument ordering/semantics are unverified.

### Actual defects

No actual defect is confirmed from lines 1934–1978 alone. Downstream casting and caller contracts are missing.

### Compatibility gaps

Missing definitions/contracts for `BotRotations::RotationStep`, `StepTarget`, `rotation->dispel`, `FindLowestHpAlly`, `FindOwner`, `MoveToHealTarget`, and group/map membership filtering. Logging API and `SpellInfo::SpellName` nullability are also outside the window. These prevent semantic compatibility claims.

### License uncertainty

No SPDX/license header appears in the supplied window. The pinned blob hash is not license clearance. No donor README was supplied, so no README context comparison was possible.

### Isolated boundary tests

1. **Gate matrix:** enemy/heal target present-absent × dispel true-false at `1939`; verify whether step evaluation is entered.
2. **Target mapping matrix:** Healer vs non-Healer × default/`Enemy`/`HealTarget`/`Tank`/`Owner` × enemy/heal target present-absent, asserting targets at `1966` and `1973–1977`.
3. **Tank/owner selection:** alive/dead tank-role member, owner fallback, multiple candidates, and off-map member behavior at `1953–1962`.
4. **Null rotation precondition:** only if caller contract permits null; otherwise document as precondition.
5. **Logging boundary:** `log < 1`, unknown spell ID, null target, and missing spell info at `1942–1950`.

No native gameplay changes should be made from this window alone.