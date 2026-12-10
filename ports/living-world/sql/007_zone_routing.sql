-- Apply 001–007 with world effects disabled and all owners released.
-- Existing zonal placements default to zero and remain ineligible until reviewed.
ALTER TABLE lw_npc_placement ADD COLUMN zone_id INT UNSIGNED NOT NULL DEFAULT 0;
ALTER TABLE lw_npc_world_attempt ADD COLUMN zone_id INT UNSIGNED NOT NULL DEFAULT 0;
ALTER TABLE lw_npc_death ADD COLUMN zone_id INT UNSIGNED NOT NULL DEFAULT 0;
-- Existing placement rows are immutable. To migrate a rejected legacy zonal
-- placement use an independently reviewed new logical NPC slot; never rewrite
-- a historical identity or attempt.
