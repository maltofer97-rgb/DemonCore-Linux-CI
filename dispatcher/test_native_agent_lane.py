import copy
import datetime as dt
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import native_agent_lane as lane
import adaptive_budget as budget
class NativeLaneTests(unittest.TestCase):
    def setUp(self):
        self.cat=lane.catalog()
        cfg=lane.read(lane.ROOT/lane.CATALOG)
        self.m={"version":1,"core":cfg["core"],"bots":cfg["bots"],"patches":[]}
    def test_exact_native_manifest(self):
        self.assertEqual(len({t["agent"] for t in self.cat.values()}),4)
        for t in self.cat.values():
            m=lane.amended(self.m,t)
            self.assertEqual(m["patches"][0]["edits"],t["edits"])
            self.assertEqual(self.m["patches"],[])
            with self.assertRaises(ValueError):lane.amended(m,t)
            old=copy.deepcopy(m);old["patches"][0]["blob"]="0"*40
            with self.assertRaises(ValueError):lane.amended(old,t)
    def test_extend_existing_file(self):
        t=self.cat["N104"];m=copy.deepcopy(self.m)
        m["patches"]=[{"id":"N002","agent":"Arcanist","repo":t["repo"],"path":t["path"],"blob":t["blob"],"edits":[{"old":"prior","new":"prior fix"}]}]
        out=lane.amended(m,t)
        self.assertEqual(len(out["patches"]),1)
        self.assertEqual(out["patches"][0]["edits"][-1],t["edits"][0])
    def test_no_model_code_or_extra_fields(self):
        self.assertEqual(lane.parse_result('{"verdict":"APPLY","reason":"safe"}',"author")["verdict"],"APPLY")
        for raw in ('{"verdict":"APPROVE","reason":"safe"}','{"verdict":"APPLY","reason":"safe","code":"bad"}','{"verdict":"APPLY","reason":""}'):
            with self.assertRaises(ValueError):lane.parse_result(raw,"author")
    def test_shared_budget(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);now=dt.datetime(2026,12,10,tzinfo=dt.timezone.utc)
            for mode,role in (("author","Titan"),("review","Sentinel")):
                p=lane.record_path(root,mode,"N101");p.parent.mkdir(parents=True)
                p.write_text(json.dumps({"agent":role,**budget.stamp({"rolling":0,"weekly":0,"monthly":0},now)}))
            roles=budget.counts(root,now=now)
            self.assertEqual(roles["Titan"],1);self.assertEqual(roles["Sentinel"],1)
