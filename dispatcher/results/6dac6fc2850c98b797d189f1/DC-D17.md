# DC-D17 Arcanist

Unverified candidate findings from limited excerpts.

# Read-Only Class-Mechanic Audit — Client 26972 (Not a complete audit)

Scope: supplied blobs only. No SQL DB, SpellInfo dumps, license files, Playerbots code, or test suites were provided; nothing outside the three excerpts was inspected.

## 1. Spirit Shell / Trail of Light hook — 26972 binding NOT verified

**File:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_priest.cpp` @ `25ed2cef9ee0f3087754c3e171b6a858006098d4`

- Lines 30–31: script claims hooks on Heal 2050, Flash Heal 2061, Greater Heal 2060, Prayer of Healing 596, and Spirit Shell **109964** — not 26972.
- Lines 49–78 (Trail of Light): on Flash Heal 2061, reads aura 200128 effect 0, takes `saveTargets.back()` as previous target (line 58), skips if same as current (line 59), heals via spell 234946 only if caster distance ≤ 40.0f (line 63), then clears all stored targets and adds the current one (lines 71–75).
- Lines 79–87 (Spirit Shell): gated on `caster->HasAura(109964)` (line 79), absorbs existing 114908 effect, caps at 60% of target max health (lines 83–84), applies 114908 and zeroes the hit heal (lines 85–86).

**Findings / gaps:**
- **No occurrence of spell ID 26972 appears anywhere in the supplied data.** No SQL binding (`spell_script_names` or equivalent) and no `SpellInfo` verification for 26972 were provided. Whether 26972 reaches `spell_pri_spirit_shell` is **unverified — hypothesis only**.
- Phase: line 79 checks aura on the *caster*; whether 26972 grants that aura is unproven without DB/SpellInfo evidence.
- "Heal once": achieved indirectly — `SetHitHeal(0)` at line 86 zeroes only this hit; multi-heal behavior across separate casts is untested.
- Distinct casters: Trail of Light logic keys only off the casting player's aura (line 51); no cross-caster interaction exists or is needed in the shown code — but interaction with 26972's aura application path is unknown.
- 40.0f range (line 63) and `back()` previous-target selection (line 58) are hard-coded; correctness vs. retail is **unverified**.

## 2. Garrote — 703

**File:** `DemonCore-Legacy/../spell_rogue.cpp` @ `7ddb6fa85481beea6f1cf867a0d90e02d61db20d` (path as supplied: `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_rogue.cpp`)

- Lines 158–163: stealth snapshot in `BeforeCast` — FORM_STEALTH, aura 1784, aura 11327, or `ROGUE_SUBTERFUGE_AURA`.
- Lines 165–173: silence — only when `_castFromStealth` is true **and** caster has `ROGUE_GARROTE_RANK_2`; casts `ROGUE_GARROTE_SILENCE`. Subterfuge check at line 175 uses `ROGUE_SUBTERFUGE` (buff) while the snapshot at line 162 uses `ROGUE_SUBTERFUGE_AURA` — **constant definitions were not supplied; whether these are the same spell ID is unverified**.
- Lines 178–186: Subterfuge bonus from EFFECT_1 aura amount, else computed from SpellInfo; applied once to EFFECT_0 periodic via `ChangeAmount` — **no stacking cap, no refresh-de-duplication shown**; repeated applications could theoretically stack additively (hypothesis).
- **Failed/missed cast:** `AfterHit` returns early if `_castFromStealth` false (line 169), but a miss that still produces a hit record vs. full miss is untested; no explicit miss handling exists.
- Lines 203–209: death trigger — cooldown/talent refund (`ROGUE_THUGGEE`) on `AURA_REMOVE_BY_DEATH` only; snippet cuts off at line 209 — **rest of handler not supplied; behavior incomplete**.

## 3. Burning Rush — 111400

**File:** `DemonCore-Legion/DemonCore/src/server/scripts/Spells/spell_warlock.cpp` @ `1848cc542064453af45198efc762b0debfda01fd`

- Lines 62–71: toggle cancellation — if aura 111400 already active, removes it with `AURA_REMOVE_BY_CANCEL` and returns `SPELL_FAILED_DONT_REPORT` (line 68), preventing reapplication.
- Lines 73–76: `OnCheckCast` hook only — "repeated CheckCast" behavior across recasts is implied but **not demonstrated by any test**.
- Lines 88–100: exact threshold — `HealthAbovePct(9)` (line 92); removal is suppressed via `PreventDefaultAction()` before `GetAura()->Remove()` (lines 96–97) to avoid ticking after removal. Registered on EFFECT_1 `SPELL_AURA_PERIODIC_DAMAGE_PERCENT` (line 104).
- **Gaps:** whether the aura is removed before or after other 111400 effects (e.g., movement speed) apply at ≤9% health, and behavior at exactly 9% vs. 8%, are untested.

## Cross-cutting gaps

| Item | Status |
|---|---|
| SQL binding for `spell_pri_spirit_shell` / 26972 | **Not supplied — unverified** |
| SpellInfo verification for 26972 | **Not supplied — unverified** |
| Player and Playerbots cast reproducibility | **No tests supplied; no claim made** |
| License | **No LICENSE file in data — license uncertainty remains** |
| Modern retail / Wowhead / Blizzard values | Not used; no scraping performed |

## Verdict

All findings above are pinned to exact file/line evidence or explicitly flagged as unverified. The 26972 binding question cannot be answered from the supplied data and remains the blocking hypothesis. Uncertain items stay hypotheses; no gameplay Draft PR should proceed without independent Sentinel review. Not a complete audit.