"""After recovery SQL suite; disposable DB only."""
import concurrent.futures
import os
import pathlib
import subprocess
import time
container=os.environ["DB_CONTAINER"]
def run(args,**kw):
    return subprocess.run(args,text=True,capture_output=True,timeout=60,check=True,**kw).stdout.strip()
def query(sql):
    return run(["docker","exec","-i",container,"mariadb","-uroot","-pci-fixture-only","--batch","--skip-column-names","livingworld"],input=sql)
def eq(sql,expected):
    actual=query(sql)
    assert actual==str(expected),(sql,actual,expected)
def native(env,*args):
    return query("START TRANSACTION;\n"+run([os.environ[env],*map(str,args)])+"\nCOMMIT;")
def own(*args):return native("OWNER_EMITTER",*args)
def stage(*args):return native("SQL_EMITTER",*args)
def npc(*args):return native("RECOVERY_EMITTER",*args)
query(pathlib.Path(__file__).with_name("sql").joinpath("004_npc_owner.sql").read_text())
query("INSERT INTO lw_event_schedule(event_id,first_at,interval_sec,catchup_sec,enabled,stage_count) VALUES(7,300,10,2,1,2);")
stage("admit",7,300);stage("materialize",7,300);stage("start",7,300,0,0)
for slot in (1,2,3):npc("reserve",7,300,1,1,slot,100,0)
ids=query("SELECT npc_id FROM lw_invasion_npc WHERE event_id=7 ORDER BY slot;").splitlines()
a,b,legacy=map(int,ids)
npc("claim",7,300,1,1,legacy,999)
query(pathlib.Path(__file__).with_name("sql").joinpath("005_npc_placement.sql").read_text())
query(pathlib.Path(__file__).with_name("sql").joinpath("006_npc_death.sql").read_text())
query(pathlib.Path(__file__).with_name("sql").joinpath("007_zone_routing.sql").read_text())
query("INSERT INTO lw_npc_placement(npc_id,x,y,z,o) VALUES("+str(a)+",1,2,3,0),("+str(legacy)+",1,2,3,0);")
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    list(pool.map(lambda t:own("acquire",0,t),range(10,16)))
token=int(query("SELECT owner_token FROM lw_npc_owner_epoch WHERE epoch=1;"))
eq("SELECT COUNT(*) FROM lw_npc_owner_epoch;",1)
def act(op,id,attempt,epoch=1,t=token,hi=123,lo=456):
    return own(op,epoch,t,id,attempt,7,300,1,1,100,0,hi,lo)
eq("SELECT COUNT(*) FROM lw_npc_owner WHERE state=\'active\';",1)
assert own("read-owner",1,token).split("\t")==["1","active",str(token),"active"]
assert own("select-spawn",1,token).split("\t")[0]==str(a)
act("claim",b,1000) # no reviewed placement
act("claim",a,1000,t=9999)
eq("SELECT COUNT(*) FROM lw_npc_world_attempt;",0)
act("claim",legacy,1001)
eq("SELECT COUNT(*) FROM lw_npc_world_attempt;",0)
act("claim",a,1002);act("claim",a,1003)
assert act("read-attempt",a,1002).split("\t")==["claimed","none","NULL","NULL"]
try:npc("retire",7,300,1,1,a)
except subprocess.CalledProcessError:pass
else:raise AssertionError("Unresolved claim must prevent NPC retirement")
try:query("UPDATE lw_npc_placement SET x=9 WHERE npc_id="+str(a))
except subprocess.CalledProcessError:pass
else:raise AssertionError("Placement must be immutable")
try:stage("advance",7,300,1,1)
except subprocess.CalledProcessError:pass
else:raise AssertionError("Unresolved claim must pin stage")
eq("SELECT CONCAT(stage,\':\',revision) FROM lw_event_instance WHERE event_id=7;","1:1")
eq("SELECT COUNT(*) FROM lw_npc_world_attempt;",1)
eq("SELECT attempt_id FROM lw_invasion_npc WHERE npc_id="+str(a),1002)
own("acquire",1,50);own("release",1,token)
eq("SELECT CONCAT(epoch,':',state) FROM lw_npc_owner;","1:active")
act("bind",a,1002)
assert act("read-attempt",a,1002).split("\t")==["live","none","123","456"]
query("INSERT INTO lw_npc_placement(npc_id,x,y,z,o) VALUES("+str(b)+",1,2,3,0);")
act("claim",b,1004);act("bind",b,1004,hi=124)
act("death",b,1004,hi=123) # wrong full GUID
eq("SELECT COUNT(*) FROM lw_npc_death;",0)
query("CREATE TRIGGER lw_test_death BEFORE UPDATE ON lw_invasion_npc FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='test rollback';")
try:act("death",b,1004,hi=124)
except subprocess.CalledProcessError:pass
else:raise AssertionError("Death transaction must fail")
eq("SELECT COUNT(*) FROM lw_npc_death;",0)
query("DROP TRIGGER lw_test_death;")
act("death",b,1004,hi=124);act("death",b,1004,hi=124)
eq("SELECT COUNT(*) FROM lw_npc_death;",1)
assert act("read-death",b,1004,hi=124)==str(b)
eq("SELECT desired FROM lw_invasion_npc WHERE npc_id="+str(b),"retired")
assert own("select-retire",1,token).split("\t")[0]==str(b)
act("remove-retire",b,1004,hi=124)
act("ack",b,1004,hi=123)
eq("SELECT state FROM lw_npc_world_attempt WHERE npc_id="+str(b),"removing")
act("ack",b,1004,hi=124)
# Zone IDs are synthetic routing fixtures, not production placement data.
npc("reserve",7,300,1,1,4,100,1220)
z=int(query("SELECT npc_id FROM lw_invasion_npc WHERE event_id=7 AND slot=4;"))
query("INSERT INTO lw_npc_placement(npc_id,x,y,z,o,zone_id) VALUES("+str(z)+",1,2,3,0,100);")
def zone(op,zone_id):
    return own(op,1,token,z,1005,7,300,1,1,100,1220,125,456,zone_id)
assert own("select-spawn",1,token).split("\t")[-1]=="100"
zone("claim",200)
eq("SELECT COUNT(*) FROM lw_npc_world_attempt WHERE npc_id="+str(z),0)
zone("claim",100);zone("bind",200)
eq("SELECT state FROM lw_npc_world_attempt WHERE npc_id="+str(z),"claimed")
zone("bind",100);zone("death",200)
eq("SELECT COUNT(*) FROM lw_npc_death WHERE npc_id="+str(z),0)
zone("death",100)
eq("SELECT zone_id FROM lw_npc_death WHERE npc_id="+str(z),100)
zone("remove-retire",100);zone("ack",200)
eq("SELECT state FROM lw_npc_world_attempt WHERE npc_id="+str(z),"removing")
zone("ack",100)
eq("SELECT state FROM lw_npc_world_attempt WHERE npc_id="+str(z),"removed")
print("PASS zone-scoped claim, death and removal; sibling zone rejected")
own("drain",1,token)
assert own("select-drain",1,token).split("\t")[0]==str(a)
act("remove-drain",a,1002)
own("release",1,token);own("acquire",1,50)
eq("SELECT CONCAT(epoch,':',state) FROM lw_npc_owner;","1:draining")
# Restart DB while ownership is ambiguous: no timeout or takeover.
run(["docker","restart",container])
for _ in range(45):
    p=subprocess.run(["docker","exec",container,"healthcheck.sh","--connect","--innodb_initialized"],capture_output=True,timeout=10)
    if p.returncode==0:break
    time.sleep(1)
else:raise AssertionError("DB not ready")
own("acquire",1,50)
eq("SELECT CONCAT(epoch,':',state) FROM lw_npc_owner;","1:draining")
act("ack",a,1002,lo=999)
own("release",1,token)
eq("SELECT state FROM lw_npc_owner;","draining")
act("ack",a,1002)
own("release",1,token)
eq("SELECT state FROM lw_npc_owner;","released")
own("acquire",1,50)
eq("SELECT CONCAT(epoch,':',state) FROM lw_npc_owner;","2:active")
assert own("select-spawn",2,50).split("\t")[0]==str(a)
act("claim",a,2000,epoch=2,t=50)
act("claim",b,2001,epoch=2,t=50)
act("claim",legacy,2002,epoch=2,t=50)
eq("SELECT COUNT(*) FROM lw_npc_world_attempt WHERE epoch=2;",1)
eq("SELECT attempt_id FROM lw_invasion_npc WHERE npc_id="+str(a),2000)
eq("SELECT COUNT(*) FROM lw_npc_world_attempt WHERE npc_id="+str(a),2)
act("bind",a,2000,epoch=2,t=token)
eq("SELECT state FROM lw_npc_world_attempt WHERE epoch=2;","claimed")
# An unacknowledged claim blocks clean release even if it never became live.
own("drain",2,50);own("release",2,50);own("acquire",2,51)
eq("SELECT CONCAT(epoch,':',state) FROM lw_npc_owner;","2:draining")
eq("SELECT COUNT(*) FROM lw_npc_death;",2)
assert act("read-death",b,1004,hi=124)=="" # old owner cannot authorize operations
print("PASS durable death, duplicate notice, rollback, restart and no rearm")
print("PASS exclusive owner race, ambiguous restart block, full GUID ack, clean epoch rearm, retired/legacy block")
