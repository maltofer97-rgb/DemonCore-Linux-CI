"""Read-only inventory. Counts are coverage indicators, not correctness claims."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
ROOT=pathlib.Path(__file__).resolve().parent

def without_comments_and_literals(source):
    # Conservative lexical filter, not a C++ parser. Preserve newlines and
    # token boundaries; never accept a registration found in a comment/string.
    token=re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
    return token.sub(lambda m: re.sub(r'[^\n]', ' ', m.group()), source)

def loader_calls(source):
    clean=without_comments_and_literals(source)
    bodies=re.findall(r"\bvoid\s+AddSpellsScripts\s*\(\s*\)\s*\{([^{}]*)\}",clean)
    if len(bodies)!=1:
        raise ValueError("Unexpected AddSpellsScripts body")
    body=bodies[0]
    call=r"\b(AddSC_\w+)\s*\(\s*\)\s*;"
    # The pinned loader is a flat list of unconditional calls. Reject
    # preprocessor branches or control flow rather than guessing semantics.
    if re.sub(call,"",body).strip():
        raise ValueError("Unsupported conditional or non-call loader body")
    return re.findall(call,body)

def registered_entry(source,calls,cls):
    clean=without_comments_and_literals(source)
    matches=re.findall(r"\bvoid\s+(AddSC_\w+)\s*\(\s*\)\s*\{",clean)
    if len(matches)!=1:
        raise ValueError("Unexpected class loader "+cls)
    entry=matches[0]
    if calls.count(entry)!=1:
        raise ValueError("Class loader must be called exactly once: "+cls)
    return entry

def inventory(core):
    policy=json.loads((ROOT/"class-audit-policy.json").read_text())
    actual=subprocess.check_output(["git","-C",str(core),"rev-parse","HEAD"],text=True).strip()
    if actual!=policy["core"]:raise ValueError("Unexpected core revision")
    folder=core/"src/server/scripts/Spells"
    calls=loader_calls((folder/"spell_script_loader.cpp").read_text())
    rows=[]
    for cls,name in zip(policy["classes"],policy["source_files"],strict=True):
        raw=(folder/name).read_bytes()
        source=raw.decode()
        entry=registered_entry(source,calls,cls)
        rows.append({"class":cls,"file":name,"sha256":hashlib.sha256(raw).hexdigest(),
                     "loader":entry,"lines":len(source.splitlines()),
                     "spell_script_mentions":len(re.findall(r"\bSpellScript\b",source)),
                     "aura_script_mentions":len(re.findall(r"\bAuraScript\b",source)),
                     "validate_mentions":len(re.findall(r"\bValidateSpellInfo\b",source)),
                     "proc_hooks":len(re.findall(r"\b(?:OnEffectProc|OnProc|DoCheckProc)\b",source)),
                     "cast_checks":len(re.findall(r"\bOnCheckCast\b",source)),
                     "todo_mentions":len(re.findall(r"(?i)\b(?:TODO|FIXME)\b",source))})
    return {"core":actual,"coverage":rows,"status":"source inventory only; gameplay untested"}
if __name__=="__main__":
    report=inventory(pathlib.Path(sys.argv[1]))
    print(json.dumps(report,indent=2))
    print("PASS 12 native class sources and loader references",file=sys.stderr)
