import base64
import datetime as dt
import json
import pathlib
import tempfile
import unittest
from command_gate import request,reserve,claim,validate_signal,DAILY_LIMIT,SIGNAL
from command_dispatch import route

class CommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state=pathlib.Path(self.tmp.name)
        self.now=dt.datetime(2026,12,10,8,0,tzinfo=dt.timezone.utc)
        self.repo="owner/repo"
        self.sha="a"*40
        self.d={"version":1,"id":"1"*32,"kind":"develop","created_at":"2026-12-10T07:59:00Z"}
        self.run={"workflow_id":123,"path":SIGNAL,"head_branch":"dispatcher-control","event":"push","run_attempt":1,"status":"completed","conclusion":"success","repository":{"full_name":self.repo},"head_repository":{"full_name":self.repo},"actor":{"login":"owner"},"triggering_actor":{"login":"owner"},"head_sha":self.sha}
    def test_schema_and_expiry(self):
        self.assertEqual(request(json.dumps(self.d),self.now),self.d)
        for patch in ({"kind":"merge"},{"id":"../file"},{"version":True},{"created_at":"2026-12-10T06:00:00Z"},{"created_at":"2026-12-10T09:00:00Z"},{"shell":"echo unsafe"}):
            with self.assertRaises(ValueError):request(json.dumps({**self.d,**patch}),self.now)
        with self.assertRaises(ValueError):request('{"id":"x","id":"y"}',self.now)
    def test_signal_metadata(self):
        self.assertEqual(validate_signal(self.run,self.repo,"owner",123),self.sha)
        for patch in ({"workflow_id":4},{"head_branch":"main"},{"event":"workflow_run"},{"run_attempt":2},{"actor":{"login":"bot"}},{"head_repository":{"full_name":"fork/repo"}},{"conclusion":"failure"},{"path":"other.yml"}):
            with self.assertRaises(ValueError):validate_signal({**self.run,**patch},self.repo,"owner",123)
    def test_reserve_claim_and_rate_limit(self):
        for i in range(DAILY_LIMIT):
            d={**self.d,"id":format(i,"032x"),"signal_sha":self.sha}
            self.assertTrue(reserve(self.state,d,self.now))
            self.assertFalse(reserve(self.state,d,self.now))
            with self.assertRaises(ValueError):claim(self.state,d["id"],"audit",100,self.now)
            claim(self.state,d["id"],"develop",100,self.now)
            with self.assertRaises(ValueError):claim(self.state,d["id"],"develop",101,self.now)
        self.assertFalse(reserve(self.state,{**self.d,"signal_sha":self.sha},self.now))
    def test_expired_claim_rejected_same_day(self):
        d={**self.d,"signal_sha":self.sha}
        self.assertTrue(reserve(self.state,d,self.now))
        with self.assertRaises(ValueError):claim(self.state,d["id"],"develop",100,self.now+dt.timedelta(hours=2))
    def test_route_persists_before_dispatch(self):
        calls=[]
        def fetch(p):
            if p.startswith("actions/"):return {"id":123}
            if p.startswith("commits/"):return {"sha":self.sha,"parents":[{}],"files":[{"filename":"dispatcher-command.json"}]}
            return {"type":"file","size":200,"encoding":"base64","content":base64.b64encode(json.dumps(self.d).encode()).decode()}
        def save(): calls.append("saved")
        def dispatch(target,nonce):
            self.assertEqual(calls,["saved"])
            self.assertEqual(target,"demoncore-development.yml")
            self.assertEqual(nonce,self.d["id"])
            calls.append("dispatched")
        self.assertTrue(route({"workflow_run":self.run},self.repo,"owner",self.state,self.now,fetch,save,dispatch))
        self.assertFalse(route({"workflow_run":self.run},self.repo,"owner",self.state,self.now,fetch,save,dispatch))
        self.assertEqual(calls,["saved","dispatched"])
    def test_failed_save_does_not_dispatch(self):
        def fetch(p):
            if p.startswith("actions/"):return {"id":123}
            if p.startswith("commits/"):return {"sha":self.sha,"parents":[{}],"files":[{"filename":"dispatcher-command.json"}]}
            return {"type":"file","size":200,"encoding":"base64","content":base64.b64encode(json.dumps(self.d).encode()).decode()}
        def save(): raise RuntimeError("state write failed")
        def dispatch(*args): self.fail("must not dispatch")
        with self.assertRaises(RuntimeError):route({"workflow_run":self.run},self.repo,"owner",self.state,self.now,fetch,save,dispatch)
    def test_mixed_commit_rejected(self):
        def fetch(p):
            if p.startswith("actions/"):return {"id":123}
            return {"sha":self.sha,"parents":[{}],"files":[{"filename":"dispatcher-command.json"},{"filename":"dispatcher/evil.py"}]}
        with self.assertRaises(ValueError):route({"workflow_run":self.run},self.repo,"owner",self.state,self.now,fetch,lambda:self.fail("save"),lambda *a:self.fail("dispatch"))

if __name__=="__main__":unittest.main()
