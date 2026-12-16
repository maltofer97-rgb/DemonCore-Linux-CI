# DC-D85 Arcanist

Unverified candidate findings from limited excerpts.

# Read-only classes audit — `spell_shaman.cpp` lines 494–538

**Scope caveat:** This is a partial, single-window review of the pinned blob (`DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_shaman.cpp` @ `354cd3636d5076608767f9b546791e22ad13e284`). It is **not** a complete audit: no header lines, no sibling spell scripts, no script-registration file, and no engine sources were supplied.

## 1. Native evidence observed

| Lines | Observation |
|---|---|
| 494–496 | Tail of `spell_sha_cloudburst_heal`; effect-0 heal binding for an unrelated class — context only. |
| 498–530 | `spell_sha_ancestral_guidance` (AuraScript, aura 108281). |
| 503–513 | `CheckProc`: excludes proc source spell **114911** (self-reference guard); else requires `HealInfo` with heal > 0, else `DamageInfo` with damage > 0. |
| 515–523 | `HandleProc`: calls `PreventDefaultAction()`; picks amount from heal-info else damage-info (519); `CalculatePct` against `aurEff->GetAmount()` (520); guarded by `heal > 0.0f` (521); self-targeted `CastCustomSpell(..., 114911, ..., true)` (522). |
| 525–529 | Registers `DoCheckProc` (527) and `OnEffectProc` on `EFFECT_0` / `SPELL_AURA_PERIODIC_DUMMY` (528). |
| 532–538 | `spell_sha_ancestral_guidance_heal` (SpellScript) begins; `FilterTargets` signature at 537, body opens at 538 and is **cut off by the window**. |

## 2. Specific reproducible safety hypotheses (unverified — not defects)

- **H1 — conditional dereference at line 519.** `eventInfo.GetDamageInfo()->GetDamage()` is evaluated when `GetHealInfo()` is null. Safety currently rests on `CheckProc` (509–512) having been the sole gate. *Hypothesis:* any path that delivers `OnEffectProc` without first running `DoCheckProc` (engine bypass, charge consumption, direct `EffectProc` invocation) yields a null deref at 519. Reproducible by forcing a proc event with both infos null. **Unverified — requires engine harness.**
- **H2 — attribution mismatch at line 522.** `HandleProc` casts from/to `eventInfo.GetActor()` and never asserts the actor equals the aura's holder. *Hypothesis:* an event attributed to a unit other than the aura target would move the cast to the wrong unit. **Unverified.**
- **H3 — recursion guard brittleness at line 506.** The guard is a hard-coded ID match on 114911. *Hypothesis:* if the triggered spell's ID differs (rank/talent/data change) or the aura is re-applied mid-cast, the guard no longer applies. **Unverified — needs data-driven ID sweep.**
- **H4 — float gate at line 521.** `heal > 0.0f` after `CalculatePct` means sub-1 rounding can silently skip the cast; and `uint32 amount` (519) presumes non-negative input, which `CheckProc` enforces only if it ran (ties to H1). **Unverified.**
- **H5 — triggered-cast flag at line 522.** The `true` trigger flag bypasses normal cast preconditions; *hypothesis* of unintended GCD/cooldown/LOS bypass. **Unverified.**

No item above is confirmed as an actual defect from this window alone.

## 3. Coverage / compatibility gaps

- **Window truncation:** `FilterTargets` body (537–538+) is absent — target filtering, count limits, and friendly/hostile checks for 114911 are unknown. Effect-distribution behavior cannot be assessed.
- **Registration completeness:** `spell_sha_ancestral_guidance_heal`'s `Register()` and the script-loading table are outside the window — binding of 108281/114911 to these classes is assumed, not shown.
- **Client-data dependency:** the `SPELL_AURA_PERIODIC_DUMMY` / `EFFECT_0` assumption for aura 108281 must match Legion 7.x DBC/DB2; not verifiable here.
- **API drift:** `ProcEventInfo`, `HealInfo`, `AuraCheckProcFn`, `CastCustomSpell` signatures vary across core revisions; compatibility with any other pinned revision is untested.
- **No donor README** was supplied in the data — no donor-context comparison was possible.

## 4. License uncertainty

No license header, `LICENSE` file, or provenance metadata appears in the supplied window. **License metadata would not constitute clearance regardless.** Redistribution/modification status of this pinned source is **undetermined**.

## 5. Proposed isolated boundary tests (no gameplay changes)

1. **Proc-gate matrix:** feed `CheckProc` heal=0, heal<0, damage=0, both-null, heal>0, damage>0, source-ID=114911, null actor → assert only the two positive cases return true.
2. **Forced ungated proc:** invoke `HandleProc` with both infos null → observe H1 dereference behavior in a harness, not in-game.
3. **Loop guard:** trigger 114911 with its own proc flags enabled → assert no second 114911 cast.
4. **Actor attribution:** aura on unit A, event attributed to unit B → record which unit casts (H2).
5. **Percentage edges:** `aurEff->GetAmount()` at 0, 1, 100, >100 with minimal heal values → verify the 521 gate and rounding (H4).
6. **FilterTargets suite** (deferred until the full function body is obtained): mixed friendly/enemy lists, empty list, self-only.

**Acceptance status:** native line citations provided; hypotheses labeled unverified; tests isolated and non-invasive; **no native gameplay change is proposed or warranted without full integration evidence.**