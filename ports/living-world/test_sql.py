"""Integration test using disposable MariaDB CI container, not production."""
import concurrent.futures
import os
import pathlib
import subprocess
import time
CONTAINER=os.environ["DB_CONTAINER"]
assert CONTAINER and len(CONTAINER)<100
def command(args, **kwargs):
    return subprocess.run(args, text=True, capture_output=True, timeout=45, **kwargs)
def query(sql, fail=False):
    p=command(["docker","exec","-i",CONTAINER,"mariadb","-uroot","-pci-fixture-only","--batch","--skip-column-names","livingworld"],input=sql)
    if fail:
        assert p.returncode != 0, p.stdout
    else:
        assert p.returncode == 0, p.stderr
    return p.stdout.strip()
def eq(sql,expected):
    assert query(sql)==str(expected),(sql,query(sql),expected)
def race(sql, expected):
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        responses=list(pool.map(lambda _:query(sql), range(6)))
    assert responses.count(expected)==1,responses
    assert responses.count("duplicate")==5,responses
query(pathlib.Path(__file__).with_name("sql").joinpath("001_schedule_outbox.sql").read_text())
query("INSERT INTO lw_event_schedule(event_id,first_at,interval_sec,catchup_sec,enabled) VALUES(1,100,10,2,1),(2,100,10,2,0),(3,100,10,2,1);")
eq("CALL lw_admit_event(9,100);","inactive")
eq("CALL lw_admit_event(2,100);","inactive")
eq("CALL lw_admit_event(1,99);","inactive")
race("CALL lw_admit_event(1,100);","admitted")
eq("SELECT COUNT(*) FROM lw_event_outbox;",1)
eq("CALL lw_admit_event(1,119);","expired")
eq("CALL lw_admit_event(1,110);","duplicate")
eq("CALL lw_admit_event(1,121);","admitted")
eq("CALL lw_materialize_event(1,999);","missing")
# Inject failure between admission and checkpoint update.
query("CREATE TRIGGER lw_test_checkpoint BEFORE UPDATE ON lw_event_schedule FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='test rollback';")
query("CALL lw_admit_event(3,100);",fail=True)
eq("SELECT COUNT(*) FROM lw_event_outbox WHERE event_id=3;",0)
eq("SELECT last_consumed IS NULL FROM lw_event_schedule WHERE event_id=3;",1)
query("DROP TRIGGER lw_test_checkpoint;")
eq("CALL lw_admit_event(3,100);","admitted")
# Inject failure between durable instance creation and completion marker.
query("CREATE TRIGGER lw_test_materialize BEFORE UPDATE ON lw_event_outbox FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='test rollback';")
query("CALL lw_materialize_event(1,100);",fail=True)
eq("SELECT COUNT(*) FROM lw_event_instance;",0)
eq("SELECT status FROM lw_event_outbox WHERE event_id=1 AND due_at=100;","pending")
query("DROP TRIGGER lw_test_materialize;")
race("CALL lw_materialize_event(1,100);","materialized")
eq("SELECT COUNT(*) FROM lw_event_instance;",1)
p=command(["docker","restart",CONTAINER]);assert p.returncode==0,p.stderr
for _ in range(45):
    p=command(["docker","exec",CONTAINER,"healthcheck.sh","--connect","--innodb_initialized"])
    if p.returncode==0:break
    time.sleep(1)
else: raise AssertionError("Database restart did not become ready")
eq("CALL lw_admit_event(1,121);","duplicate")
eq("CALL lw_materialize_event(1,100);","duplicate")
race("CALL lw_materialize_event(1,120);","materialized")
eq("SELECT COUNT(*) FROM lw_event_instance;",2)
eq("SELECT COUNT(*) FROM lw_event_outbox;",3)
eq("SELECT COUNT(*) FROM lw_event_outbox WHERE status='pending';",1)
print("PASS concurrent admission/materialization, injected transaction rollback, real database restart")
