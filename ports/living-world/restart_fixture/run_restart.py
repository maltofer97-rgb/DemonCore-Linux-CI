"""Opt-in integration test; never uses production databases or remote Docker images."""
import argparse
import math
import os
import pathlib
import re
import subprocess
import tempfile
import time
import uuid

p=argparse.ArgumentParser()
p.add_argument("--fixture-only",action="store_true",required=True)
p.add_argument("--server-image",required=True,help="local image ID sha256:... with fixture-only binary at /opt/demoncore/bin/worldserver")
p.add_argument("--db-image",required=True,help="local compatible MySQL image ID sha256:...")
p.add_argument("--data",required=True,type=pathlib.Path)
p.add_argument("--schemas",required=True,type=pathlib.Path,help="fresh synthetic updated schemas: auth.sql, characters.sql, world_legion.sql, hotfixes_legion.sql")
p.add_argument("--config-template",required=True,type=pathlib.Path,help="pinned upstream worldserver.conf.dist")
p.add_argument("--entry",required=True,type=int)
for axis in ("x","y","z","o"):p.add_argument("--"+axis,required=True,type=float)
a=p.parse_args()
if not (0<a.entry<=4294967295 and not 900001<=a.entry<=900099 and all(math.isfinite(v) for v in (a.x,a.y,a.z,a.o)) and abs(a.x)<17000 and abs(a.y)<17000 and -2000<=a.z<=10000 and 0<=a.o<6.283186):
    raise SystemExit("Invalid reviewed fixture placement")
src=pathlib.Path(__file__).resolve().parents[1]
data=a.data.resolve()
for name in ("dbc","maps","vmaps","mmaps","cameras","gt"):
    if not (data/name).is_dir() or not any((data/name).iterdir()):
        raise SystemExit("Missing extracted client data: "+name)
schemas=("auth","characters","world_legion","hotfixes_legion")
for name in schemas:
    if not (a.schemas/(name+".sql")).is_file():raise SystemExit("Missing synthetic schema "+name)
if not (a.schemas/"FIXTURE_ONLY").is_file():raise SystemExit("Require explicit synthetic database fixture marker")
def run(*args,timeout=60,**kw):
    return subprocess.run(args,check=True,timeout=timeout,**kw)
def output(*args,timeout=60):
    return run(*args,timeout=timeout,text=True,capture_output=True).stdout.strip()
# Do not use a remote context or caller-selected credentials/endpoints.
if not __debug__ or any(os.environ.get(k) for k in ('DOCKER_HOST','DOCKER_CONTEXT','DOCKER_TLS_VERIFY','DOCKER_CERT_PATH')):
    raise SystemExit('Use normal Python and local Docker without remote overrides')
host=output("docker","context","inspect","--format","{{.Endpoints.docker.Host}}")
if host!="unix:///var/run/docker.sock":raise SystemExit("Local default Docker socket required")
for image in (a.server_image,a.db_image):
    if not re.fullmatch(r"sha256:[a-f0-9]{64}",image) or output("docker","image","inspect","--format","{{.Id}}",image)!=image:
        raise SystemExit("Use an existing exact local image ID")
if output("docker","image","inspect","--format",'{{index .Config.Labels "org.demoncore.restart-fixture"}}',a.server_image)!="1":
    raise SystemExit("Fixture-only worldserver image required")
prefix="lw-restart-"+uuid.uuid4().hex[:12]
network=prefix+"-net";db=prefix+"-db"
containers=[]
def remove(name):
    subprocess.run(["docker","rm","-f","-v",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
def query(sql,database="characters"):
    return run("docker","exec","-i",db,"mysql","-uroot","-pfixture-only","-N","-B",database,input=sql,text=True,capture_output=True).stdout.strip()
def wait_for(fn,seconds,what):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        value=fn()
        if value:return value
        time.sleep(1)
    raise RuntimeError("Timeout: "+what)
def change_config(s,key,value):
    s,n=re.subn(r"(?m)^"+re.escape(key)+r"\s*=.*$",lambda _:key+" = "+value,s)
    if n!=1:raise RuntimeError("Unexpected config key: "+key)
    return s

with tempfile.TemporaryDirectory(prefix=prefix) as temp:
    tmp=pathlib.Path(temp)
    config=tmp/"config";config.mkdir(mode=0o755)
    s=a.config_template.read_text()
    settings={"RealmID":"1","DataDir":'"/fixture-data"',"LogsDir":'"/tmp"',"BindIP":'"127.0.0.1"',
        "Console.Enable":"1","Ra.Enable":"0","SOAP.Enabled":"0","Updates.EnableDatabases":"0","Updates.AutoSetup":"0","GridUnload":"0"}
    for key,name in (("LoginDatabaseInfo","auth"),("CharacterDatabaseInfo","characters"),("WorldDatabaseInfo","world_legion"),("HotfixDatabaseInfo","hotfixes_legion")):
        settings[key]='"'+db+';3306;root;fixture-only;'+name+'"'
    for key,value in settings.items():s=change_config(s,key,value)
    (config/"worldserver.conf").write_text(s)
    (config/"living_world.conf").write_text("[worldserver]\nLivingWorld.Enabled = 1\nLivingWorld.DatabaseEnabled = 1\nLivingWorld.RecoveryEnabled = 1\nLivingWorld.NpcWorldEnabled = 1\n")
    run("docker","network","create","--internal",network)
    try:
        containers.append(db)
        run("docker","run","-d","--pull=never","--name",db,"--network",network,
            "-e","MYSQL_ROOT_PASSWORD=fixture-only","-e","MYSQL_ROOT_HOST=%",a.db_image)
        def ready():
            return subprocess.run(["docker","exec",db,"mysql","-uroot","-pfixture-only","-e","SELECT 1"],capture_output=True,timeout=10).returncode==0
        wait_for(ready,120,"disposable MySQL")
        for name in schemas:
            query("CREATE DATABASE "+name+" CHARACTER SET utf8mb4;","mysql")
            with (a.schemas/(name+".sql")).open("rb") as f:
                run("docker","exec","-i",db,"mysql","-uroot","-pfixture-only",name,stdin=f,timeout=600)
        if query("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='characters' AND LEFT(table_name,3)='lw_';")!="0":
            raise RuntimeError("Require fresh database without Living World state")
        if query("SELECT COUNT(*) FROM creature_template WHERE entry="+str(a.entry),"world_legion")!="1":
            raise RuntimeError("Fixture creature template missing")
        if query("SELECT COUNT(*) FROM creature WHERE id="+str(a.entry),"world_legion")!="0":
            raise RuntimeError("Use a synthetic fixture entry with no native spawns")
        if query("SELECT COUNT(*) FROM quest_objectives WHERE Type=0 AND ObjectID="+str(a.entry),"world_legion")!="0":
            raise RuntimeError("Fixture entry must not be a native quest objective")
        migrations=sorted((src/"sql").glob("00[1-7]_*.sql"))
        if [m.name[:3] for m in migrations]!=[f'{i:03}' for i in range(1,8)]:raise RuntimeError('Missing migration')
        for migration in migrations:query(migration.read_text())
        for name in ("event","recovery"):
            run("g++","-std=c++17",str(src/("emit_"+name+"_statements.cpp")),"-o",str(tmp/name))
        def native(name,*args):
            return query("START TRANSACTION;\n"+output(str(tmp/name),*map(str,args))+"\nCOMMIT;")
        event=7;due=300
        query("INSERT INTO lw_event_schedule(event_id,first_at,interval_sec,catchup_sec,enabled,stage_count) VALUES(7,300,10,2,1,2);")
        native("event","admit",event,due);native("event","materialize",event,due);native("event","start",event,due,0,0)
        query("UPDATE lw_event_schedule SET enabled=0 WHERE event_id=7;")
        native("recovery","reserve",event,due,1,1,1,a.entry,0)
        npc=int(query("SELECT npc_id FROM lw_invasion_npc WHERE event_id=7 AND due_at=300;"))
        query("INSERT INTO lw_npc_placement(npc_id,x,y,z,o) VALUES("+",".join(map(str,(npc,a.x,a.y,a.z,a.o)))+");")
        previous=None
        for epoch in (1,2):
            name=prefix+"-world"+str(epoch);containers.append(name)
            log=tmp/("world"+str(epoch)+".log")
            with log.open("wb") as out:
                process=subprocess.Popen(["docker","run","-i","--pull=never","--name",name,"--network",network,
                    "--read-only","--cap-drop","ALL","--security-opt","no-new-privileges","--user","65534:65534",
                    "--tmpfs","/tmp:rw,nosuid,nodev,mode=1777","--workdir","/tmp",
                    "--mount",f"type=bind,src={data},dst=/fixture-data,readonly",
                    "--mount",f"type=bind,src={config},dst=/fixture-config,readonly",
                    "--entrypoint","/opt/demoncore/bin/worldserver",a.server_image,"-c","/fixture-config/worldserver.conf"],
                    stdin=subprocess.PIPE,stdout=out,stderr=subprocess.STDOUT)
                try:
                    def live():
                        if process.poll() is not None:raise RuntimeError("worldserver exited before spawn: "+log.name)
                        if b"(worldserver-daemon) ready" not in log.read_bytes():return None
                        row=query("SELECT CONCAT(a.npc_id,':',a.attempt_id) FROM lw_npc_world_attempt a JOIN lw_npc_owner o ON o.epoch=a.epoch WHERE o.state='active' AND a.state='live' AND a.epoch="+str(epoch)+" AND a.npc_id="+str(npc)+";")
                        return row or None
                    current=wait_for(live,900,"real worldserver live NPC")
                    assert int(current.split(":")[0])==npc and current!=previous
                    assert query("SELECT COUNT(*) FROM lw_npc_world_attempt WHERE npc_id="+str(npc)+" AND state<>'removed';")=="1"
                    assert query("SELECT CONCAT(phase,':',stage,':',revision) FROM lw_event_instance WHERE event_id=7 AND due_at=300;")=="running:1:1"
                    print("PASS actual worldserver epoch",epoch,"logical NPC",npc,flush=True)
                    process.stdin.write(b"server shutdown 60\n");process.stdin.flush()
                    if process.wait(timeout=110)!=0:raise RuntimeError("worldserver shutdown failed")
                    assert query("SELECT CONCAT(epoch,':',state) FROM lw_npc_owner;")==str(epoch)+":released"
                    assert query("SELECT CONCAT(state,':',disposition) FROM lw_npc_world_attempt WHERE npc_id="+str(npc)+" AND epoch="+str(epoch)+";")=="removed:drain"
                    previous=current
                finally:
                    if process.poll() is None:
                        remove(name);process.wait(timeout=30)
            remove(name)
        print("PASS two real worldserver processes, same logical NPC, distinct durable attempts and confirmed clean drains")
    except Exception:
        for log in sorted(tmp.glob('world*.log')):
            print(log.name,log.read_text(errors='replace')[-6000:])
        raise
    finally:
        for name in reversed(containers):remove(name)
        subprocess.run(["docker","network","rm",network],check=False,timeout=30)
