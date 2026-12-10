"""Disposable Azshara rehearsal only: never emit or apply production migration SQL."""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT=pathlib.Path(__file__).resolve().parent
CORE="4cf91b4806e285ab14d3053de13282783addf01f"
SOURCE="sql/old/world/2026/demon_invasion_azshara_spawns.sql"
BLOB="71399be8605d10c9a9aaf13d3768f9d99443a36a"
COLUMNS="guid id map zoneId areaId spawnMask phaseMask PhaseId modelid equipment_id position_x position_y position_z orientation spawntimesecs spawndist currentwaypoint curhealth curmana MovementType npcflag npcflag2 unit_flags dynamicflags AiID MovementID MeleeID isActive skipClone personal_size isTeemingSpawn unit_flags3".split()
# This archive contains only decimal numeric values and an empty PhaseId.
NUMBER=r"-?\d+(?:\.\d+)?"

def archive_rows(raw, expected):
    digest=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if digest!=BLOB:
        raise ValueError("Unreviewed source blob")
    clean="\n".join(l for l in raw.decode("utf-8").splitlines() if not l.lstrip().startswith("--"))
    blocks=re.findall(r"INSERT INTO \x60creature\x60 \(([^;]+?)\) VALUES\s*(.*?);",clean,re.S)
    if len(blocks)!=4:raise ValueError("Unexpected archived insert blocks")
    rows={}
    for header,body in blocks:
        if [c.strip().strip(chr(96)) for c in header.split(",")]!=COLUMNS:
            raise ValueError("Unexpected archived columns")
        if not re.fullmatch(r"\s*\([^()]+\)(?:\s*,\s*\([^()]+\))*\s*",body):
            raise ValueError("Unexpected archived row grammar")
        for record in re.findall(r"\(([^()]*)\)",body):
            values=[v.strip() for v in record.split(",")]
            if len(values)!=len(COLUMNS) or any(
                (v!="''" if i==7 else not re.fullmatch(NUMBER,v))
                for i,v in enumerate(values)):
                raise ValueError("Unexpected archived literal")
            guid=int(values[0])
            if guid in rows:raise ValueError("Duplicate archive GUID")
            rows[guid]=values
    if set(rows)!=set(expected) or len(rows)!=54:raise ValueError("Unexpected archived identity set")
    for guid,v in rows.items():
        e=expected[guid]
        if [int(v[i]) for i in range(7)]!=[e[k] for k in ("guid","entry","map","zone","area","spawnMask","phaseMask")]:
            raise ValueError("Archived identity mismatch")
        if e["phaseId"]!="" or [float(v[i]) for i in range(10,14)]!=[e[k] for k in ("x","y","z","o")]:
            raise ValueError("Archived phase/position mismatch")
    return rows

def q(name):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*",name):raise ValueError("Invalid identifier")
    return chr(96)+name+chr(96)

def sql(body):
    # The only database target is the CI disposable service. This script
    # accepts no host, username, database or credentials from the caller.
    return subprocess.check_output(
        ["docker","exec","-i",os.environ["DB_CONTAINER"],"mysql","-uroot","-pfixture-only","--batch","--skip-column-names","world_fixture"],
        input=body+"\n",text=True,timeout=60)

def readonly(body):
    return sql("START TRANSACTION READ ONLY;\n"+body+"\nROLLBACK;")

def conflict_count(table,columns=COLUMNS):
    eq=" AND ".join("r."+q(c)+" <=> e."+q(c) for c in columns)
    return "SELECT COUNT(*) FROM "+q(table)+" r JOIN az_expected e ON r.guid=e.guid WHERE NOT ("+eq+")"

def insert_missing(table):
    # A session-local GUID snapshot avoids MySQL 1137 (reading the target
    # TEMPORARY table inside INSERT ... SELECT). No other session can mutate
    # these tables between snapshot and insertion.
    if table not in ("az_repair","az_conflict"):
        raise ValueError("Unexpected temporary target")
    cols=",".join(map(q,COLUMNS))
    selected=",".join("e."+q(c) for c in COLUMNS)
    return ("DROP TEMPORARY TABLE IF EXISTS az_seen;\n"
        "CREATE TEMPORARY TABLE az_seen AS SELECT guid FROM "+q(table)+";\n"
        "INSERT INTO "+q(table)+" ("+cols+") SELECT "+selected+
        " FROM az_expected e LEFT JOIN az_seen r ON r.guid=e.guid"
        " WHERE r.guid IS NULL AND @conflicts=0;")

def verify_result(data):
    result={}
    for line in data.splitlines():
        name,value=line.split("\t")
        if name in result:raise ValueError("Duplicate result")
        result[name]=int(value)
    required={"before":0,"first_insert":54,"after_first":54,"first_conflicts":0,
        "second_insert":0,"after_second":54,"second_conflicts":0,
        "synthetic_conflict":1,"conflict_insert":0,"conflict_rows":1,
        "unrelated_changed":0,"unrelated_count_changed":0}
    if result!=required:raise ValueError("Rehearsal did not meet exact gate: "+repr(result))
    return result

def main(core,out):
    if subprocess.check_output(["git","-C",str(core),"rev-parse","HEAD"],text=True).strip()!=CORE:
        raise ValueError("Wrong pinned core")
    manifest=json.loads((ROOT/"native_prepatch_spawns.json").read_text())
    if manifest["core_commit"]!=CORE:raise ValueError("Wrong manifest")
    expected={r["guid"]:r for r in manifest["rows"] if 900<=r["event"]<=903}
    rows=archive_rows((core/SOURCE).read_bytes(),expected)
    ids=",".join(map(str,sorted(rows)))
    entries=",".join(map(str,sorted({r["entry"] for r in expected.values()})))
    # Exact event ownership, including unexpected event links for selected GUIDs.
    links=readonly("SELECT eventEntry,guid FROM game_event_creature WHERE eventEntry BETWEEN 900 AND 903 OR guid IN ("+ids+") ORDER BY eventEntry,guid;")
    if sorted(tuple(map(int,l.split("\t"))) for l in links.splitlines())!=sorted((r["event"],r["guid"]) for r in expected.values()):
        raise ValueError("Unexpected event links")
    templates=readonly("SELECT entry FROM creature_template WHERE entry IN ("+entries+") ORDER BY entry;")
    if set(map(int,templates.splitlines()))!={r["entry"] for r in expected.values()}:
        raise ValueError("Missing templates")
    if readonly("SELECT eventEntry FROM game_event WHERE eventEntry BETWEEN 900 AND 903 ORDER BY eventEntry;").splitlines()!=["900","901","902","903"]:
        raise ValueError("Missing native event definitions")
    columns=[l.split("\t")[0] for l in readonly("SHOW COLUMNS FROM creature;").splitlines()]
    if not set(COLUMNS)<=set(columns):raise ValueError("Archive schema mismatch")
    original="SELECT * FROM creature WHERE guid BETWEEN 900200 AND 900399 ORDER BY guid;"
    before=readonly(original)
    if readonly("SELECT COUNT(*) FROM creature WHERE guid IN ("+ids+");").strip()!="0":
        raise ValueError("Baseline no longer has the expected orphan state")
    deps=readonly("SELECT TABLE_NAME,COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA='world_fixture' AND (LOWER(COLUMN_NAME) LIKE '%guid%' OR LOWER(COLUMN_NAME) IN ('entryorguid','sourceentry','linkedguid')) ORDER BY TABLE_NAME,COLUMN_NAME;")
    out.mkdir(exist_ok=True,parents=True)
    (out/"azshara-dependent-columns.tsv").write_text(deps)
    # The column list is an investigation aid, not exhaustive reference proof.
    values=",\n".join("("+",".join(rows[g])+")" for g in sorted(rows))
    cols=",".join(map(q,COLUMNS))
    all_eq=" AND ".join("a."+q(c)+" <=> b."+q(c) for c in columns)
    same_position=" AND ".join("c."+q(c)+" <=> e."+q(c) for c in ("id","map","zoneId","phaseMask","PhaseId","position_x","position_y","position_z"))
    commands=[
        "CREATE TEMPORARY TABLE az_expected LIKE creature;",
        "INSERT INTO az_expected ("+cols+") VALUES "+values+";",
        "CREATE TEMPORARY TABLE az_repair LIKE creature;",
        "INSERT INTO az_repair SELECT * FROM creature WHERE guid BETWEEN 900200 AND 900399;",
        "SELECT 'before',COUNT(*) FROM az_repair WHERE guid IN ("+ids+");",
        # Block candidate coordinate duplicates outside the expected GUID set.
        "SET @position_conflicts=(SELECT COUNT(*) FROM creature c JOIN az_expected e ON "+same_position+" WHERE c.guid<>e.guid AND c.guid NOT IN ("+ids+"));",
        "SET @conflicts=("+conflict_count("az_repair")+")+@position_conflicts;",
        insert_missing("az_repair"),
        "SELECT 'first_insert',ROW_COUNT();",
        "SELECT 'after_first',COUNT(*) FROM az_repair WHERE guid IN ("+ids+");",
        "SELECT 'first_conflicts',("+conflict_count("az_repair")+");",
        "SET @conflicts=("+conflict_count("az_repair")+")+@position_conflicts;",
        insert_missing("az_repair"),
        "SELECT 'second_insert',ROW_COUNT();",
        "SELECT 'after_second',COUNT(*) FROM az_repair WHERE guid IN ("+ids+");",
        "SELECT 'second_conflicts',("+conflict_count("az_repair")+");",
        "SELECT 'unrelated_changed',COUNT(*) FROM creature a LEFT JOIN az_repair b ON a.guid=b.guid WHERE a.guid BETWEEN 900200 AND 900399 AND a.guid NOT IN ("+ids+") AND (b.guid IS NULL OR NOT ("+all_eq+"));",
        "SELECT 'unrelated_count_changed',ABS((SELECT COUNT(*) FROM creature WHERE guid BETWEEN 900200 AND 900399 AND guid NOT IN ("+ids+"))-(SELECT COUNT(*) FROM az_repair WHERE guid NOT IN ("+ids+")));",
        # Synthetic same-GUID conflict: zero insertions across the whole batch.
        "CREATE TEMPORARY TABLE az_conflict LIKE creature;",
        "INSERT INTO az_conflict SELECT * FROM az_expected WHERE guid="+str(min(rows))+";",
        "UPDATE az_conflict SET map=1116;",
        "SET @conflicts=("+conflict_count("az_conflict")+");",
        "SELECT 'synthetic_conflict',@conflicts;",
        insert_missing("az_conflict"),
        "SELECT 'conflict_insert',ROW_COUNT();",
        "SELECT 'conflict_rows',COUNT(*) FROM az_conflict;",
    ]
    data=sql("\n".join(commands))
    if readonly(original)!=before:
        raise ValueError("Persistent creature range changed")
    if readonly("SELECT eventEntry,guid FROM game_event_creature WHERE eventEntry BETWEEN 900 AND 903 OR guid IN ("+ids+") ORDER BY eventEntry,guid;")!=links:
        raise ValueError("Persistent event links changed")
    result=verify_result(data)
    report={"scope":"session temporary tables only; pinned public baseline, not updated realm; no deployment authorization",
        "source_blob":BLOB,"original_event_counts":[20,3,30,1],"result":result,
        "remaining_gates":["full updated database","all dependent reference semantics","26972 client map/phase validation","native event start/stop and restart test","independent Sentinel review"]}
    (out/"azshara-rehearsal.json").write_text(json.dumps(report,indent=2))
    print("AZSHARA REHEARSAL",json.dumps(report,sort_keys=True),flush=True)

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
