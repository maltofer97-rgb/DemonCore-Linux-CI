-- Living World schema v1. Apply once to a dedicated character DB in maintenance.
-- All times are UTC Unix seconds. Do not reuse event IDs for changed cadence.
-- No external game effects are executed by this migration.
CREATE TABLE lw_event_schedule (
    event_id INT UNSIGNED NOT NULL PRIMARY KEY,
    first_at BIGINT UNSIGNED NOT NULL,
    interval_sec BIGINT UNSIGNED NOT NULL,
    catchup_sec BIGINT UNSIGNED NOT NULL,
    stage_count INT UNSIGNED NOT NULL DEFAULT 1,
    enabled TINYINT UNSIGNED NOT NULL DEFAULT 0,
    last_consumed BIGINT UNSIGNED NULL,
    CHECK (event_id > 0),
    CHECK (interval_sec > 0 AND catchup_sec < interval_sec),
    CHECK (enabled IN (0,1)),
    CHECK (stage_count BETWEEN 1 AND 64),
    CHECK (last_consumed IS NULL OR last_consumed >= first_at)
) ENGINE=InnoDB;

CREATE TABLE lw_event_outbox (
    event_id INT UNSIGNED NOT NULL,
    due_at BIGINT UNSIGNED NOT NULL,
    admitted_at BIGINT UNSIGNED NOT NULL,
    stage_count INT UNSIGNED NOT NULL DEFAULT 1,
    status ENUM('pending','materialized') NOT NULL DEFAULT 'pending',
    PRIMARY KEY(event_id,due_at),
    KEY lw_pending(status,due_at,event_id),
    FOREIGN KEY(event_id) REFERENCES lw_event_schedule(event_id)
) ENGINE=InnoDB;

CREATE TABLE lw_event_instance (
    event_id INT UNSIGNED NOT NULL,
    due_at BIGINT UNSIGNED NOT NULL,
    stage INT UNSIGNED NOT NULL DEFAULT 0,
    stage_count INT UNSIGNED NOT NULL DEFAULT 1,
    phase ENUM('pending','running','completed','failed') NOT NULL DEFAULT 'pending',
    revision BIGINT UNSIGNED NOT NULL DEFAULT 0,
    CHECK (stage_count BETWEEN 1 AND 64),
    CHECK (stage <= stage_count),
    CHECK ((phase='pending' AND stage=0 AND revision=0) OR (phase IN ('running','failed') AND stage>=1 AND revision>=1) OR (phase='completed' AND stage=stage_count AND revision>=1)),
    PRIMARY KEY(event_id,due_at),
    FOREIGN KEY(event_id,due_at) REFERENCES lw_event_outbox(event_id,due_at)
) ENGINE=InnoDB;

CREATE TABLE lw_invasion_stage_start (
    event_id INT UNSIGNED NOT NULL,
    due_at BIGINT UNSIGNED NOT NULL,
    stage INT UNSIGNED NOT NULL,
    revision BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY(event_id,due_at,stage),
    FOREIGN KEY(event_id,due_at) REFERENCES lw_event_instance(event_id,due_at)
) ENGINE=InnoDB;

DELIMITER //
CREATE TRIGGER lw_stage_start AFTER UPDATE ON lw_event_instance FOR EACH ROW
BEGIN
    IF NEW.phase='running' AND (OLD.phase='pending' OR NEW.stage<>OLD.stage) THEN
        INSERT INTO lw_invasion_stage_start(event_id,due_at,stage,revision)
          VALUES(NEW.event_id,NEW.due_at,NEW.stage,NEW.revision);
    END IF;
END//
CREATE PROCEDURE lw_admit_event(IN p_event INT UNSIGNED, IN p_now BIGINT UNSIGNED)
SQL SECURITY INVOKER
proc: BEGIN
    DECLARE v_first BIGINT UNSIGNED;
    DECLARE v_interval BIGINT UNSIGNED;
    DECLARE v_grace BIGINT UNSIGNED;
    DECLARE v_last BIGINT UNSIGNED;
    DECLARE v_due BIGINT UNSIGNED;
    DECLARE v_enabled TINYINT UNSIGNED;
    DECLARE v_count INT UNSIGNED;
    DECLARE v_found BOOL DEFAULT TRUE;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_found=FALSE;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    START TRANSACTION;
    SELECT first_at,interval_sec,catchup_sec,enabled,last_consumed,stage_count
      INTO v_first,v_interval,v_grace,v_enabled,v_last,v_count
      FROM lw_event_schedule WHERE event_id=p_event FOR UPDATE;
    IF NOT v_found OR p_now IS NULL OR v_enabled<>1 OR p_now<v_first THEN
        ROLLBACK;
        SELECT 'inactive' AS result;
        LEAVE proc;
    END IF;
    SET v_due=p_now-MOD(p_now-v_first,v_interval);
    IF v_last IS NOT NULL AND v_due<=v_last THEN
        ROLLBACK;
        SELECT 'duplicate' AS result;
        LEAVE proc;
    END IF;
    IF p_now-v_due>v_grace THEN
        UPDATE lw_event_schedule SET last_consumed=v_due WHERE event_id=p_event;
        COMMIT;
        SELECT 'expired' AS result;
        LEAVE proc;
    END IF;
    INSERT INTO lw_event_outbox(event_id,due_at,admitted_at,stage_count)
        VALUES(p_event,v_due,p_now,v_count);
    UPDATE lw_event_schedule SET last_consumed=v_due WHERE event_id=p_event;
    COMMIT;
    SELECT 'admitted' AS result;
END//

-- Durable materialization only, not exactly-once external NPC spawning.
-- Invoke outside any caller transaction, on an exclusive connection.
CREATE PROCEDURE lw_materialize_event(IN p_event INT UNSIGNED, IN p_due BIGINT UNSIGNED)
SQL SECURITY INVOKER
proc: BEGIN
    DECLARE v_status VARCHAR(16);
    DECLARE v_count INT UNSIGNED;
    DECLARE v_found BOOL DEFAULT TRUE;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_found=FALSE;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    START TRANSACTION;
    SELECT status,stage_count INTO v_status,v_count FROM lw_event_outbox
      WHERE event_id=p_event AND due_at=p_due FOR UPDATE;
    IF NOT v_found THEN
        ROLLBACK;
        SELECT 'missing' AS result;
        LEAVE proc;
    END IF;
    IF v_status='materialized' THEN
        ROLLBACK;
        SELECT 'duplicate' AS result;
        LEAVE proc;
    END IF;
    INSERT INTO lw_event_instance(event_id,due_at,stage_count) VALUES(p_event,p_due,v_count);
    UPDATE lw_event_outbox SET status='materialized'
      WHERE event_id=p_event AND due_at=p_due;
    COMMIT;
    SELECT 'materialized' AS result;
END//
DELIMITER ;
