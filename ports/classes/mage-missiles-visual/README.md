# Arcane Missiles visual state — Legion 26972

Pinned source 4cf91b4806e285ab14d3053de13282783addf01f, blob 7e3cd9086c91dbd3ec6eeecf4d34064bffc6d887. The charge aura script selects one of three visual auras but only removes the previous ascending visual. Reconcile visual state on each apply/reapply, leaving the desired visual cast and charge consumption unchanged. The core stack reapply path was inspected in SpellAuras.cpp and SpellAuraEffects.cpp. The fixture evaluates exact original and revised handlers in isolation, not a live client. The candidate does not change combat values, charges, power, cooldowns or talents.

Review requirements: independent Sentinel review of the visual spell identities and reapply semantics; verify client 26972 data and native compilation; player/bot runtime observation. No active manifest change or merge.

Additional sampled review: DK Death Strike and Inexorable Assault, DH Glide and Soul Cleave, paladin aura lifecycle, priest healing target handling, rogue Roll the Bones and warrior Shield Block. No additional patch where runtime or exact build evidence is insufficient. Incanter's Flow endpoint pauses and Loaded Dice probabilities are retained; historical references https://github.com/simulationcraft/simc/wiki/Mages and https://www.wowhead.com/ptr/spell=193316/roll-the-bones support those mechanics but do not validate the full build.
