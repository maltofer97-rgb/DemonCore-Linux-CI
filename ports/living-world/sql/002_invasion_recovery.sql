-- Apply after 001 in maintenance, with LivingWorld disabled.
-- The numeric ID is a logical identity, NOT a Legion ObjectGuid.
-- Retain rows permanently; never recycle IDs or reset AUTO_INCREMENT.
CREATE TABLE lw_invasion_npc (
    npc_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    event_id INT UNSIGNED NOT NULL,
    due_at BIGINT UNSIGNED NOT NULL,
    stage INT UNSIGNED NOT NULL,
    slot INT UNSIGNED NOT NULL,
    stage_revision BIGINT UNSIGNED NOT NULL,
    creature_entry INT UNSIGNED NOT NULL,
    map_id INT UNSIGNED NOT NULL,
    attempt_id BIGINT UNSIGNED NULL,
    desired ENUM('present','retired') NOT NULL DEFAULT 'present',
    UNIQUE KEY lw_npc_occurrence(event_id,due_at,stage,slot),
    FOREIGN KEY(event_id,due_at,stage) REFERENCES lw_invasion_stage_start(event_id,due_at,stage),
    CHECK (stage BETWEEN 1 AND 64),
    CHECK (slot BETWEEN 1 AND 128),
    CHECK (stage_revision>0 AND creature_entry>0),
    CHECK (attempt_id IS NULL OR attempt_id>0)
) ENGINE=InnoDB;
