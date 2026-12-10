-- Apply after 002, before enabling any NPC world effects.
-- Monotonic tombstones, including on terminal transition. Never recycle attempts.
DELIMITER //
CREATE TRIGGER lw_npc_stage_retire AFTER UPDATE ON lw_event_instance FOR EACH ROW
BEGIN
    IF OLD.phase='running' AND (NEW.phase<>'running' OR NEW.stage<>OLD.stage) THEN
        UPDATE lw_invasion_npc SET desired='retired'
        WHERE event_id=OLD.event_id AND due_at=OLD.due_at AND stage=OLD.stage
          AND stage_revision=OLD.revision AND desired='present';
    END IF;
END//
DELIMITER ;
-- Catch up any historical rows created before migration 003.
UPDATE lw_invasion_npc n JOIN lw_event_instance i ON i.event_id=n.event_id AND i.due_at=n.due_at
SET n.desired='retired'
WHERE n.desired='present' AND (i.phase<>'running' OR i.stage<>n.stage OR i.revision<>n.stage_revision);
