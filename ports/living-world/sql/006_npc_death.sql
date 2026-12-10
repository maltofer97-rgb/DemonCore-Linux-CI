-- Apply after 005 while disabled. No rewards or loot are issued by this journal.
CREATE TABLE lw_npc_death (
    npc_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    epoch BIGINT UNSIGNED NOT NULL,
    attempt_id BIGINT UNSIGNED NOT NULL UNIQUE,
    guid_hi BIGINT UNSIGNED NOT NULL,
    guid_lo BIGINT UNSIGNED NOT NULL,
    map_id INT UNSIGNED NOT NULL,
    recorded_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    FOREIGN KEY(npc_id,epoch) REFERENCES lw_npc_world_attempt(npc_id,epoch),
    CHECK(attempt_id>0 AND (guid_hi>0 OR guid_lo>0))
) ENGINE=InnoDB;
DELIMITER //
CREATE TRIGGER lw_death_immutable_update BEFORE UPDATE ON lw_npc_death FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Living World death journal is immutable';
END//
CREATE TRIGGER lw_death_immutable_delete BEFORE DELETE ON lw_npc_death FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Living World death journal is immutable';
END//
DELIMITER ;
