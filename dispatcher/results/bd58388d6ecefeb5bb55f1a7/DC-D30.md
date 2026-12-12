# DC-D30 Arcanist

Unverified candidate findings from limited excerpts.

# Read-only class audit — spell_paladin.cpp (pinned window only)

**Scope:** `DemonCore-Legacy/DemonCore/src/server/scripts/Spells/spell_paladin.cpp` @ `e203708a…e32e13`, lines 85–129 only. Two `AuraScript` classes in view: a 183778 proc filter (90–104) and a 196941 debuff throttle (108–129, truncated at 129). Not a complete audit.

## Evidence-based findings

**1. Silent interval fallback (lines 119–122) — behavior divergence hypothesis, not a proven defect.**
If `GetCaster()` is null (caster despawned) or effect-1 of the `JudgmentOfLight` talent aura is absent (talent removed, aura dropped), the throttle defaults to `IN_MILLISECONDS` (line 119). The comment at 106–107 claims the interval is "stored in effect 1 of the owning talent aura"; the fallback is undocumented relative to that claim. Whether the fallback matches design intent is unverified without DBC/talent data outside this window.

**2. Zero or negative talent amount disables the throttle (line 122) — strongest defect candidate, still unverified.**
`talent->GetAmount() * float(IN_MILLISECONDS)` is cast to `uint32`. If `GetAmount()` is `0`, `interval == 0`, and the guard at 125 (`getMSTimeDiff(...) < interval`) can never be true → every eligible hit passes. If the amount were negative, the float→`uint32` conversion yields a huge value → effectively no procs. Requires effect-1 amount data not present in this window to confirm.

**3. Script-instance state lifetime (line 112) — unverified hypothesis.**
`_lastProcTime` is per-script-instance mutable state. If this core's script instance is shared across multiple applications of 196941 (per-target debuffs), one target's proc would throttle another's; if instances are per-aura, behavior is correct. Lifecycle is not visible here — hypothesis only.

**4. Null-deref surface in the 183778 filter (line 97) — minor, unverified.**
`procSpell` is null-checked (96–97), but `GetSpellInfo()` itself is not. Whether `Spell::GetSpellInfo()` can return null on this core is unverified; likely safe, unproven from this window.

**5. Sentinel edge (line 125).** `_lastProcTime == 0` doubles as "never probed"; a genuine `getMSTime()` value of 0 (very early boot) is indistinguishable. Theoretical, low impact.

**6. Out-of-window dependencies.** `Judgment`, `JudgmentOfLight`, `IN_MILLISECONDS`, `getMSTime`, `ProcEventInfo`, and the debuff's `Register()` (presumably ≥130) are all outside the pinned window; charge consumption for the "forty client-defined charges" (106) is not visible here — may live elsewhere or may be absent.

## License
No license header appears in lines 85–129. Repository-level license is not in the supplied data. **License metadata is not clearance**; treat as unresolved.

## Compatibility gaps
- Legion-specific spell IDs (183778/196941) and talent effect-1 layout are content-version-bound.
- API surface (`AuraCheckProcFn`, `DoCheckProc`, `ProcEventInfo::GetActor/GetSpell`) is core-specific; not portable without verification against the target core's headers.

## Proposed isolated boundary tests (no gameplay changes)
1. Talent aura absent vs present → assert interval source and fallback value.
2. Effect-1 amount `0` and a normal value → assert throttle on/off (tests finding #2).
3. Successive procs at diff = interval−1, interval, interval+1 → assert exact boundary.
4. Two simultaneous 196941 debuffs on different targets → assert independence (tests finding #3).
5. Caster removed between procs → assert fallback path (finding #1).
6. Null `GetSpell()` and null `GetSpellInfo()` inputs to the 183778 filter (finding #4).
7. First proc with clock near zero (finding #5).

**Status:** All items above are unverified hypotheses except the arithmetic behavior of line 122, which is a code-level certainty contingent on input data not present in this window. No defect is confirmed; no native changes are warranted without full integration evidence.