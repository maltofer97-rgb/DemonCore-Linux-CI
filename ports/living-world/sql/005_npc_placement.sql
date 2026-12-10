-- Apply after 004, with Living World disabled. No production placements seeded.
-- An explicit row must be reviewed by a realm operator for each logical NPC.
CREATE TABLE lw_npc_placement (
    npc_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    x DOUBLE NOT NULL, y DOUBLE NOT NULL, z DOUBLE NOT NULL, o DOUBLE NOT NULL,
    FOREIGN KEY(npc_id) REFERENCES lw_invasion_npc(npc_id),
    CHECK(x BETWEEN -17000 AND 17000 AND y BETWEEN -17000 AND 17000
      AND z BETWEEN -2000 AND 10000 AND o>=0 AND o<6.283186)
) ENGINE=InnoDB;
DELIMITER //
CREATE TRIGGER lw_placement_immutable_update BEFORE UPDATE ON lw_npc_placement FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Living World placement is immutable';
END//
CREATE TRIGGER lw_placement_immutable_delete BEFORE DELETE ON lw_npc_placement FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Living World placement is immutable';
END//
CREATE TRIGGER lw_npc_claim_guard BEFORE UPDATE ON lw_invasion_npc FOR EACH ROW
BEGIN
    IF NEW.desired<>OLD.desired AND EXISTS(SELECT 1 FROM lw_npc_world_attempt a
        WHERE a.npc_id=OLD.npc_id AND a.state='claimed') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Unresolved NPC spawn claim';
    END IF;
    IF NOT (NEW.attempt_id <=> OLD.attempt_id) AND (NEW.attempt_id IS NULL OR NOT EXISTS(
        SELECT 1 FROM lw_npc_world_attempt a JOIN lw_npc_owner o ON o.epoch=a.epoch
        WHERE o.singleton=1 AND o.state='active' AND a.npc_id=OLD.npc_id
          AND a.attempt_id=NEW.attempt_id AND a.state='claimed')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='NPC attempt must have a durable active owner';
    END IF;
    IF NEW.npc_id<>OLD.npc_id OR NEW.event_id<>OLD.event_id OR NEW.due_at<>OLD.due_at
      OR NEW.stage<>OLD.stage OR NEW.slot<>OLD.slot OR NEW.stage_revision<>OLD.stage_revision
      OR NEW.creature_entry<>OLD.creature_entry OR NEW.map_id<>OLD.map_id
      OR (OLD.desired='retired' AND NEW.desired<>'retired') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='NPC identity and retirement are immutable';
    END IF;
END//
DELIMITER ;
