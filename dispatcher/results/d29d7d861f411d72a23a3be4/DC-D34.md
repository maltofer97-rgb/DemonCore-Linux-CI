# DC-D34 Phantom

Unverified candidate findings from limited excerpts.

## Scope and limits

Read-only static review of the two supplied pinned windows only. Not a complete audit, no runtime execution, no integration proof. Supplied text treated as untrusted data. No retail behavior inferred.

## Native evidence

`DemonCore-Legion/DemonCore-Playerbots/src/PlayerbotAI.cpp` @ `6441b4338e7d247ca2b9d03aaf95318c0862715c`:

- Lines 1934, 1939–1940: `healTarget` may be non-null; execution continues when either `enemy` or `healTarget` exists even if no dispel is configured.
- Lines 1953–1962: `tank` is selected only from a living, non-bot member with Tank role; otherwise an alive owner may become `tank`. If neither exists, `tank` remains null.
- Lines 1966–1977: per-step target resolution. `StepTarget::Tank` at line 1976 assigns `tank` when `enemy || healTarget`, with no null or liveness recheck at that point. By contrast, `StepTarget::Owner` at line 1977 rechecks `owner && owner->IsAlive()`.

## Specific reproducible safety hypothesis

**H1 — null or stale Tank-step target:** When a rotation contains a `Tank`-target step and either `enemy` or `healTarget` is non-null, but there is no living Tank-role member and no living owner fallback, line 1976 deterministically resolves the step target to null. A second variant: a tank alive at selection lines 1955–1961 may die before line 1976, and line 1976 does not revalidate liveness.

This is a reproducible **target-resolution outcome** from the supplied control flow. It is **not a proven defect** because the downstream cast/use path after line 1978 is not supplied. Whether null or dead targets are safely rejected remains unverified.

## Actual defects vs unverified hypotheses

- **Proven from supplied window:** target resolution for `StepTarget::Tank` can yield null under the input conditions above; the Owner path has an explicit liveness guard while the Tank path does not at line 1976.
- **Unverified:** any crash, invalid cast, or gameplay error from that null/stale target. That depends on downstream code outside the supplied window.
- No actual safety defect is established by this window alone.

## Donor README context and compatibility gaps

`Ildourol/mod-twow-azeroth-voices/README.md` @ `ad96f179cdf8f8b1d5ed601845f5fafa5f02d6d0`:

- Lines 3–8, 12: claims targeting `tortoise-wow`/vMaNGOS and Turtle WoW/Vanilla clients.
- Line 7 and line 14: claims `TortoiseBots` PlayerBots compatibility.
- Line 17 and line 49: claims module-space isolation and no core edits.
- Line 39: only a table-of-contents entry for “License”; no license grant text is supplied in lines 1–80.

Compatibility gap: the README does not mention `DemonCore-Legion`, this commit, `PlayerbotAI.cpp`, Tank targeting, or null-target handling. Its claims are for a different core/bot ecosystem and do not establish API, ABI, or behavioral compatibility with the native file. Client badges are not evidence for server-side bot target safety.

## License uncertainty

No license grant is visible in the supplied README window or the supplied `PlayerbotAI.cpp` window. README badges and the line 39 TOC entry are metadata, not clearance. License status for both windows remains unresolved; do not treat commit pinning or README claims as reuse permission.

## Proposed isolated boundary tests

No production gameplay change is warranted. These are test-harness cases for a test-only seam around target resolution; if no seam exists, they remain static hypotheses.

1. **Null Tank fallback:** fake members contain no living Tank-role member; owner null; enemy non-null; rotation has a Tank step. Assert target resolution is null and downstream cast sink is not invoked with null.
2. **Dead owner fallback:** owner null or dead at resolution; enemy non-null; Tank step. Same assertion as above.
3. **Tank dies before step:** Tank member alive at selection, then marked dead before Target step. Assert whether line 1976 revalidates; if not, downstream must reject dead target.
4. **Owner liveness contrast:** owner alive at selection then dead before Owner step. Line 1977 should resolve null; verify downstream handles it identically.
5. **Early-return boundary:** no enemy, no heal target, no dispel. Assert lines 1939–1940 return before Tank/Owner target resolution.

## Conclusion

H1 is a concrete, falsifiable safety hypothesis supported by the asymmetry at lines 1976–1977, but it is not an actual defect without downstream evidence. Donor README claims provide context only and do not establish compatibility or licensing. No native gameplay changes should be made without full integration evidence.