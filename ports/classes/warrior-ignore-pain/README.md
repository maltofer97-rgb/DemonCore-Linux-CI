# Ignore Pain — Legion 26972

Protection warrior 190456. Legion descriptions explicitly limit absorption to 90% per hit: https://www.wowhead.com/ru/guide/classes/legion/warrior and https://legion.wow-freakz.com/spells.php?name=ignore-pain&spell=190456 . Patch history confirms the later BFA change to 50%: https://warcraft.wiki.gg/wiki/Ignore_Pain .

Pinned Unit.cpp initializes currentAbsorb from the remaining aura capacity, clamps it only to incoming damage after the hook, then depletes the aura. The original callback compares capacity against full damage; at 950 capacity and 1000 damage it absorbs 950 rather than 900. Apply min(remaining capacity, data-driven percentage of damage), retaining native CalculatePct rounding, capacity calculation, rage, talents, artifact, tier bonuses and core clamp. No hardcoded gameplay percentage in the patch.

Exact native callback C++17 UBSan fixture uses simplified damage and aura mocks; asserts the pinned core handoff/clamp anchors, reproduces the original defect, checks 22321 damage/pool pairs, sequential depletion, alternate percentages and rollback. Not a full TU or live game test. Sentinel must independently verify exact 26972 binding, percentage and coefficient, core rounding, native compile and player/bot combat. No activation or merge.

Other six-spec audit: Warrior Ravager is already in Draft #66; Intervene/Meat Cleaver child target propagation, Execute power/refund and Fury effects remain held for data/runtime proof. DK Blood Mirror selection, T21 Unholy duplicate proc, Frost Glacial Advance, Tombstone, Death Strike, Inexorable Assault, Necrotic Strike, artifact and PvP handlers sampled; no unsupported changes. Source inventory is not exhaustive runtime/DB2 validation.
