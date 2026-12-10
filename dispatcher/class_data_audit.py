"""Read-only public world/hotfix baseline inventory. No runtime or DB2 completeness claim."""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
ROOT=pathlib.Path(__file__).resolve().parent

def csv_ids(ids):
    if not ids or any(type(i) is not int or not 0<i<2147483648 for i in ids):
        raise ValueError("Invalid candidate spell IDs")
    return ",".join(map(str,sorted(set(ids))))

def ident(name):
    if not re.fullmatch(r"[A-Za-z0-9_]+",name):
        raise ValueError("Unexpected SQL identifier")
    return chr(96)+name+chr(96)

def field(columns,*names):
    index={c.casefold():c for c in columns}
    return next((index[n.casefold()] for n in names if n.casefold() in index),None)

def query(db, sql):
    if db not in ("world_fixture","hotfix_fixture"):
        raise ValueError("Not a disposable fixture")
    return subprocess.check_output(
        ["docker","exec","-i",os.environ["DB_CONTAINER"],"mysql","-uroot","-pfixture-only","--batch","--skip-column-names",db],
        input="START TRANSACTION READ ONLY;\n"+sql+"\nROLLBACK;\n",text=True,timeout=60)

def binding_summary(mechanics,bindings):
    result=[]
    for m in mechanics:
        ids=set(m["candidate_ids"])
        same_name=[r for r in bindings if r["script"]==m["script"]]
        matching=[r for r in same_name if abs(r["spell_id"]) in ids]
        result.append(dict(m,exact_positive=[r for r in matching if r["spell_id"]>0],
            negative_rank_candidates=[r for r in matching if r["spell_id"]<0],
            other_name_bindings=[r for r in bindings if abs(r["spell_id"]) in ids and r["script"]!=m["script"]],
            other_ids_for_script=[r for r in same_name if abs(r["spell_id"]) not in ids],
            status="baseline evidence only; resolve ranks, updates and runtime separately"))
    return result


# Only these reviewed DELETE/INSERT-only source files may be rehearsed.
# Their complete bytes must match the pinned git blob IDs.
RESTORES=(
    ("2026_11_11_47_lc735_restore_warrior_common_spells.sql","c531ea41fefc86e0de33c4f9e7895508192581ba",34428,"spell_warr_victory_rush"),
    ("2026_11_11_66_lc735_restore_rogue_common_and_assassination.sql","a99915d2931c54939bc7c976bdcb31fa7c1e2b40",703,"spell_rog_garrote"),
)

def reviewed_sql(raw, expected):
    digest=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if digest!=expected:
        raise ValueError("Unreviewed SQL blob")
    return raw.decode("utf-8")

def parse_rehearsal(data):
    counts={}
    for line in data.splitlines():
        stage,warrior,rogue=line.split("\t")
        if stage in counts:raise ValueError("Duplicate rehearsal stage")
        counts[stage]=[int(warrior),int(rogue)]
    if set(counts)!={"before","after_first","after_second"}:
        raise ValueError("Incomplete rehearsal")
    if counts["after_first"]!=[1,1] or counts["after_second"]!=[1,1]:
        raise ValueError("Restore is not idempotent for selected bindings")
    return counts

def rehearse_restores(core,out):
    # Same-name TEMPORARY table shadows the imported persistent table for
    # this session only. No update file is applied to persistent data.
    before=query("world_fixture","SELECT COUNT(*) FROM spell_script_names;")
    sql=[]
    for name,sha,_,_ in RESTORES:
        raw=(core/"sql/updates/world"/name).read_bytes()
        sql.append(reviewed_sql(raw,sha))
    def counts(stage):
        return "SELECT '"+stage+"',SUM(spell_id=34428 AND ScriptName='spell_warr_victory_rush'),SUM(spell_id=703 AND ScriptName='spell_rog_garrote') FROM spell_script_names;"
    statements=["CREATE TEMPORARY TABLE spell_script_names AS SELECT * FROM world_fixture.spell_script_names;",
                counts("before"),*sql,counts("after_first"),*sql,counts("after_second")]
    data=subprocess.check_output(
        ["docker","exec","-i",os.environ["DB_CONTAINER"],"mysql","-uroot","-pfixture-only","--batch","--skip-column-names","world_fixture"],
        input="\n".join(statements)+"\n",text=True,timeout=60)
    if query("world_fixture","SELECT COUNT(*) FROM spell_script_names;")!=before:
        raise ValueError("Unexpected persistent table count change")
    result=parse_rehearsal(data)
    report={"scope":"only two reviewed native updates; session-local temporary copy; not full update replay","counts":result,
            "source_blobs":[{"file":n,"blob":sha} for n,sha,_,_ in RESTORES]}
    (out/"native-binding-restore-rehearsal.json").write_text(json.dumps(report,indent=2))
    print("NATIVE BINDING REHEARSAL",json.dumps(report),flush=True)

def main(core,out):
    manifest=json.loads((ROOT/"class-mechanics.json").read_text())
    actual=subprocess.check_output(["git","-C",str(core),"rev-parse","HEAD"],text=True).strip()
    if actual!=manifest["core"]:raise ValueError("Unexpected core revision")
    mechanics=manifest["mechanics"]
    if len({m["class"] for m in mechanics})!=12 or len({m["script"] for m in mechanics})!=len(mechanics):
        raise ValueError("Invalid class inventory")
    for m in mechanics:
        if not re.fullmatch(r"spell_[a-z0-9_]+",m["script"]):raise ValueError("Invalid script name")
    ids=csv_ids([i for m in mechanics for i in m["candidate_ids"]])
    all_ids=csv_ids([i for m in mechanics for i in m["candidate_ids"]+m["related_ids"]])
    names=",".join("'"+m["script"]+"'" for m in mechanics)
    cols=[l.split("\t")[0] for l in query("world_fixture","SHOW COLUMNS FROM spell_script_names;").splitlines()]
    idcol=field(cols,"spell_id","spellid")
    namecol=field(cols,"ScriptName","script_name")
    if not idcol or not namecol:raise ValueError("Unsupported binding schema")
    i,n=ident(idcol),ident(namecol)
    data=query("world_fixture",f"SELECT {i},{n} FROM spell_script_names WHERE ABS({i}) IN ({ids}) OR {n} IN ({names}) ORDER BY {i},{n};")
    bindings=[]
    for l in data.splitlines():
        spell,name=l.split("\t")
        bindings.append({"spell_id":int(spell),"script":name})
    out.mkdir(exist_ok=True,parents=True)
    (out/"spell-bindings.tsv").write_text(data)
    summary=binding_summary(mechanics,bindings)
    (out/"class-binding-summary.json").write_text(json.dumps(summary,indent=2))
    print("CLASS BINDINGS",json.dumps([{"class":m["class"],"script":m["script"],"positive_ids":[r["spell_id"] for r in m["exact_positive"]],"negative_rank_ids":[r["spell_id"] for r in m["negative_rank_candidates"]],"other_names":len(m["other_name_bindings"]),"other_ids":len(m["other_ids_for_script"])} for m in summary]),flush=True)
    # Literal name matches only; never execute or infer the final effect of updates.
    candidates=[]
    for path in sorted((core/"sql/updates/world").rglob("*.sql")):
        for line_num,line in enumerate(path.read_text(errors="replace").splitlines(),1):
            matched=[m["script"] for m in mechanics if re.search(r"\b"+m["script"]+r"\b",line)]
            if matched:candidates.append({"file":str(path.relative_to(core)),"line":line_num,"scripts":matched})
    (out/"binding-update-candidates.json").write_text(json.dumps(candidates,indent=2))
    # Hotfix overrides are NOT complete client DB2 tables. Export schema and
    # matching rows, including VerifiedBuild when present, without asserting provenance.
    tables=set(query("hotfix_fixture","SHOW TABLES;").splitlines())
    hotfix=[]
    for table in ("spell","spell_effect","spell_misc","spell_power","spell_cooldowns","spell_aura_options","spell_target_restrictions","spell_class_options"):
        if table not in tables:
            hotfix.append({"table":table,"status":"table absent"})
            continue
        columns=[l.split("\t")[0] for l in query("hotfix_fixture","SHOW COLUMNS FROM "+ident(table)+";").splitlines()]
        key=field(columns,"ID") if table=="spell" else field(columns,"SpellID","SpellId","spell_id")
        if not key:
            hotfix.append({"table":table,"status":"no direct spell key","columns":columns})
            continue
        build=field(columns,"VerifiedBuild")
        k=ident(key)
        result=query("hotfix_fixture",f"SELECT * FROM {ident(table)} WHERE {k} IN ({all_ids}) LIMIT 5001;")
        lines=result.splitlines()
        if len(lines)>5000:raise ValueError("Hotfix result exceeds bound")
        (out/(table+".tsv")).write_text("\t".join(columns)+"\n"+result)
        record={"table":table,"rows":len(lines),"columns":columns}
        if build:
            idx=columns.index(build)
            record["verified_build_values"]=sorted({l.split("\t")[idx] for l in lines})
        hotfix.append(record)
    report={"core":actual,"target_client_build":manifest["client_build"],"bindings":len(bindings),
            "candidate_update_locations":len(candidates),"hotfix":hotfix,
            "scope":"public base SQL only; no updates replayed; hotfix rows are not complete DB2, no runtime tests"}
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print("CLASS DATA AUDIT",json.dumps(report),flush=True)
    rehearse_restores(core,out)

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
