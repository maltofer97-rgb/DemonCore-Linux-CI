# Reverse Magic — Legion 26972

Native PvP talent 205604. Blizzard's February 14, 2018 Legion hotfix explicitly specifies magic-dispellable effects on nearby friendly targets: https://news.blizzard.com/en-gb/article/21365424/hotfixes-june-26 . Historical Legion 7.1.5 description agrees: https://www.wowhead.com/news/7-1-5-ptr-compilation-of-all-class-changes-from-all-builds-258472?page=4 .

The pinned handler includes DISPEL_POISON. Unit::GetDispellableAuraList selects matching type masks; SpellInfo::GetDispelMask maps each dispel category to its bit. Therefore poison-only auras are admitted when they must not be. Remove only the poison bit. Do not alter the reflection implementation, selection radius, aura amounts, duration, stacks, target binding or dispel backlash. Native selection preserves the existing generic DISPEL_ALL behavior. Exact-source mock fixture compiles the original/revised mask declaration and actual native selection and mask functions with pinned enum, checks 768 cases, verifies source blob and rollback. This does not constitute a native TU or live game test.

Sentinel must independently verify official hotfix applicability, exact head, source identities, regression, actual client 26972 DB2/SQL binding, native compile and player/bot live dispels. No active manifest change or merge.

Other examined candidates remain held: Warrior Meat Cleaver primary-target semantics, Paladin Devotion Aura membership and empty list behavior, Priest Atonement and legacy shield binding, DK Pestilent Pustules burst hook and Shattering Strikes, DH First Blood target ordering. No unsupported changes.
