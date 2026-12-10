"""Local read-only DB2 header preflight; never certifies build provenance or gameplay."""
import hashlib
import json
import pathlib
import struct
import sys
ROOT=pathlib.Path(__file__).resolve().parent
HEADER=struct.Struct("<11IHh9I")
MAX_BYTES=128*1024*1024

def inspect_header(header,size,native_layout):
    if len(header)!=HEADER.size or size<HEADER.size or size>MAX_BYTES:
        raise ValueError("Invalid DB2 file size")
    (signature,records,fields,record_size,strings,table_hash,layout,min_id,max_id,locale,copies,
     flags,index,total_fields,packed_offset,parent_count,catalog_offset,id_size,column_meta,common,pallet,parent)=HEADER.unpack(header)
    if signature!=0x31434457:raise ValueError("Expected WDC1")
    if layout!=int(native_layout,16):raise ValueError("Not the native core layout")
    if records==0 or fields==0 or total_fields==0 or min_id>max_id or parent_count>1:
        raise ValueError("Implausible DB2 header")
    if not flags&1:
        # Same non-sparse file size formula as pinned DB2FileLoader.cpp:1417.
        expected=HEADER.size+4*fields+records*record_size+strings+id_size+copies+column_meta+pallet+common+parent
        if size!=expected:raise ValueError("Non-sparse size mismatch")
    return {"record_count":records,"field_count":fields,"total_field_count":total_fields,
            "layout":f"{layout:08X}","table_hash":f"{table_hash:08X}","sparse":bool(flags&1),
            "structural_scope":"header and non-sparse size only; no record decode"}

def inspect_file(path,native_layout):
    if not path.is_file() or path.is_symlink():raise ValueError("Expected regular local file")
    with path.open("rb") as f:
        header=f.read(HEADER.size)
        digest=hashlib.sha256(header)
        size=len(header)
        while chunk:=f.read(1024*1024):
            size+=len(chunk)
            if size>MAX_BYTES:raise ValueError("File exceeds bound")
            digest.update(chunk)
    return dict(inspect_header(header,size,native_layout),sha256=digest.hexdigest(),bytes=size)

def preflight(folder):
    policy=json.loads((ROOT/"db2-26972-provenance.json").read_text())
    if policy["build"]!="7.3.5.26972":raise ValueError("Wrong target")
    results={}
    for t in policy["tables"]:
        name=t["table"]
        path=folder/(name+".db2")
        if not path.exists():
            results[name]={"status":"missing"}
            continue
        try:
            results[name]=dict(inspect_file(path,t["native_layout"]),status="header_compatible")
        except (ValueError,OSError) as exc:
            results[name]={"status":"rejected","reason":str(exc)}
    return {"target":policy["build"],"files":results,"build_provenance":"UNVERIFIED",
            "gameplay_values_admitted":False,
            "required_next":"trusted build config/root/encoding/content hashes; full native decoder; hotfix provenance; runtime tests"}

if __name__=="__main__":
    report=preflight(pathlib.Path(sys.argv[1]))
    print(json.dumps(report,indent=2))
    if any(v["status"]!="header_compatible" for v in report["files"].values()):
        sys.exit(1)
