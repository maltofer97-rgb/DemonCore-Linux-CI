# DC-D25 Phantom

Unverified candidate findings from limited excerpts.

## Scope and limits

Read-only review of `DemonCore-Legion/DemonCore-Playerbots/src/PlayerbotAI.cpp` at blob `6441b4338e7d247ca2b9d03aaf95318c0862715c`, supplied lines 1655–1699. This is not a complete audit: the window begins at the end of a prior function (1655–1656) and ends mid-`SelectTarget`, inside the battleground/arena branch at 1697–1699. No donor README or license text was supplied.

## Native evidence

- Lines 1658–1659 state the intended targeting rule: ordered target, assist target, or attacker; “a bot never pulls.”
- Lines 1665–1672 handle `_orderedTarget`: they validate accessor lookup, world state, liveness, and `IsValidAttackTarget`, then return the target with `ordered = true`. There is no explicit `GetEngageRange`, distance, map-equality, combat, or group/assist check in this branch.
- Lines 1688–1692 define `usable` for other selection paths and explicitly check same map and `GetDistance(unit) <= range`.
- Lines 1676–1685 give self-bots a separate ordered-target path using the player’s selection, accepting hostile targets or targets already in combat.

## Specific reproducible safety hypothesis

**H1 — ordered-target range bypass:** If `_orderedTarget` can become populated with a valid, alive, attackable unit outside `GetEngageRange`, `SelectTarget` will return it as ordered without applying the range check used by the `usable` predicate. This is a concrete code asymmetry between lines 1665–1672 and 1688–1692.

Reproduction at unit/boundary level: use an isolated fake/stub `Player`/`Unit`/accessor context, set `_orderedTarget` to a same-map, in-world, alive, valid attack target at distance greater than `GetEngageRange`, call `SelectTarget`, and observe whether it returns that target with `ordered = true`. This tests the hypothesis, not native gameplay.

**Actual defect status:** not established. Ordered targets may intentionally bypass engage range. The comment “a bot never pulls” at line 1658 and the ordered-target exception are consistent only if ordered targets are treated as explicit player commands. Without the population site for `_orderedTarget` and the `GetEngageRange` contract, this remains an unverified safety hypothesis, not a proven defect.

## Isolated boundary tests

1. Ordered target valid, alive, same map, within range → expect returned and `ordered = true` (baseline).
2. Ordered target valid, alive, same map, just over range → H1 predicts returned and `ordered = true`; this is the key boundary.
3. Ordered target dead, not in world, or invalid attack target → expect `_orderedTarget` cleared and no ordered return (lines 1668–1673).
4. Ordered target cross-map: test whether the accessor can return it. Lines 1665–1672 lack the map check present at line 1690, but `ObjectAccessor::GetUnit` may be map-scoped. This is unverified, not a defect.
5. Self-bot selected target: friendly, neutral in combat, hostile, self, dead, and out-of-range variants → line 1681’s `(hostile || in combat)` condition may admit a non-hostile combatant if `IsValidAttackTarget` allows it. This is a second unverified hypothesis; the comment at 1676 indicates the “already in a fight” behavior may be intentional.
6. Fallback `usable` boundary: same-map distance exactly equal to range and range plus epsilon; different-map unit. Lines 1688–1692 support these checks, but the downstream selection path is outside the window, so end-to-end behavior cannot be confirmed.

Battleground/arena behavior cannot be tested from this window because line 1699 cuts off before the branch body.

## License and compatibility gaps

- License: no license header, SPDX identifier, LICENSE file, or third-party notice appears in the supplied window. License is unknown; blob pinning is not clearance. Repo-level license and file-header review would be required before any redistribution claim.
- Donor README: none supplied, so no donor-context comparison is made.
- Compatibility: the code depends on `ObjectAccessor`, `PlayerbotMgr::GetEngageRange`, `AssistMode`, `BotBattleground`, and `Player`/`Unit` APIs whose exact versions are not evidenced here. No build or integration evidence is provided.
- Missing state context: `_orderedTarget`, `_selfBot`, and `_assist` definitions and all mutation sites are outside lines 1655–1699.

## Conclusion

The strongest reproducible hypothesis is ordered-target engagement outside the configured engage range because the ordered branch at lines 1665–1672 lacks the distance check used by the fallback predicate at lines 1688–1692. That asymmetry is concrete; a safety defect is not proven. No native gameplay change should be made without the ordered-target population path, `GetEngageRange` contract, and full integration tests.