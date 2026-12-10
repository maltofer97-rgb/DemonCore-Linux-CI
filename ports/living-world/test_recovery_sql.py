"""Runs after test_sql.py in the same disposable CI database."""
import concurrent.futures
import os
import pathlib
import subprocess
import time
container=os.environ["DB_CONTAINER"]
def run(args,**kwargs):
    return subprocess.run(args,text=True,capture_output=True,timeout=45,check=True,**kwargs).stdout.strip()
def query(sql):
    return run(["docker","exec","-i",container,"mariadb","-uroot","-pci-fixture-only","--batch","--skip-column-names","livingworld"],input=sql)
def eq(sql,expected):
    result=query(sql)
    assert result==str(expected),(sql,result,expected)
def native(*args):
    s=run([os.environ["RECOVERY_EMITTER"],*map(str,args)])
    return query("START TRANSACTION;\n"+s+"\nCOMMIT;")
def race(*args):
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda _:native(*args),range(6)))
query(pathlib.Path(__file__).with_name("sql").joinpath("002_invasion_recovery.sql").read_text())
query(pathlib.Path(__file__).with_name("sql").joinpath("003_stage_retirement.sql").read_text())
# Running event 6 at stage 1 revision 1 was created by the existing SQL suite.
eq("SELECT CONCAT(phase,':',stage,':',revision) FROM lw_event_instance WHERE event_id=6;","running:1:1")
race("reserve",6,200,1,1,1,100,0)
eq("SELECT COUNT(*) FROM lw_invasion_npc;",1)
npc=query("SELECT npc_id FROM lw_invasion_npc WHERE event_id=6 AND slot=1;")
assert int(npc)>0
native("reserve",6,200,1,1,1,999,1)
eq("SELECT CONCAT(npc_id,':',creature_entry,':',map_id) FROM lw_invasion_npc;",npc+":100:0")
native("reserve",6,200,1,2,2,101,0)
native("reserve",4,200,3,4,1,101,0)
eq("SELECT COUNT(*) FROM lw_invasion_npc;",1)
run(["docker","restart",container])
for _ in range(45):
    p=subprocess.run(["docker","exec",container,"healthcheck.sh","--connect","--innodb_initialized"],capture_output=True,timeout=10)
    if p.returncode==0:break
    time.sleep(1)
else:raise AssertionError("Database not ready after restart")
race("reserve",6,200,1,1,1,100,0)
eq("SELECT npc_id FROM lw_invasion_npc;",npc)
snapshot=run([os.environ["RECOVERY_EMITTER"],"snapshot"])
assert query(snapshot).split("\t")==["6","200","1","1","2","1",npc,"1","100","0","present","1","NULL"]
native("claim",6,200,1,2,npc,999)
eq("SELECT attempt_id IS NULL FROM lw_invasion_npc;",1)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    list(pool.map(lambda token:native("claim",6,200,1,1,npc,token),range(1000,1006)))
token=query("SELECT attempt_id FROM lw_invasion_npc;")
assert int(token) in range(1000,1006)
run(["docker","restart",container])
for _ in range(45):
    p=subprocess.run(["docker","exec",container,"healthcheck.sh","--connect","--innodb_initialized"],capture_output=True,timeout=10)
    if p.returncode==0:break
    time.sleep(1)
else:raise AssertionError("Database not ready after claim")
race("claim",6,200,1,1,npc,9000)
eq("SELECT attempt_id FROM lw_invasion_npc;",token)
assert query(snapshot).split("\t")[-1]==token
native("retire",6,200,1,2,npc)
eq("SELECT desired FROM lw_invasion_npc;","present")
race("retire",6,200,1,1,npc)
race("reserve",6,200,1,1,1,100,0)
eq("SELECT CONCAT(npc_id,':',desired) FROM lw_invasion_npc;",npc+":retired")
# A still-present NPC from the old stage must be retired by the advance itself.
race("reserve",6,200,1,1,2,101,0)
old2=query("SELECT npc_id FROM lw_invasion_npc WHERE stage=1 AND slot=2;")
native("claim",6,200,1,1,old2,3000)
# Advance through existing exact native statement generator. Old stage rows stay durable.
s=run([os.environ["SQL_EMITTER"],"advance","6","200","1","1"])
query("START TRANSACTION;\n"+s+"\nCOMMIT;")
native("reserve",6,200,1,1,3,100,0)
eq("SELECT COUNT(*) FROM lw_invasion_npc;",2)
eq("SELECT CONCAT(desired,\':\',attempt_id) FROM lw_invasion_npc WHERE npc_id="+old2+";","retired:3000")
race("reserve",6,200,2,2,1,100,0)
eq("SELECT COUNT(*) FROM lw_invasion_npc;",3)
new=query("SELECT npc_id FROM lw_invasion_npc WHERE stage=2;")
assert new!=npc
assert query(snapshot).split("\t")==["6","200","2","2","2","2",new,"1","100","0","present","2","NULL"]
# Terminal transition retires all current-stage rows atomically, retaining attempts.
native("claim",6,200,2,2,new,2000)
query("CREATE TRIGGER lw_test_retire BEFORE UPDATE ON lw_invasion_npc FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='test rollback';")
s=run([os.environ["SQL_EMITTER"],"advance","6","200","2","2"])
try:
    query("START TRANSACTION;\n"+s+"\nCOMMIT;")
except subprocess.CalledProcessError:pass
else:raise AssertionError("Expected injected rollback")
eq("SELECT CONCAT(phase,':',stage,':',revision) FROM lw_event_instance WHERE event_id=6;","running:2:2")
eq("SELECT desired FROM lw_invasion_npc WHERE npc_id="+new+";","present")
query("DROP TRIGGER lw_test_retire;")
query("START TRANSACTION;\n"+s+"\nCOMMIT;")
eq("SELECT CONCAT(phase,':',stage,':',revision) FROM lw_event_instance WHERE event_id=6;","completed:2:3")
eq("SELECT CONCAT(desired,':',attempt_id) FROM lw_invasion_npc WHERE npc_id="+new+";","retired:2000")
eq("SELECT COUNT(*) FROM lw_invasion_npc;",3)
print("PASS persistent logical NPC identity, retirement, stale revision, concurrent reserve, DB restart")
print("PASS atomic terminal retirement and rollback")
