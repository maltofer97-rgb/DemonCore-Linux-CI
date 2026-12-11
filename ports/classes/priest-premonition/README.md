# Premonition — Atonement ownership (Legion 26972)

Premonition 209780/209885 must extend the caster's own Atonements and use their count for self-damage, not another priest's. Historical tooltip: https://ptr.wowdb.com/spells/209780-premonition ; historical talent context: https://warcraft.wiki.gg/wiki/Premonition_(priest_PvP_talent) .

The original native loop uses GetAura(194384) without owner and counts even unresolved or missing auras. Unit::GetAuraApplication treats empty caster GUID as wildcard. Require caster GUID and increment count only on successful own-aura extension. Preserve existing spell 194384, effect mask, duration, damage coefficient, target selection and trigger. No Trinity variant changes: 214206 applicability and interaction require exact build evidence. Native binding, actual target list generation and live multi-priest/Trinity runtime still require verification.

Exact source regression compiles original and revised loop plus actual native GetAura/GetAuraApplication with mocks. It reproduces foreign-first selection and checks 16 combinations. Not a complete native TU or live game test. Independent Sentinel review mandatory; no activation, no merge.

Other examined candidates: warrior Meat Cleaver tooltip confirms extra-target partial damage, but triggered target propagation needs proof; paladin Devotion Aura division and mastery are correct in principle (7.3.5 guide https://en.guiaswow.com/game-guide/holy-paladin-7-3-5.html ), actual unresolved GUID membership needs verification; DK Pestilent Pustules threshold 8 matches 7.3.5 ( https://en.guiaswow.com/game-guide/unholy-death-knight-7-3-5.html ), existing wound burst callers inspected, no confirmed mismatch yet.
