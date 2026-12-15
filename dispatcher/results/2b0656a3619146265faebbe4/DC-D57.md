# DC-D57 Atlas

Unverified candidate findings from limited excerpts.

# Read-Only Window Audit — QuestData.cpp (lines 2806–2850)

**Scope:** `DemonCore-Legion/DemonCore/src/server/game/Globals/QuestData.cpp` @ `e3b70833795f68f556d42cb57f0f30cb6f491be2`, lines 2806–2850 only. This is a window review, **not a complete audit**: callers, headers, SQL schema, enum definitions, transaction commit path, and any tests are outside the supplied data. No donor README was supplied, so no upstream comparison is possible.

## Observations with native evidence

**O1 — Dead null-check (in-window, verifiable by inspection)**
- L2829: `worldQuest` is the address of a map value (`&vs.second`); L2830–2831 then tests it for null. The address of an lvalue obtained from a map reference is never null, so the guard can never fire.
- Classification: **actual defect, low severity** (ineffective defensive code; masks where a real null check would be needed).

**O2 — Unguarded nested pointer dereference (unverified hypothesis)**
- L2836–2837 dereference `worldQuest->quest->…` with no visible null test on `quest`, unlike the (dead) check at L2830.
- Classification: **hypothesis, not a defect** — construction of `WorldQuest::quest` is not in the window; it may be an invariant-guaranteed member.

**O3 — Parameter-count/order coupling not verifiable (compatibility gap)**
- L2834 fetches `CHAR_REP_WORLD_QUEST`; L2835–2845 bind 11 values (`index` 0–10). The statement's defined parameter list and column schema are not in the window, so binding order/count/type match cannot be confirmed. A mismatch would be a runtime or silent-write failure, not visible here.

**O4 — Item serialization format is ad-hoc (hypothesis)**
- L2847–2850 stream three `CLASS_NONE` fields as space-separated tokens into a string. Round-trip parse logic and array bounds of `ItemList` are outside the window; format is self-consistent within the window but unverified against the reader.

**O5 — `CheckItemForAlliance` semantics (L2808–2814)**
- Returns false only when `ITEM_FLAG2_FACTION_HORDE` is set in `GetFlags2()`; otherwise true (including flag-field zero). No null test on `proto` (L2810). Neutral/unflagged items pass by default. Whether a complementary Horde-side check exists is outside the window.
- Classification: **hypothesis** regarding over-permissive default; caller contract unverified.

**O6 — Transaction lifecycle incomplete in window**
- `trans` begins at L2818; no commit/rollback appears before L2850. Cannot confirm completion semantics.

## License status
No license header or SPDX marker is present in lines 2806–2850. The surface (`TC_LOG_DEBUG`, `CharacterDatabasePreparedStatement`, `BeginTransaction`) is consistent with TrinityCore-derived GPLv2 lineage, but **license metadata is not clearance**: no license text, header, or attribution is evidenced in this window, and custom symbols (`SaveWorldQuest`, `CHAR_REP_WORLD_QUEST`, `ITEM_FLAG2_FACTION_HORDE`) may be project-specific additions with separate provenance. Clearance = **unverified**.

## Compatibility gaps
- `GetFlags2()` / `ITEM_FLAG2_FACTION_HORDE` are Legion-branch-specific API; flag enum layout differs across donor branches — bitwise semantics not transferable without the enum header.
- `CHAR_REP_WORLD_QUEST` appears to be a non-upstream prepared statement; schema/migration not in window.
- `ItemList[CLASS_NONE]` indexing assumes `CLASS_NONE == 0` and a fixed array size — neither definition in window.

## Proposed isolated boundary tests (none executed)
1. **Statement-contract test:** mock prepared-statement recorder; run `SaveWorldQuest()` over one fixture quest; assert 11 bindings with exact order/types against the real `CHAR_REP_WORLD_QUEST` definition (verifies O3).
2. **Null-`quest` injection:** fixture `WorldQuest` with null `quest`; observe crash-vs-skip (documents O2 as defect or invariant).
3. **Item flag matrix:** `proto` with Horde flag set / cleared / flags2 field zero / null `proto`; record observed return of `CheckItemForAlliance` (documents O5 default-true behavior and null contract).
4. **Round-trip serialization:** write then parse `ItemList[CLASS_NONE]` three-token string; assert exact reconstruction (documents O4 format).
5. **Empty-store run:** `_worldQuest` empty → confirm transaction begins and commits zero statements (O6 commit-path confirmation).
6. **Guard-behavior note:** test 2's result is the only way to give L2830 meaning; per inspection it cannot trigger (O1).

## Verdict
One in-window, inspection-verifiable defect (O1, dead null-check, low severity). O2–O5 remain **unverified hypotheses**, not defects, pending out-of-window evidence. No native gameplay or persistence changes are recommended without full integration evidence (schema, statement definition, caller contracts, and passing test suite).