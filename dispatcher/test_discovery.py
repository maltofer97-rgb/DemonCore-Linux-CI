import base64
import datetime as dt
import hashlib
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import discovery
import audit

def blob(path,text):
    raw=text.encode()
    return {"path":path,"encoding":"base64","size":len(raw),"sha":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),"content":base64.b64encode(raw).decode()}

class DiscoveryTests(unittest.TestCase):
    def test_bounded_discovery_pins_and_queue(self):
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d);now=dt.datetime(2026,12,10,tzinfo=dt.timezone.utc)
            calls=[]
            def api(path):
                calls.append(path)
                if path.startswith("search/"):return {"items":[{"full_name":"sample/donor","private":False,"archived":False,"fork":False,"license":{"spdx_id":"MIT"}}]}
                if "/commits?" in path:return [{"sha":"c"*40}]
                if "/readme?" in path:return blob("README.md","Read-only donor reference\nNo code execution")
                if "/contents/" in path:
                    p=path.split("/contents/",1)[1].split("?")[0]
                    return blob(p,"// fixture\nAfterCast handler\n"+"// line\n"*50)
                raise AssertionError(path)
            added=discovery.replenish(state,api=api,now=now)
            self.assertEqual(added,["DC-D20","DC-D21"])
            n=len(calls)
            self.assertEqual(discovery.replenish(state,api=api,now=now),[])
            self.assertEqual(len(calls),n)
            rows=discovery.load(state)
            self.assertEqual(rows["DC-D21"]["license_hint"],"MIT")
            self.assertEqual(rows["DC-D21"]["sources"][1]["ref"],"c"*40)
            self.assertIn("License metadata is not clearance",discovery.task(rows["DC-D21"])["task"])
            with patch.object(audit,"EVIDENCE",{}):
                task,entries,batch=audit.select(state,now)
                self.assertIn(task["id"],added)
                self.assertEqual(entries,discovery.entries(rows[task["id"]]))
    def test_invalid_repo_path_or_unpinned_blob(self):
        for path in ("../README.md","/README.md","README.md?x","a/../../README.md"):
            self.assertFalse(discovery.safe_path(path))
        self.assertFalse(discovery.safe_repo("../.."))
        data=blob("README.md","text");data["sha"]="a"*40
        with self.assertRaises(ValueError):discovery.decode(data)
    def test_no_model_credential_or_repeat(self):
        with tempfile.TemporaryDirectory() as d:
            with patch.dict("os.environ",{"OPENCODE_API_KEY":"fixture"}):
                with self.assertRaises(RuntimeError):discovery.replenish(pathlib.Path(d))

    def test_pinned_native_and_donor_fallback_after_http_error(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d);now=dt.datetime(2026,12,10,tzinfo=dt.timezone.utc)
            folder=state/"dispatcher/discovered-research";folder.mkdir(parents=True)
            old={"version":1,"day":"2026-12-10","state":"recorded","added":[]}
            (folder/"day-2026-12-10.json").write_text(json.dumps(old))
            calls=[]
            def api(path):
                calls.append(path)
                raise urllib.error.HTTPError("https://api.github.com/",403,"rate limit fixture",{},None)
            native_text="// fixture\nAfterCast handler\n"+"// line\n"*50
            ndata=blob("fixture",native_text)
            ddata=blob("README.md","Pinned donor schema reference\n")
            def raw(repo,path,ref,sha):
                data={**(ddata if repo=="wowdev/WoWDBDefs" else ndata),"path":path}
                if data["sha"]!=sha:raise ValueError("fixture mismatch")
                return data
            with patch.object(discovery,"native_pin",return_value=ndata["sha"]),patch.object(discovery,"DONOR_FALLBACK",{"classes":[("wowdev/WoWDBDefs","README.md","c"*40,ddata["sha"])]}):
                self.assertEqual(discovery.replenish(state,api=api,now=now,raw=raw),["DC-D20","DC-D21"])
                self.assertEqual(discovery.replenish(state,api=api,now=now,raw=raw),[])
            self.assertEqual(len(calls),1)
            self.assertEqual(json.loads((folder/"day-2026-12-10.json").read_text()),old)
            rows=discovery.load(state)
            self.assertEqual(rows["DC-D21"]["sources"][1]["sha"],ddata["sha"])
