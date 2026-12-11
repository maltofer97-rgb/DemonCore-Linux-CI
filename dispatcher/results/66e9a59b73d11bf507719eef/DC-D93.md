# DC-D93 Sentinel

Unverified candidate findings from limited excerpts.

## Read-only provenance review

**Scope:** Supplied README/LICENSE excerpts only for Preservation, Reforged, and LegionBotAI. This is not a complete audit, and no source was copied. Repository visibility, forum statements, or public hosting do not establish permission to redistribute.

### Findings

| Project | Declared licensing | Provenance and restrictions | Assessment |
|---|---|---|---|
| **Preservation** (`The-Legion-Preservation-Project/LegionCore-7.3.5`) | No license declaration appears in the supplied excerpt. | README says the core is based on the **2020 UWOW core leak**, itself derived from an older TrinityCore version (`README.md`, lines 13–15). | **Blocked pending provenance review.** The repository-level license is not established by the supplied README. The stated leak ancestry creates unresolved provenance and rights-chain risk. A README’s “completely opensource” wording is not itself a license grant. |
| **Reforged** (`Titans-Project/LegionCore-Reforged`) | **GNU GPL v3.0**, with a linked `LICENSE` (`README.md`, lines 80–82). | Credits UWOW and prior LegionCore contributors (`README.md`, lines 76–78). README separately prohibits **commercial use** and **running a paid public server** (`README.md`, line 84). | **Blocked/conditional.** The GPLv3 declaration is not enough to clear use because the extra restriction conflicts with GPLv3’s commercial-use rights. The restriction is in the README rather than established as an enforceable license condition; nevertheless, it creates a direct license conflict and must be resolved by the rights holder or authoritative license text before use. Provenance also inherits the concerns of the credited upstream code. |
| **LegionBotAI** (`psychochaingang/LrdPsychoChains-WOW-HUB`) | Content-specific split: **documentation CC BY-SA 4.0** (`LICENSE`, lines 7–20); **code GPLv3** (`LICENSE`, lines 24–38). | States that code in `projects/` and `scripts/` is GPLv3 and gives compatibility reasons involving TrinityCore, AzerothCore, LegionCore, and mod-playerbots (`LICENSE`, lines 29–36). | **Blocked pending compatibility and rights review.** The excerpt supports separate documentation/code terms, not a single repository-wide code license. Its asserted compatibility with GPLv2 projects is not proven by the table. No file-level notices, complete source headers, dependency versions, or game-asset licensing were supplied. |

### Key evidence and caveats

- **Declared GPL versions:** Reforged explicitly declares GPLv3. LegionBotAI explicitly declares GPLv3 for code. Preservation’s supplied README contains no GPL declaration.
- **Documentation versus code:** LegionBotAI’s split is explicit. Reforged’s README restriction sits alongside a GPLv3 declaration, but the supplied material does not establish whether it is intended as a license amendment, policy statement, or enforceable condition.
- **Repository-level versus file-level rights:** The excerpts are project-level statements. They do not establish that every source file, bundled dependency, script, database, configuration file, or asset carries the same license. Individual file notices and build inputs must be checked separately.
- **Provenance/rights chain:** Preservation expressly identifies a leak-derived ancestor. Reforged credits that upstream lineage. Public repositories and contributor acknowledgments do not cure missing authorization or establish redistribution permission.
- **Compatibility gaps:** LegionBotAI lists GPLv2 and GPLv3 projects, but does not specify versions, linking boundaries, modifications, combined works, or whether claimed dependencies actually link as described. Exact GPLv2-only/GPLv3 interactions require source-level and build-level analysis.
- **Game data and assets:** No supplied excerpt establishes rights to WoW client code, server data, maps, databases, spell data, textures, models, audio, extracted assets, trademarks, or other Blizzard materials. GPL licensing of code does not grant game-data or IP rights.
- **README provenance statement:** “Completely opensource” in Preservation is a descriptive claim, not a license notice or permission from the underlying rights holders.

### Read-only status

**Do not copy, redistribute, modify, combine, or integrate any of these projects on the present evidence.** The status is **read-only research / blocked pending review**, not license clearance.

### Minimum follow-up tests

1. Inspect each repository’s authoritative root `LICENSE`, `COPYING`, per-file headers, and submodule/dependency metadata.
2. Build a provenance chain for Preservation and Reforged, identifying the exact UWOW/TrinityCore revisions and whether each was lawfully authorized.
3. Determine whether Reforged’s commercial-use prohibition is part of the granted license, a separate policy, or an accidental conflict; obtain authoritative clarification before reliance.
4. For LegionBotAI, inventory documentation, code, scripts, generated files, dependencies, and assets and verify each against its applicable notice.
5. Review actual linkage and combination boundaries for the listed GPLv2/GPLv3 projects rather than relying on the compatibility table.
6. Obtain separate authorization, or applicable licenses, for all Blizzard game data and assets; no code-license review can substitute for this.
7. Preserve upstream revision identifiers and notices in any future evaluation, but do not distribute source until the above unresolved items are closed.