-- Run only on a disposable imported world schema or a read-only replica.
-- Output is candidate evidence, not an authorization to spawn.
START TRANSACTION READ ONLY;
SELECT 'native assault and invasion quest definitions' AS section;
SELECT q.ID,q.QuestSortID,q.QuestInfoID,q.LogTitle,u.EventID,u.AreaID,u.Timer,u.VariableID,u.Value,u.VariableID1,u.Value1
FROM quest_template q LEFT JOIN world_quest_update u ON q.ID=u.QuestID
WHERE q.QuestInfoID IN (139,142,146,149,150) OR q.ID IN (46199,46182,46110,45856)
ORDER BY q.QuestInfoID,q.QuestSortID,q.ID,u.EventID,u.VariableID;
SELECT 'native world quest rotation' AS section;
SELECT QuestInfoID,ZoneID,PrimaryID,`Min`,`Max`,AllMax,Chance
FROM world_quest_template WHERE QuestInfoID IN (139,142,146,149,150)
ORDER BY QuestInfoID,ZoneID,PrimaryID;
SELECT 'native game events and event-owned spawns' AS section;
SELECT e.eventEntry,e.description,e.world_event,c.guid,c.id,c.map,c.zoneId,c.areaId,c.spawnMask,c.phaseMask,c.PhaseId,
       c.position_x,c.position_y,c.position_z,c.orientation
FROM game_event e LEFT JOIN game_event_creature ec ON ABS(ec.eventEntry)=e.eventEntry
LEFT JOIN creature c ON c.guid=ec.guid
WHERE e.eventEntry BETWEEN 900 AND 923 OR e.eventEntry IN (
 SELECT u.EventID FROM world_quest_update u JOIN quest_template q ON q.ID=u.QuestID
 WHERE q.QuestInfoID IN (139,142,146,149,150) AND u.EventID>0)
ORDER BY e.eventEntry,c.guid;
SELECT 'native monster objective and scenario spawn inventory' AS section;
SELECT DISTINCT c.guid,c.id,c.map,c.zoneId,c.areaId,c.spawnMask,c.phaseMask,c.PhaseId,
       c.position_x,c.position_y,c.position_z,c.orientation
FROM creature c
WHERE c.map IN (1704,1705,1706,1707)
 OR c.id BETWEEN 900001 AND 900099
 OR (c.map IN (1220,1669) AND c.id IN (
 SELECT o.ObjectID FROM quest_objectives o JOIN quest_template q ON q.ID=o.QuestID
 WHERE o.Type=0 AND q.QuestInfoID IN (139,142,146,149,150)))
ORDER BY c.map,c.zoneId,c.guid;
SELECT 'native objectives' AS section;
SELECT o.QuestID,o.ID,o.Type,o.ObjectID,o.Amount,o.TaskStep
FROM quest_objectives o JOIN quest_template q ON q.ID=o.QuestID
WHERE q.QuestInfoID IN (139,142,146,149,150) OR q.ID IN (46199,46182,46110,45856)
ORDER BY o.QuestID,o.ID;
SELECT 'native phase definitions and conditions (all phases in affected quest zones)' AS section;
SELECT p.zoneId,p.entry,p.phasemask,p.phaseId,p.PreloadMapID,p.VisibleMapID,p.flags,p.UiWorldMapAreaID
FROM phase_definitions p
WHERE p.zoneId IN (SELECT DISTINCT QuestSortID FROM quest_template WHERE QuestInfoID IN (139,142,146,149,150))
ORDER BY p.zoneId,p.entry;
SELECT c.SourceTypeOrReferenceId,c.SourceGroup,c.SourceEntry,c.SourceId,c.ElseGroup,c.ConditionTypeOrReference,
       c.ConditionTarget,c.ConditionValue1,c.ConditionValue2,c.ConditionValue3,c.NegativeCondition
FROM conditions c
WHERE c.SourceTypeOrReferenceId=23 AND c.SourceGroup IN (
 SELECT DISTINCT QuestSortID FROM quest_template WHERE QuestInfoID IN (139,142,146,149,150))
ORDER BY c.SourceGroup,c.SourceEntry,c.ElseGroup,c.ConditionTypeOrReference;
ROLLBACK;
