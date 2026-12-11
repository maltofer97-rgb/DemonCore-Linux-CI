# DC-D24 Atlas

Unverified candidate findings from limited excerpts.

# Read‑Only Source‑Window Report — QuestData.cpp (e3b7083, lines 813–857)

**Scope:** Single pinned blob window, `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp` @ `e3b70833795f68f556d42cb57f0f30cb6f491be2`, lines 813–857 only. This is not a complete audit; behavior outside the window (objective consumers, DB layer, callers of `LoadQuests`) was not inspected. Donor README was not supplied, so no donor cross‑reference exists for this window.

## 1. What the window actually does (evidenced)

- **816–821:** else-branch guard: `SourceItemId == 0` with `SourceItemIdCount > 0` → `sql.sql` error logged, count forced to `0`. Paired corrective `UPDATE` on `quest_template_addon.ProvidedItemCount` is **commented out** (820).
- **823–836:** `SourceSpellID` validated through `sSpellMgr->GetSpellInfo` (825) and `SpellMgr::IsSpellValid` (831); missing → 0 (829), broken → 0 (834). No persistence path shown.
- **838–854:** per-slot `ItemDrop[j]` loop:
  - 840–847: nonzero drop id with no `ItemTemplate` → error, `ItemDrop[j] = 0` (845); corrective `UPDATE` on `quest_template.ItemDrop1..4` **commented out** (846).
  - 849–852: `ItemDrop[j] == 0` **on entry** with `ItemDropQuantity[j] > 0` → error, quantity forced to `0` (852).
- **856–857:** objective iteration begins; window ends before any objective logic.

## 2. Specific reproducible safety hypothesis (primary finding)

**H‑1 — orphaned `ItemDropQuantity` after failed item lookup (intra‑iteration control‑flow gap).**
Evidence: the quantity guard at 849 is the `else if` of the test at 840. When `ItemDrop[j]` is nonzero but the item template is missing, control enters the 842–847 branch, sets `ItemDrop[j] = 0` at 845, and **never reaches 849 in that same iteration**. Therefore, for a row with `ItemDropN = <nonexistent entry>` and `ItemDropQuantityN > 0`, post‑load state is `ItemDropN = 0` with `ItemDropQuantityN` unchanged — the exact inconsistency the 849–852 branch exists to prevent, reached by a different path.

- **Classified as:** *evidenced state inconsistency derived from in‑window control flow* — **not** yet a confirmed defect. Downstream impact (whether any consumer reads `ItemDropQuantity` independently of its paired drop id, including code at 856+) is **unverified**; no gameplay change is claimed.
- **Corroborating asymmetry:** the analogous pair at 816–821 *does* clear the count when the id is 0.

**H‑2 — runtime/DB divergence (evidenced divergence, impact unverified).** All corrective writes are commented out (813, 820, 846). Normalization is therefore process‑lifetime only; the same errors recur each boot. Whether that is intentional (read‑only loader policy) or a regression is **unverified** without surrounding code/history.

## 3. Other unverified hypotheses (not defects)

- A nonzero drop id with `ItemDropQuantity == 0` is not handled anywhere in 838–854 (no `else` under 841 for the valid‑item case); may be handled at 856+ or elsewhere — **unverified**.
- `SourceItemId != 0` with `SourceItemIdCount == 0` (mirror of 816) lies above the window — **unverified**.
- Severity semantics of `TC_LOG_ERROR("sql.sql", …)` as a data‑integrity channel vs. fatal signal — **unverified**.

## 4. License

No license header, SPDX tag, or grant appears inside lines 813–857. Repository lineage/naming suggests a GPL‑family emulator fork, but **license metadata is not clearance** and no license text was present in the supplied window. Provenance and redistribution status of this blob remain **uncertain**; treat as uncleared until a top‑level license file and contributor provenance are inspected separately.

## 5. Compatibility gaps

- Logic is coupled to a specific DB schema: `quest_template_addon.ProvidedItemCount`/`SourceItemId(Count)`/`SourceSpellID` and `quest_template.ItemDrop1..4`/`ItemDropQuantity1..4` (813, 820, 844, 846, 851). Legion‑era (7.x) column layout assumed; schema drift in later branches would silently change which rows enter which branch.
- Loop bound `QUEST_ITEM_COUNT` with `uint8 j` (838) — if a schema exposes more than 4 drop slots, excess columns are never validated here (**unverified** against the schema file, not supplied).
- Field/log‑label mapping (`qinfo->SourceItemIdCount` ↔ `ProvidedItemCount`, 813/818/820) is assumed consistent with the addon table; not verified against the schema definition.
- No donor README supplied → no upstream/downstream divergence assessment for this window.

## 6. Proposed isolated boundary tests (synthetic rows only, no native changes)

| # | Input row (quest_template) | Expected observation | Purpose |
|---|---|---|---|
| T1 | `ItemDrop1 = 999999` (no template), `ItemDropQuantity1 = 5` | Exactly one `sql.sql` error (844); record whether post‑load state is `Drop=0, Qty=5` | **Confirms/refutes H‑1** |
| T2 | `ItemDrop1 = 0`, `ItemDropQuantity1 = 5` | Error at 851; `Qty → 0` | Baseline for the 849 guard |
| T3 | `ItemDrop1 = valid id`, `ItemDropQuantity1 = 0` | No branch in window fires; document actual state | Unhandled‑case probe |
| T4 | `SourceItemId = 0`, `SourceItemIdCount = 3` | Error at 818; `Count → 0`; row unchanged on disk (820 commented) | Confirms H‑2 runtime‑only |
| T5 | `SourceSpellID = nonexistent` / valid‑but‑`IsSpellValid == false` / valid | Field → 0 / → 0 / retained; one error each for first two | 823–836 matrix |
| T6 | Re‑boot after T1/T4 | Same errors reappear; DB values unchanged | Verifies non‑persistence (H‑2) |
| T7 | All four `ItemDropN` slots invalid simultaneously | Four independent errors; no cross‑slot interference | Loop isolation (838) |

All tests are loader‑level assertions on synthetic data; none requires gameplay integration. Any native gameplay change is **out of scope** until T1/T6 results and consumer code at 856+ are inspected under full integration evidence.