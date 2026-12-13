# DC-D54 Titan

Unverified candidate findings from limited excerpts.

# Read-only audit: DemonCore `Creature.cpp` @ `1c32d4e`, lines 1152–1196

## Scope & limits
Single pinned window inside the `ALIVE` case of the creature update loop. Preceding switch cases are truncated; all referenced members/functions resolve outside the window. This is not a complete audit, and no donor README was supplied in the data, so no upstream-context comparison is performed.

## Evidence-based observations (facts from the window)
- **L1158–1168 (charm swap):** On `NeedChangeAI`, the AI is swapped via `UpdateCharmAI` (L1160), re-enabled (L1162), and `AttackStart` fires on the resolved last charmer only when not evading (L1163–1165). Unresolvable/despawned charmer safely skips the attack; GUID cleared unconditionally (L1167).
- **L1170–1176:** AI updates are gated on evade-state and enablement; guarded by a manually set/cleared boolean (L1173/L1175) — not RAII. No early exit exists between set/clear inside the window, but the guard is fragile to any future control-flow change.
- **L1178–1196:** After the AI update, members are accessed (idle chat L1178, regen timer L1181–1187, power-regen flag L1189, counter and regeneration L1191–1195) **with no liveness re-check**.
- **L1194–1195:** The threshold test uses `GetRegenerateInterval()` while the decrement uses `m_sendInterval` — two distinct pacing sources, decremented once per update with no clamp or normalization loop.

## Safety hypotheses (unverified — not claimed as defects)
- **H1 (object lifetime, strongest):** If a path reachable from the AI update (L1174) removes or deletes the creature (script despawn, summon expiry), the accesses at L1175–1196 would operate on freed memory. Whether this materializes depends on removal semantics (deferred end-of-map removal vs. immediate deletion) defined outside the window. Requires integration evidence before any fix.
- **H2 (arithmetic drift):** With `m_sendInterval` below the regenerate threshold and per-update `diff` exceeding `m_sendInterval`, the counter drifts positively and unboundedly (single decrement per frame regardless of elapsed thresholds). If the threshold can reach zero, the condition is always true and repeated decrements may wrap an unsigned counter. Impact depends on the counter's consumer, also outside the window.
- **H3 (minor, charm block):** `AttackStart` (L1165) runs on the freshly swapped AI outside any guard; behavior with a self-referential or friendly charmer depends on `AttackStart` preconditions not visible here.

## Proposed isolated boundary tests (no gameplay changes)
1. **T1 pure-arithmetic harness:** extract the L1191/1194/1195 relation (no core linkage); sweep threshold {0,1,1000,2000} × send-interval {0,1,1000,4000} × diff {0,1,500,2000,5000} over 10⁴ steps; assert boundedness and no unsigned wrap. Expected failure signatures exercise H2.
2. **T2 lifetime probe:** mock AI whose update triggers despawn; instrument reads at L1178–1196; verify against the removal-list semantics before drawing conclusions.
3. **T3 charm-null regression:** `NeedChangeAI` with a stale `LastCharmerGUID` → no attack, GUID cleared (L1163–1167).
4. **T4 evade interleave:** `NeedChangeAI` true + evade mode → attack skipped (L1163), AI update skipped (L1170), state stable.
5. **T5 timer equality:** regen timer equal to diff zeroes in one update (L1183–1184); confirm field signedness from `Creature.h` (outside window).

## License uncertainty
No license text or README present in the supplied data. Structure and identifiers suggest TrinityCore/MaNGOS lineage (historically GPL-2.0), but license metadata is not clearance: GPL-2-only vs. GPL-2-or-later ambiguity across merged upstreams, unverified provenance of the pinned blob, and potentially differing third-party script components. Repository-level review required.

## Compatibility gaps
Types and invariants (`m_regenTimerCount` signedness, `m_sendInterval` nonzero-ness, `GetRegenerateInterval()` range, removal semantics) resolve in headers not supplied. No compile/runtime verification was possible; line references are valid only for blob `1c32d4e2441830041dc21e0f1cf337de080a157f`.

## Verdict
No demonstrable defect from window evidence alone. H1 (post-AI-update lifetime) and H2 (mixed-interval drift) are the two reproducible test targets; both require full integration evidence before any native change, per acceptance criteria.