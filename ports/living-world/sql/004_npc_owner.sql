-- Maintenance migration after 003. One owner per character DB.
-- No wall-clock takeover. An ambiguous owner remains active/draining.
CREATE TABLE lw_npc_owner_epoch (
    epoch BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    owner_token BIGINT UNSIGNED NOT NULL UNIQUE,
    state ENUM('active','draining','released') NOT NULL,
    CHECK(epoch>0 AND owner_token>0)
) ENGINE=InnoDB;
CREATE TABLE lw_npc_owner (
    singleton TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    epoch BIGINT UNSIGNED NOT NULL DEFAULT 0,
    state ENUM('active','draining','released') NOT NULL DEFAULT 'released',
    CHECK(singleton=1)
) ENGINE=InnoDB;
INSERT INTO lw_npc_owner(singleton) VALUES(1);
CREATE TABLE lw_npc_world_attempt (
    npc_id BIGINT UNSIGNED NOT NULL,
    epoch BIGINT UNSIGNED NOT NULL,
    attempt_id BIGINT UNSIGNED NOT NULL UNIQUE,
    state ENUM('claimed','live','removing','removed') NOT NULL DEFAULT 'claimed',
    disposition ENUM('none','drain','retire') NOT NULL DEFAULT 'none',
    guid_hi BIGINT UNSIGNED NULL,
    guid_lo BIGINT UNSIGNED NULL,
    PRIMARY KEY(npc_id,epoch),
    FOREIGN KEY(npc_id) REFERENCES lw_invasion_npc(npc_id),
    FOREIGN KEY(epoch) REFERENCES lw_npc_owner_epoch(epoch),
    CHECK(attempt_id>0),
    CHECK((state='claimed' AND guid_hi IS NULL AND guid_lo IS NULL AND disposition='none') OR
      (state='live' AND guid_hi IS NOT NULL AND guid_lo IS NOT NULL AND (guid_hi>0 OR guid_lo>0) AND disposition='none') OR
      (state IN ('removing','removed') AND guid_hi IS NOT NULL AND guid_lo IS NOT NULL AND (guid_hi>0 OR guid_lo>0) AND disposition<>'none'))
) ENGINE=InnoDB;

-- A committed spawn intent pins the running stage until its result is known.
-- Crash with an unresolved claim deliberately blocks progress, not just re-spawn.
DELIMITER //
CREATE TRIGGER lw_claim_stage_fence BEFORE UPDATE ON lw_event_instance FOR EACH ROW
BEGIN
    IF (NEW.revision<>OLD.revision OR NEW.stage<>OLD.stage OR NEW.phase<>OLD.phase)
      AND EXISTS(SELECT 1 FROM lw_npc_world_attempt a JOIN lw_invasion_npc n ON n.npc_id=a.npc_id
        WHERE n.event_id=OLD.event_id AND n.due_at=OLD.due_at AND a.state='claimed') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Unresolved Living World spawn claim';
    END IF;
END//
DELIMITER ;
