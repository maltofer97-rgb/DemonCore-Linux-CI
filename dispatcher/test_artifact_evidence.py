import datetime as dt
import hashlib
import io
import json
import pathlib
import tempfile
import unittest
import zipfile
import artifact_evidence as art
import audit
import triage
from unittest.mock import patch

class ArtifactTests(unittest.TestCase):
    def test_exact_stopped_archive_and_state(self):
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d);batch="a"*24;run="123";sha="b"*40
            row={"id":"DC-D10","agent":"Atlas","status":"stopped","stage":"inference","reason":"TimeoutError"}
            m=json.dumps({"batch":batch,"core":art.CORE,"bots":art.BOTS,"complete":False,"results":[row]}).encode()
            folder=state/"dispatcher/results"/batch;folder.mkdir(parents=True)
            (folder/"manifest.json").write_bytes(m)
            p=state/"dispatcher/audit-attempts";p.mkdir()
            (p/(batch+".json")).write_text(json.dumps({"batch":batch,"run":run,"task":{"id":"DC-D10","agent":"Atlas"}}))
            stream=io.BytesIO()
            with zipfile.ZipFile(stream,"w") as z:z.writestr("manifest.json",m)
            raw=stream.getvalue()
            meta={"id":456,"name":"demoncore-audit-reports","expired":False,"size_in_bytes":len(raw),"digest":"sha256:"+hashlib.sha256(raw).hexdigest(),"workflow_run":{"id":123,"head_sha":sha,"head_branch":"main","repository_id":7,"head_repository_id":7}}
            v=art.verify(state,run,sha,[meta],lambda _:raw,7)
            self.assertEqual(v["reason"],"TimeoutError")
            self.assertEqual(v["billing"],"unknown")
            self.assertTrue(v["retained_state_matches"])
            with self.assertRaises(ValueError):art.verify(state,run,sha,[meta],lambda _:raw,8)
            with self.assertRaises(ValueError):art.verify(state,run,sha,[meta],lambda _:raw+b"x",7)
            with self.assertRaises(ValueError):art.verify(state,run,sha,[{**meta,"expired":True}],lambda _:raw,7)
            (folder/"manifest.json").write_bytes(m+b" ")
            with self.assertRaises(ValueError):art.verify(state,run,sha,[meta],lambda _:raw,7)
    def test_v3_task_identity(self):
        item={"key":"ci:123","sha":"a"*40}
        old=triage.dynamic_tasks([item],{})[0]
        new=triage.dynamic_tasks([{**item,"ci_version":3}],{old["id"]:{}})[0]
        self.assertNotEqual(old["id"],new["id"])
        self.assertEqual(new["evidence"]["version"],3)
    def test_arcanist_priority_and_weighted_rotation(self):
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d);now=dt.datetime(2026,12,10,tzinfo=dt.timezone.utc)
            task,entries,batch=audit.select(state,now)
            self.assertEqual(task["agent"],"Arcanist")
            p=state/"dispatcher/audit-attempts";p.mkdir(parents=True)
            (p/(batch+".json")).write_text(json.dumps({"task":task,"day":now.date().isoformat(),"reserved_at":now.isoformat()}))
            self.assertNotEqual(audit.select(state,now)[0]["agent"],"Arcanist")
            self.assertEqual(audit.select(state,now+dt.timedelta(hours=6))[0]["agent"],"Arcanist")
