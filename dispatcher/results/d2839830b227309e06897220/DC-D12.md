# DC-D12 Sentinel

Unverified candidate findings from limited excerpts.

## Evidence-based report

**Scope:** Limited, read-only review of the two supplied files and metadata. No repository, dependency manifest, commit graph, tests, or PR context was available. This is **not a complete audit**.

### 1. Exact pinned revision

| Artifact | Supplied revision | Assessment |
|---|---:|---|
| `Hisha/mod-living-world/LICENSE` | `7e29268092e49279dc423dd1f5122690be4d8cf7` | Exact blob ID is supplied. It does not identify the containing commit, branch, tag, or release. Exact revision of the **repository snapshot** is therefore not established. |
| `mod-playerbots/mod-playerbots/src/Util/ThreatHelpers.h` | `432aba9e0cbd3448734ad280fa81b9167deedb99` | Exact blob ID is supplied. It likewise does not identify the containing commit or release. Exact revision of the **repository snapshot** is therefore not established. |

**Acceptance status:** **Not demonstrated.** The accepted identifiers are exact blob pins, but the requirement appears to call for an exact commit/release pin.

### 2. SPDX, copyright, and licensing

#### `Hisha/mod-living-world/LICENSE`

- `LICENSE:1` identifies the license as “MIT License.”
- `LICENSE:3` states `Copyright (c) 2026 Kevin Smith`.
- `LICENSE:5-13` contains the standard MIT grant and notice-retention condition.
- `LICENSE:15-21` contains the standard MIT warranty and liability disclaimer.
- No SPDX tag is present in the supplied license text.
- MIT commonly permits relicensing under different terms, so the MIT designation itself does not prove that every file in the repository is MIT-licensed. Per-file or repository-level notices would need checking.

**Conclusion:** The supplied license file is consistent with MIT and includes copyright and required notice text. **SPDX identification is absent**.

#### `mod-playerbots/mod-playerbots/src/Util/ThreatHelpers.h`

- `src/Util/ThreatHelpers.h:1-5` identifies the file as part of the `mod-playerbots` module for AzerothCore.
- `src/Util/ThreatHelpers.h:2` refers readers to the `AUTHORS` file for copyright information.
- `src/Util/ThreatHelpers.h:3-4` states redistribution/modification under GNU GPL version 2 or, optionally, any later version.
- No copyright holder/year appears directly in the supplied header.
- No explicit SPDX identifier appears.
- The header is evidence of the intended license, but the full GPL text, repository `LICENSE`/`COPYING` file, and referenced `AUTHORS` file were not supplied.

**Conclusion:** The header indicates **GPL-2.0-or-later**, but complete license-text, copyright, and SPDX evidence is unavailable.

### 3. Dependency audit

No manifest or lockfile was supplied.

- `src/Util/ThreatHelpers.h:10` includes the C++ standard header `<string_view>`.
- `src/Util/ThreatHelpers.h:12-13` forward-declares `Player` and `Unit`; these are project interfaces rather than external dependencies based on this header alone.
- The header’s own project dependency on `mod-playerbots`/AzerothCore APIs is clear, but version compatibility cannot be established without build metadata and target commits.
- No evidence was supplied about transitive dependencies, exact dependency versions, source provenance, or vulnerability status.

**Conclusion:** **Dependency audit not demonstrated.**

### 4. Ports and negative tests

The supplied `ThreatHelpers.h` declares:

- `src/Util/ThreatHelpers.h:15-17`: `FindThreatTarget` is documented to:
  - search for a target by name,
  - consider only units that have the bot on their threat list,
  - ignore case, and
  - return null when the bot has no group.

The supplied data contains only a declaration, not the implementation, test code, build configuration, or repository history. Consequently, the following cannot be verified:

- Whether “find target” semantics exactly match the referenced value machinery.
- Whether case-insensitivity matches the source port’s locale and Unicode behavior.
- Whether group-absent behavior returns `nullptr` for every path.
- Whether empty names, invalid names, ambiguous names, vanished units, inaccessible units, out-of-range values, and entities outside threat mechanics are handled negatively.
- Whether behavior is identical across all target ports.
- Whether each port has dedicated positive and negative regression tests.
- Whether upstream tests were ported unchanged and whether expected failures are covered.

**Conclusion:** **Port equivalence and negative-test coverage are unverified.**

### 5. Compatibility gaps

1. **Missing snapshot identity:** Blob pins do not establish exact source revision, release, or compatibility baseline.
2. **Missing dependency/build data:** C++ standard level, compiler requirements, AzerothCore compatibility, module version, and transitive dependencies are unknown.
3. **Potential API drift:** The forward declarations at `src/Util/ThreatHelpers.h:12-13` may not match a different target branch’s class declarations or export/visibility conventions.
4. **Semantic ambiguity:** “Ignores case” does not specify locale, Unicode normalization, or ASCII-only behavior.
5. **Ownership/lifetime assumptions:** The declaration does not document whether returned `Unit*` ownership, lifetime, or thread safety is guaranteed.
6. **License metadata gap:** Neither artifact carries an explicit SPDX tag, and the playerbots copyright evidence is indirect.
7. **No reproducibility evidence:** No build metadata, test results, dependency locks, or deterministic release recipe was supplied.

### 6. Tests needed to support acceptance

- Exact commit/release pin for every upstream and ported repository.
- SPDX and copyright inventory for each modified file, with canonical license texts included where required.
- Dependency manifests and lockfiles, plus compatibility checks against pinned target branches.
- A port-by-port equivalence matrix covering:
  - exact matching names,
  - case variants,
  - group present/absent,
  - target absent from the bot’s threat list,
  - multiple candidate units,
  - empty or malformed names,
  - units removed or invalid during evaluation,
  - boundary/invalid numeric values where applicable.
- Regression tests copied or faithfully adapted from the source port, with provenance documented.
- Reproducible clean-build and test execution from pinned revisions.
- Verification that generated notices and attribution satisfy both MIT and GPL-2.0-or-later obligations.

### 7. Draft PR readiness

**Status: Not ready for an acceptance-compliant draft PR yet.**

A draft can accurately describe the supplied work, but it should not claim:

- an exact pinned repository revision,
- complete SPDX/copyright compliance,
- a completed dependency audit,
- complete port parity,
- complete negative-test coverage, or
- a complete audit.

The PR should include the two blob IDs as provenance, link the full containing commits/releases once identified, record license and dependency findings, and list the test matrix and unresolved compatibility risks.