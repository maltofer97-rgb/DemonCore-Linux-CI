# Donor license review (partial)
Inspected files on 2026-12-09. Blob IDs identify the inspected text, not a complete release or file-by-file clearance.

| Repository | Evidence | Decision |
|---|---|---|
| DemonCore-Legion/DemonCore | LICENSE f288702d2fa16d3cdf0035b15a9fcbc552cd88e7 at pinned core | GPLv3 text |
| Hisha/mod-living-world | LICENSE 7e29268092e49279dc423dd1f5122690be4d8cf7 | MIT; preserve copyright and license |
| mod-playerbots/mod-playerbots | src/Util/ThreatHelpers.h 432aba9e0cbd3448734ad280fa81b9167deedb99 | GPLv2-or-later in this header only; check implementation separately |
| electrobutterfly/mod-playerbots-auctioneer | LICENSE d159169d1050894d3ea3b98e1c965c4058208fe1 | GPLv2 text; per-file grants unresolved |
| felworld/azerothcore | LICENSE ecbc0593737be657aef92e3adcf3bcbd6fdb812e | GPLv2 text; per-file grants unresolved |
| ZhengPeiRu21/mod-individual-progression | LICENSE 9031171d1c58e3493fb78c7542fe4893df90db23 | MIT; progression IDs require Legion adaptation |
| vrzgames/mod-playerbots-city-life | LICENSE 099fe18bc93dbddc1c43030e7e86ac1d71199fa6 | Explicit GPLv2-or-later; verify file scope |
| AldebaraanMKII/mod-playerbots-characters | LICENSE c32dd18f5b77dbc4bcab87542532df86d24dbe0f | Unlicense text; review dependencies |
| jrad7/mod-dungeon-clear | LICENSE 5ddcbdf0ebead8cfc8c44b80928ea5c87c07a771 | AGPL family; confirm version and network obligations; no copy until reviewed |
| Humanlike Playerbots, BotLife Pandaria, AH Bot Plus, AshamaneCore | LICENSE path not found | Unresolved, not a finding of no license |

No donor SQL, client assets or expansion-specific content copied. Before each further port: pin revision, inspect target files and dependencies, retain notices, verify Legion APIs and regression tests. No blanket permission to merge.
