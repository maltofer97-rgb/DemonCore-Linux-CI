"""Read-only pinned inventory; no archived or active SQL is executed by this audit."""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
root=pathlib.Path(sys.argv[1])
out=pathlib.Path(sys.argv[2])
out.mkdir(exist_ok=True)
manifest=json.loads(pathlib.Path(__file__).with_name("native_prepatch_spawns.json").read_text())
assert subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()==manifest["core_commit"]
rows=[r for r in manifest["rows"] if 900<=r["event"]<=903]
assert len(rows)==54
ids={r["guid"] for r in rows}
assert len(ids)==54
def query(sql):
    return subprocess.check_output(["docker","exec","-i",os.environ["DB_CONTAINER"],"mysql","-uroot","-pfixture-only","--batch","--skip-column-names","world_fixture"],input="START TRANSACTION READ ONLY;\n"+sql+"\nROLLBACK;\n",text=True,timeout=60)
applied={}
for line in query("SELECT name,hash,state FROM updates ORDER BY name;").splitlines():
    name,h,state=line.split("\t")
    if name in applied:raise ValueError("Duplicate update metadata")
    applied[name]=(h.lower(),state)
paths=sorted((root/"sql/updates/world").rglob("*.sql"))
# The pinned directory has 790 entries: 789 SQL files and .gitkeep.
# Validate SQL files only; duplicate basenames make update metadata ambiguous.
expected_sql_count=789
if len(paths)!=expected_sql_count:
    raise ValueError(f"Expected {expected_sql_count} pinned world SQL updates, got {len(paths)}")
if len({p.name for p in paths})!=len(paths):
    raise ValueError("Duplicate world SQL update basenames")
status={}
hits=[]
guid_pattern=re.compile(r"\b(?:"+"|".join(map(str,sorted(ids)))+r")\b")
ranges=re.compile(r"\bBETWEEN\s+(\d+)\s+AND\s+(\d+)",re.I)
for p in paths:
    raw=p.read_bytes()
    h=hashlib.sha1(raw).hexdigest()
    prev=applied.get(p.name)
    mode="missing" if prev is None else ("empty_hash" if not prev[0] else ("match" if prev[0]==h else "changed"))
    status[p.name]={"sha1":h,"baseline":prev,"status":mode}
    source=raw.decode("utf-8",errors="replace")
    matches=[]
    for i,line in enumerate(source.splitlines(),1):
        explicit=sorted(set(map(int,guid_pattern.findall(line))))
        overlapping=[(int(a),int(b)) for a,b in ranges.findall(line) if any(int(a)<=v<=int(b) for v in ids)]
        if explicit or overlapping:matches.append({"line":i,"explicit":explicit,"ranges":overlapping,"excerpt":line[:400]})
    if matches:hits.append({"file":p.name,"status":mode,"candidates":matches})
(out/"current-update-hashes.json").write_text(json.dumps(status,indent=2))
(out/"azshara-update-candidates.json").write_text(json.dumps(hits,indent=2))
links=query("SELECT ec.eventEntry,ec.guid,c.guid,c.id,c.map,c.zoneId,c.phaseMask,c.PhaseId,c.position_x,c.position_y,c.position_z,c.orientation,ct.entry FROM game_event_creature ec LEFT JOIN creature c ON c.guid=ec.guid LEFT JOIN creature_template ct ON ct.entry=c.id WHERE ec.eventEntry BETWEEN 900 AND 903 ORDER BY ec.eventEntry,ec.guid;")
(out/"azshara-native-links.tsv").write_text(links)
actual=[]
for line in links.splitlines():
    fields=line.split("\t")
    if len(fields)!=13:raise ValueError("Unexpected link row")
    actual.append({"event":int(fields[0]),"guid":int(fields[1]),"creature_present":fields[2]!="NULL","template_present":fields[12]!="NULL"})
# Expected template entries and historical spawn GUIDs are distinct namespaces.
expected_entries=sorted({r["entry"] for r in rows})
entry_csv=",".join(map(str,expected_entries))
guid_csv=",".join(map(str,sorted(ids)))
templates=query("SELECT entry FROM creature_template WHERE entry IN ("+entry_csv+") ORDER BY entry;")
found_templates={int(v) for v in templates.splitlines()}
(out/"azshara-expected-templates.tsv").write_text(templates)
refs=query("SELECT eventEntry,guid FROM game_event_creature WHERE guid IN ("+guid_csv+") ORDER BY eventEntry,guid;")
(out/"azshara-all-event-references.tsv").write_text(refs)
all_refs={tuple(map(int,line.split("\t"))) for line in refs.splitlines()}
same_numbers=query("SELECT entry FROM creature_template WHERE entry IN ("+guid_csv+") ORDER BY entry;")
(out/"azshara-guid-as-template-entry.tsv").write_text(same_numbers)
historical={(r["event"],r["guid"]) for r in rows}
live={(r["event"],r["guid"]) for r in actual}
counts={m:sum(r["status"]==m for r in status.values()) for m in ("match","missing","empty_hash","changed")}
report={"core":manifest["core_commit"],"current_updates":len(paths),"metadata_comparison":counts,
        "candidate_update_files":len(hits),"historical_links":len(historical),"baseline_links":len(actual),
        "missing_creature_rows":sum(not r["creature_present"] for r in actual),
        "missing_expected_template_entries":sorted(set(expected_entries)-found_templates),
        "other_event_references":sorted(all_refs-historical),
        "guid_numbers_used_as_template_entries":len(same_numbers.splitlines()),
        "historical_links_not_in_baseline":sorted(historical-live),"baseline_links_not_in_history":sorted(live-historical),
        "scope":"read-only public baseline; numeric references are candidates, not proof of SQL effects; no update replay"}
(out/"azshara-summary.json").write_text(json.dumps(report,indent=2))
print("NATIVE UPDATE AUDIT",json.dumps(report,sort_keys=True),flush=True)
print(f"PASS read-only Azshara link inventory and {len(paths)} active update metadata/hash comparisons")
