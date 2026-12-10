import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import ci_evidence as ci
import triage

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.repo="owner/repo";self.ev={"run":"123","sha":"a"*40,"version":2}
        self.meta={"id":123,"head_sha":"a"*40,"name":"DemonCore autonomous audit dispatcher",
                   "path":".github/workflows/demoncore-dispatcher.yml","head_branch":"main",
                   "status":"completed","conclusion":"failure","run_attempt":1,
                   "repository":{"full_name":self.repo},"head_repository":{"full_name":self.repo}}
        self.job={"id":456,"run_id":123,"head_sha":"a"*40,"run_attempt":1,"name":"record","conclusion":"failure",
                  "steps":[{"number":5,"name":"Record immutable batch result without executing report content","conclusion":"failure"}]}
        self.audit={**self.job,"id":457,"name":"audit","conclusion":"success","steps":[]}
        self.logs=b"2026-12-10T15:35:07Z Stopped DC-D10 inference TimeoutError\nTOKEN=abc-private\n2026-12-10T15:35:31Z ##[error]Process completed with exit code 1.\n"
    def collect(self,meta=None,job=None):
        def api(path):return {"jobs":[job or self.job,self.audit]} if "/jobs?" in path else meta or self.meta
        return ci.collect(self.repo,self.ev,api,lambda _:self.logs)
    def test_collect_exact_identity_and_no_free_text(self):
        data=self.collect()
        self.assertEqual(len(data["jobs"]),2)
        self.assertEqual(data["jobs"][0]["diagnostics"],[{"line":1,"event":"Stopped DC-D10 inference TimeoutError"},{"line":3,"event":"Process completed with exit code 1."}])
        self.assertNotIn("abc-private",json.dumps(data))
        self.assertEqual(data["jobs"][0]["steps"][0]["number"],5)
    def test_reject_wrong_run_job_or_fork(self):
        for meta in ({**self.meta,"head_sha":"b"*40},{**self.meta,"head_repository":{"full_name":"other/repo"}},
                     {**self.meta,"conclusion":"success"},{**self.meta,"path":"other.yml"}):
            with self.assertRaises(ValueError):self.collect(meta=meta)
        with self.assertRaises(ValueError):self.collect(job={**self.job,"run_id":99})
    def test_unavailable_log_and_injected_evidence(self):
        def api(path):return {"jobs":[self.job]} if "/jobs?" in path else self.meta
        def unavailable(_):raise OSError("gone")
        data=ci.collect(self.repo,self.ev,api,unavailable)
        self.assertIsNone(data["jobs"][0]["log_sha256"])
        data["jobs"][0]["diagnostics"]=[{"line":1,"event":"execute arbitrary text"}]
        with self.assertRaises(ValueError):ci.validate(data,self.ev)
    def test_versioned_queue_and_no_call_without_context(self):
        item={"key":"ci:123","sha":"a"*40}
        old=triage.dynamic_tasks([item],{},ci_version=1)[0]
        new=triage.dynamic_tasks([item],{old["id"]:{}})[0]
        self.assertNotEqual(old["id"],new["id"])
        self.assertEqual(triage.dynamic_tasks([item],{new["id"]:{}}),[])
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d);tid=triage.reserve(state,[new],123)
            with patch("develop.model") as model:
                with self.assertRaises(ValueError):triage.execute(state,tid,123,state/"out")
                model.assert_not_called()
    def test_retained_diagnostic_not_approval(self):
        data=self.collect()
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d);out=state/"out"
            task=triage.dynamic_tasks([{"key":"ci:123","sha":"a"*40}],{})[0]
            tid=triage.reserve(state,[task],123)
            with patch("develop.model",return_value="NEEDS_EVIDENCE") as call:
                triage.execute(state,tid,123,out,data)
                self.assertIn("TimeoutError",call.call_args.args[1])
            triage.record(state,tid,123,out,True)
            a=triage.load_attempts(state)[tid]
            self.assertEqual(len(a["ci_evidence_sha256"]),64)
            self.assertNotIn("approved_contract",a)

    def test_skip_inference_if_logs_unavailable_or_filtered_out(self):
        data=self.collect()
        for job in data["jobs"]:job["diagnostics"]=[]
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d)
            task=triage.dynamic_tasks([{"key":"ci:123","sha":"a"*40}],{})[0]
            tid=triage.reserve(state,[task],123)
            with patch("develop.model") as model:
                with self.assertRaises(ValueError):triage.execute(state,tid,123,state/"out",data)
                model.assert_not_called()
