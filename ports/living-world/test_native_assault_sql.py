"""Verify native world_quest query against the pinned column contract."""
import os
import subprocess

sql=subprocess.check_output([os.environ["ASSAULT_EMITTER"],"--sql"],text=True)
assert sql.startswith("SELECT ") and sql.count(";")==1
container=os.environ["DB_CONTAINER"]
setup="""CREATE TEMPORARY TABLE world_quest (
QuestID INT UNSIGNED PRIMARY KEY, QuestInfoID INT UNSIGNED NOT NULL,
QuestSortID INT NOT NULL, StartTime INT NOT NULL, ResetTime INT NOT NULL,
VariableID INT NOT NULL, Value INT NOT NULL);
"""
def run(inserts):
    script=setup+inserts+"\nSTART TRANSACTION READ ONLY;\n"+sql+"\nROLLBACK;\n"
    result=subprocess.run(["docker","exec","-i",container,"mariadb","-uroot","-pci-fixture-only",
                           "--batch","--skip-column-names","livingworld"],
                          input=script,text=True,capture_output=True,check=True,timeout=30)
    return result.stdout.strip().splitlines()
assert run("")==["NULL\tNULL\tNULL\tNULL\tNULL\tNULL\tNULL"]
assert run("INSERT INTO world_quest VALUES(45838,146,7334,100,200,13002,1),(123,139,7334,100,200,1,1);")==[
    "45838\t146\t7334\t100\t200\t13002\t1"]
assert run("INSERT INTO world_quest VALUES(45838,139,7334,100,200,13002,1),(999,146,1,100,200,1,1);")==[
    "999\t146\t1\t100\t200\t1\t1","45838\t139\t7334\t100\t200\t13002\t1"]
assert len(run("INSERT INTO world_quest VALUES "+",".join(f"({i},146,1,100,200,1,1)" for i in range(1,8))+";"))==5
print("PASS native persisted wrapper SELECT: empty sentinel, wrong category retained, unknown wrapper retained, bounded overflow")
