"""Read-only public world/hotfix baseline inventory. No runtime or DB2 completeness claim."""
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

if __name__=="__main__":
    main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
