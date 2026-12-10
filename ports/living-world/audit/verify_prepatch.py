"""Read-only validation; never apply archived SQL."""
import collections
import hashlib
import json
import pathlib
import re
import subprocess
import sys

root=pathlib.Path(sys.argv[1])
manifest=json.loads(pathlib.Path(__file__).with_name("native_prepatch_spawns.json").read_text())
if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=manifest["core_commit"]:
    raise ValueError("Unexpected source revision")
records=[]
for source in manifest["sources"]:
    raw=(root/source["path"]).read_bytes()
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=source["blob"]:
        raise ValueError("Source blob mismatch")
    data={}
    links={}
    for line in raw.decode().splitlines():
        m=re.match(r"^\((\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*'([^']*)',\s*\d+,\s*-?\d+,\s*(-?[\d.]+),\s*(-?[\d.]+),\s*(-?[\d.]+),\s*(-?[\d.]+),",line)
        if m:
            guid,entry,map_id,zone,area,spawn,phase=map(int,m.groups()[:7])
            if guid in data:raise ValueError("Duplicate source spawn")
            x,y,z,o=map(float,m.groups()[8:])
            data[guid]=dict(guid=guid,entry=entry,map=map_id,zone=zone,area=area,spawnMask=spawn,phaseMask=phase,phaseId=m[8],x=x,y=y,z=z,o=o)
        for event,guid in re.findall(r"\((9(?:0[0-9]|1[0-9]|2[0-3])),\s*(\d{6})\)",line):
            guid=int(guid)
            if guid in links:raise ValueError("Duplicate source event link")
            links[guid]=int(event)
    if data.keys()!=links.keys() or len(data)!=source["count"]:
        raise ValueError("Incomplete mapping")
    for guid,row in data.items():
        event=links[guid]
        records.append(dict(row,event=event,stage=(event-900)%4+1))
if records!=manifest["rows"] or len({r["guid"] for r in records})!=324:
    raise ValueError("Unexpected historical inventory")
if collections.Counter(r["event"] for r in records)!={e:(20,3,30,1)[(e-900)%4] for e in range(900,924)}:
    raise ValueError("Unexpected event counts")
print("PASS exact historical mapping: 324 spawns, 24 events, 6 zones; not live DB evidence")
