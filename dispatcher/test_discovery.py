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
