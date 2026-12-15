# DC-D73 Titan

Unverified candidate findings from limited excerpts.

# Read-only audit report — pinned windows only

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Entities/Creature/Creature.cpp` @ `1c32d4e` lines 2583–2627; donor context `n0social/project_legion/README.md` @ `a7b737d` lines 1–80. This is a partial window audit, **not** a complete audit of either file, function set, schema, or build.

## Verified evidence (from the window only)

1. **Guard against unsaved creatures exists.** `Creature.cpp:2586–2590` — `DeleteFromDB` returns early, with an error log including low GUID and entry, when the DB-table GUID is unset (typical for summons). This is a confirmed positive control, not a defect.
2. **Delete scope is exactly four tables.** Lines 2597–2611: prepared-statement deletions for the spawn row, its addon row, game-event creature rows, and game-event model/equip rows, all keyed by the same 64-bit spawn GUID; committed as one transaction at line 2613. Respawns are removed in-memory/map-side at line 2592; ObjectMgr data is deleted at line 2593.
3. **Ordering: memory deletion precedes DB commit.** Line 2593 (ObjectMgr purge) runs before the transaction commit at line 2613.
4. **No success-path logging and no script-manager/hook call appears in the window** — only the failure-path log at line 2588.
5. **Adjacent visibility logic** (lines 2616–2625): creature is visible only if alive, dying, or within corpse-remove time; otherwise invisible, layered over the base `Unit` check.

## Hypotheses vs. actual defects

- **H1 — Orphan-row coverage gap (hypothesis, high plausibility).** The window deletes from four GUID-keyed tables only. Typical same-lineage schemas also hold GUID-keyed rows in pool membership, formation, linked-respawn, and SmartAI GUID-target tables; none appear in the transaction. If present in this fork's schema, deleting a pooled/formation/linked creature leaves dangling rows that loaders would report or silently mis-handle after restart. The absence in the window is verified; the resulting orphan behavior is **unverified** pending schema and loader evidence. Not yet a confirmed defect.
- **H2 — Memory/DB divergence on commit failure (hypothesis).** Because ObjectMgr data is purged (line 2593) before commit (line 2613), a failed or dropped transaction would leave the DB row intact while the running server no longer knows the spawn — creature "reappears" after restart. Plausibility depends on the DB layer's error handling, which is outside this window. Unverified.
- **H3 — 64-bit GUID parameter mismatch (hypothesis, verification item).** `setUInt64` at lines 2598/2602/2606/2610 assumes 64-bit columns and matching statement definitions. Cross-fork merges into 32-bit-GUID cores would truncate or fail. Unverified against this fork's statement registry and schema.
- **H4 — Corpse-timer boundary (minor hypothesis).** For the dead-but-not-dying case with an unset/zero corpse-remove time, lines 2621–2624 return invisible immediately; likely cosmetic, but intent unverified.
- **No confirmed defect is demonstrated from the window alone.** All failure modes above require schema, DB-layer, or caller evidence to escalate.

## Isolated boundary tests (no native gameplay changes)

1. **Orphan test (H1):** on an isolated DB copy, seed the four covered tables plus GUID-keyed rows in pool/formation/linked-respawn/SmartAI tables; exercise the same delete path via a test harness; assert covered rows vanish and uncovered rows persist; then check loader output for dangling-GUID complaints.
2. **Commit-failure divergence test (H2):** sandboxed environment with the DB connection severed or DELETE denied between the ObjectMgr step and commit; assert whether ObjectMgr still lists the spawn and whether the DB row survives (expected divergence if H2 holds).
3. **Guard test:** call the path on a creature with no DB-table GUID; assert early return at lines 2586–2590, error log content, and that no transaction is begun.
4. **Respawn persistence test:** with a persisted respawn set, exercise the path; assert the respawn row is removed — requires `Map::RemoveCreatureRespawnTime` full-body evidence (only the call site is in window).
5. **Visibility matrix test (H4):** unit-test the state matrix {alive, dying, corpse-timer past/future/never-set} × base-unit flag; compare against a reference implementation to classify intent vs. cosmetic bug.

## License uncertainty

- Neither window contains license text. The README (lines 7, 10) identifies the lineage as AshamaneCore/TrinityCore, which strongly implies GPL-2.0-family obligations for the core, but **license metadata is not clearance** and no LICENSE file is cited in lines 1–80.
- Redistribution risk flagged, unverified: prebuilt binaries and DB dumps are packaged via the release path (README lines 53, 67); their provenance and terms are outside both windows.
- Mitigating context: the client itself is user-supplied and not in the repo (README line 27). README items such as the antivirus-exclusion advice (line 49) and hostname patching (line 76) are operational/context flags only — no evidence ties them to the audited source window.

## Compatibility gaps

- `WORLD_DEL_*` statement enums, parameter counts, and column widths must be re-verified for any cross-fork port (H3).
- Existence of the model/equip event table in the Legion-era schema is assumed by line 2609 but unverified here.
- README "Known issues" (lines 75–79) belong to the donor project; no parity or non-parity with DemonCore can be claimed from the supplied windows.

**Recommendation:** treat H1/H2 as the leading reproducible hypotheses; run the isolated tests above before any integration-level change. No native gameplay or core modifications are proposed, per acceptance criteria.