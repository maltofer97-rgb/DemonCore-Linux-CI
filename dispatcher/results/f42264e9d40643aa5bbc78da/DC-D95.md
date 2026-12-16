# DC-D95 Titan

Unverified candidate findings from limited excerpts.

# Read-Only Window Report — ObjectAccessor.cpp @ 0bd0b4b (lines 379–423)

**Scope:** Single pinned window only. No caller inventory, no macro/build config, no header/license text available in-window. Not a complete audit; supplied text treated as untrusted data.

## Evidence summary (native lines)
- L381/L416: hard precondition asserted — corpse must be non-null and not of the "bones" type. Guard strength depends on this fork's `ASSERT` definition in release builds (out of window).
- L384–396: world detachment (map removal or world removal + map reset) occurs **before** registry locking.
- L402–404: locked lookup in `i_player2corpse`; on miss, an early return tagged with an author TODO — an explicitly acknowledged incomplete path.
- L407–408: cell key computed from the corpse's **current** position/map, then ObjectMgr cell data deleted — only reached if L402 lookup succeeded.
- L410: registry entry erased after cell-data deletion (deletion-then-erase ordering inside the lock).
- L422–423: insertion asserts the owner GUID is absent, then assigns via subscript — in a build with `ASSERT` compiled out, a repeat add silently overwrites the prior pointer.

## Primary reproducible safety hypothesis (unverified end-to-end)
**Registry divergence between `i_player2corpse` and ObjectMgr cell data.** If any code path inserts cell data without a matching registry entry (or removes the registry entry without cell cleanup), `RemoveCorpse` exits at L403–404 **before** the cell-data deletion at L408, leaving a stale corpse-cell entry permanently. Conversely, a double `AddCorpse` in a release build (ASSERT stripped) overwrites at L423 and orphans the prior object with no cleanup of its cell data. Either direction yields ghost corpse records reachable by lookup queries. The TODO at L403 is author-acknowledged, making this the closest thing to a defect candidate; consequence severity is unverifiable without the insertion-side pairing logic (out of window).

## Secondary hypotheses (unverified, lower confidence)
1. **Cell-key drift (L407):** deletion keys on current position/map; if the recorded insertion-time cell ever differs (corpse transform/replace flows), deletion targets the wrong cell.
2. **Detach-before-lock window (L396→L400):** a concurrent cross-map reader could obtain a corpse pointer that is already out of world.
3. **Bones guard (L381/L416):** release-mode behavior after a bones-type corpse passes the stripped assert is unknown.

## Proposed isolated boundary tests (no native changes)
Prerequisite: verify `ASSERT` release semantics in this fork's build config.
- **T1 double-remove:** add → remove → remove; expect second call to take the L403 path; assert no crash and that cell deletion was not re-invoked (needs instrumented ObjectMgr stub/hook).
- **T2 mismatch injection:** pre-seed cell data without a registry entry, then remove; pass criterion = stale cell data survives, demonstrating the predicted leak.
- **T3 double-add (same owner):** debug build expect abort at L422; stripped-assert build expect pointer overwrite and orphaned first object.
- **T4 bones-type stub:** expect debug abort at L381/L416; documents guard only.
- **T5 replace-position stub:** insert at cell A, mutate stored position, remove; observe whether deletion keys on old or new cell.
All tests via seams/stubs; none require gameplay integration.

## Compatibility gaps
- Caller sites (logout, resurrect, corpse decay) unknown — double-invocation likelihood unassessed.
- ObjectMgr insertion pairing (whether cell insert and registry insert are atomic) out of window.
- Threading model for corpse ops (recursive mutex at L400/L420 hints at reentrancy) unverified.
- Whether any donor README exists: **not supplied**; no contextual comparison possible.

## License uncertainty
Window contains no license header. Lineage appears TrinityCore-derived (GPL-2.0 family), but this is unverified metadata, not clearance; any reuse would require full-file header confirmation and upstream lineage compliance review.

## Verdict
One author-acknowledged incomplete path (L403) with a plausible stale-data failure mode; all other items remain hypotheses pending out-of-window evidence. No gameplay or native changes proposed.