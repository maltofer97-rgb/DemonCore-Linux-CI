# DC-D74 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Report — `spell_priest.cpp` lines 154–198 (pinned blob `25ed2cef…`)

**Scope caveat:** This is a single-window source review of one function body, not a complete audit. The window begins mid-function (line 154–155 is the tail of a preceding routine), so control flow entering `HandleDummy` (line 158) and all downstream consumers of the computed values lie outside the supplied evidence. No donor README, header block, or adjacent `Unit.h`/`SpellScript` definitions were supplied.

**Path:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_priest.cpp`
**Anchor:** blob `25ed2cef9ee0f3087754c3e171b6a858006098d4`, lines 154–198

---

## 1. Observed facts in-window

| Lines | Observation |
|---|---|
| 160, 162 | Caster and expl-target are null-checked before use — guards present. |
| 166 | `GetSpellInfo()->Effects[EFFECT_0]->BasePoints` is dereferenced with no visible null/bounds guard on `GetSpellInfo()` or on the `Effect` object; assigned to `float basePct`. |
| 170–171 | Both health percentages read from live units. |
| 173–181 | Symmetric cross-assignment pattern: target's heal derives from caster's pct and vice versa, each clamped to `basePct` in the low branch. |
| 174, 176, 181 | `int32(...)` narrowing applied to the *pct argument* of `CountPctFromMaxHealth`. |
| **179** | **Asymmetry:** the *return value* of `CountPctFromMaxHealth` is narrowed through `int32(...)` before assignment, unlike lines 174/176/181 where the same narrowing wraps only the argument. This is an actual, reproducible source inconsistency (fact), not yet a defect. |
| 183, 191 | Health compared against `uint32(...)` casts of float quantities (`targetHeal`, `casterHeal`). |
| 185–189, 193–197 | Result written into float accumulators; no clamping, saturation, or sign validation visible before the window ends at line 198. |

---

## 2. Safety hypotheses (unverified — none confirmed as defects)

**H1 — Float→unsigned narrowing wrap (lines 183, 191).**
If `targetHeal`/`casterHeal` is negative or exceeds `UINT32_MAX`, the `uint32(...)` conversion is implementation-defined/UB in C++, so the branch conditions can invert. A negative heal would then take the "damage" branch (185/193) and produce a negative or nonsensical magnitude. *Trigger candidates:* non-positive `BasePoints` on Effect 0, or `CountPctFromMaxHealth` invoked with a non-positive pct. **Reproducibility requires DBC/effect metadata not in window.**

**H2 — Null/bounds deref at line 166.**
A spell whose script is attached but whose Effect 0 is absent or null (data mismatch, hotfix drift) yields an unchecked dereference. *Unverified:* whether `GetSpellInfo()` and `Effects[]` are contractually non-null in this core revision.

**H3 — Narrowing inconsistency at line 179.**
If `CountPctFromMaxHealth` returns `uint32` above `INT32_MAX`, the `int32(...)` conversion becomes negative, flowing a negative `casterHeal` into the line-191 cast and compounding H1. *Unverified:* return type and magnitude bounds of `CountPctFromMaxHealth` — `Unit.h` not supplied.

**H4 — Truncation of fractional pcts (lines 174, 176, 179, 181).**
Float pcts truncated toward zero at each `int32(...)` boundary; off-by-one deltas versus expectations. *Likely cosmetic, unverified.*

**Not claimed:** No retail/in retail-behavior inference, no gameplay-correctness judgment, no claim that any of H1–H4 fires under production data.

---

## 3. License metadata — uncertainty

No license header appears inside lines 154–198, and no `LICENSE`, `COPYING`, or file-header text was supplied. File naming and tree layout are *suggestive* of a TrinityCore-derived lineage, but **lineage is not clearance**. Until the blob's header and the repository's top-level license are read directly, license status for this file is **unverified**. GPL-style FOSS exceptions, if any, apply to distribution obligations, not to safety review.

---

## 4. Compatibility gaps

- **Missing symbols:** `GetHealthPct`, `CountPctFromMaxHealth` (signature: `int32` vs `uint32` pct; return width), `SpellEffect::BasePoints` static type, `SpellScript` effect dispatch — none resolvable from this window.
- **No donor README supplied** → cross-source comparison impossible; the acceptance criterion's "donor README as context" cannot be exercised.
- **Behavioral contract unknown:** whether downstream code (line 199+) clamps `casterDamage`/`targetDamage` before application determines whether H1/H3 are latent or reachable.
- **Compiler semantics:** signed/unsigned and float-cast behavior differ across MSVC vs. GCC; results may be toolchain-dependent.

---

## 5. Proposed isolated boundary tests (no native gameplay changes)

1. **Cast-boundary unit test:** drive `HandleDummy` with synthetic caster/target at 1%, 50%, 100% health and `basePct` at 0, 1, 50, 100, 101, plus a negative Effect-0 `BasePoints` fixture; assert all produced heal/damage magnitudes are non-negative and ≤ unit max health. *(Targets H1, H3, H4.)*
2. **Negative-input probe:** inject a negative `casterHeal`/`targetHeal` value at the line-183/191 boundary in a harness build; assert the branch selection matches the unsigned interpretation or that a clamp fires. *(Targets H1.)*
3. **Missing-effect fixture:** attach this script to a spell definition with Effect 0 absent/null; assert a controlled error rather than a dereference. *(Targets H2.)*
4. **Static scan:** repo-wide grep for `uint32(` casts applied directly to float locals in script handlers; and for `int32(` applied to `CountPctFromMaxHealth` return values — compare call-site conventions. *(Targets H3 pattern prevalence.)*
5. **Round-trip differential:** run tests under both MSVC and GCC sanitizers (`-fsanitize=float-cast-overflow,undefined`) to expose H1/H3 toolchain divergence.

**Disposition:** All of H1–H4 remain **unverified hypotheses**. The only in-window confirmed item is the line-179 cast asymmetry (a source inconsistency, not yet a demonstrated defect). No native gameplay changes should be made without full integration evidence including downstream usage (line 199+), `Unit.h` signatures, and DBC effect metadata.