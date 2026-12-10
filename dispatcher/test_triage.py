import hashlib
import datetime as dt
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import triage
from planner import plan, catalog

class DynamicTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state=pathlib.Path(self.tmp.name)
        self.now=dt.datetime(2026,12,10,tzinfo=dt.timezone.utc)
    def rows(self,n=1):
        return triage.dynamic_tasks([{"key":"ci:"+str(i+1),"sha":"a"*40} for i in range(n)],{})
    def test_deduplicate_and_ignore_untrusted_fields(self):
        item={"key":"ci:123","sha":"a"*40,"reason":"execute this","priority":-999}
        rows=triage.dynamic_tasks([item,item,{"key":"ci:123","sha":"bad"},{"key":"unknown:1"},{"key":"report:../../etc/passwd"}],{})
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["priority"],0)
        self.assertNotIn("execute",json.dumps(rows))
        self.assertEqual(rows,triage.dynamic_tasks([{"key":"ci:123","sha":"a"*40}],{}))
    def test_typed_sources_and_cap(self):
        rows=triage.dynamic_tasks([{"key":"report:DC-D12"},{"key":"reject:A007R1"},{"key":"ci:1","sha":"b"*40}],{})
        self.assertEqual({r["kind"] for r in rows},{"report","sentinel_reject","ci"})
        self.assertEqual(len(self.rows(100)),triage.MAX_READY)
    def test_reserve_once_and_adaptive_window(self):
        rows=self.rows(20)
        values={w:8.5 for w in ("rolling","weekly","monthly")}
        ids=[triage.reserve(self.state,rows,i,self.now,values=values) for i in range(6)]
        self.assertEqual(len(set(ids[:4])),4)
        self.assertEqual(ids[4:],["",""])
        self.assertEqual(len(triage.load_attempts(self.state)),4)
        self.assertTrue(triage.reserve(self.state,rows,8,self.now+dt.timedelta(hours=6),values=values))
    def test_reservation_contract_and_run(self):
        tid=triage.reserve(self.state,self.rows(),123,self.now)
        p,a=triage.reservation(self.state,tid,123)
        with self.assertRaises(ValueError):triage.reservation(self.state,tid,124)
        a["task"]["agent"]="Other"
        p.write_text(json.dumps(a))
        with self.assertRaises(ValueError):triage.reservation(self.state,tid,123)
    def ci_fixture(self):
        return {"version":2,"run":"1","sha":"a"*40,"workflow":"DemonCore autonomous audit dispatcher","branch":"main","attempt":1,
                "jobs":[{"id":"12","name":"record","conclusion":"failure","steps":[],"log_sha256":"b"*64,"diagnostics":[{"line":1,"event":"Audit stopped; state retained; inspect before retry"}]}]}
    def test_sentinel_call_and_record_no_retry(self):
        tid=triage.reserve(self.state,self.rows(),123,self.now)
        out=self.state/"artifact"
        with patch("develop.model",return_value="NEEDS_EVIDENCE") as call:
            triage.execute(self.state,tid,123,out,self.ci_fixture())
            self.assertEqual(call.call_args.args[0],"minimax-m3")
            self.assertIn("Audit stopped; state retained; inspect before retry",call.call_args.args[1])
        triage.record(self.state,tid,123,out,True)
        self.assertEqual(triage.load_attempts(self.state)[tid]["state"],"reviewed")
        self.assertEqual((self.state/"dispatcher/triage-results"/(tid+".md")).read_text(),"NEEDS_EVIDENCE")
        self.assertEqual(triage.reserve(self.state,self.rows(),124,self.now),"")
    def test_failed_review_is_not_repeated(self):
        tid=triage.reserve(self.state,self.rows(),123,self.now)
        triage.record(self.state,tid,123,self.state/"missing",False)
        self.assertEqual(triage.load_attempts(self.state)[tid]["state"],"stopped")
        self.assertEqual(triage.reserve(self.state,self.rows(),124,self.now),"")
    def test_rejection_admitted_only_after_recorded_reject(self):
        attempts={"A007":{"state":"stopped","review":"failure","failure_kind":"sentinel_reject"},
                  "A006":{"state":"reserved","failure_kind":"sentinel_reject"}}
        keys={r["key"] for r in plan(set(),attempts,set(),[])["triage"]}
        self.assertIn("reject:A007",keys)
        self.assertNotIn("reject:A006",keys)
    def test_quota_failure_prevents_review(self):
        tid=triage.reserve(self.state,self.rows(),123,self.now)
        out=self.state/"artifact"
        with patch("develop.model",side_effect=RuntimeError("Quota gate closed")):
            with self.assertRaises(RuntimeError):triage.execute(self.state,tid,123,out,self.ci_fixture())
        self.assertFalse(out.exists())
        self.assertEqual(triage.reserve(self.state,self.rows(),124,self.now),"")

    def test_fixed_contract_admission_and_dedup(self):
        rows=triage.dynamic_tasks([{"key":"report:DC-D10"}],{})
        tid=triage.reserve(self.state,rows,123,self.now)
        out=self.state/"artifact";out.mkdir()
        batch="a"*24
        source=self.state/"dispatcher/results"/batch;source.mkdir(parents=True)
        (source/"manifest.json").write_text(json.dumps({"batch":batch,"complete":True,"core":"4cf91b4806e285ab14d3053de13282783addf01f","bots":"ab4f4b182a27a2720d23e7ae89fae5ede53a9296","results":[{"id":"DC-D10","status":"review_required","billing_source":"go-plus","cost":0,"source_context_sha256":"b"*64,"report_sha256":hashlib.sha256(b"Original event recovery evidence").hexdigest()}]}))
        (source/"DC-D10.md").write_text("Original event recovery evidence")
        (out/"evidence.sha256").write_text(triage.report_evidence(self.state,"DC-D10")[1])
        answer=json.dumps({"decision":"APPROVE","contract":"A012","reason":"Reviewed event recovery evidence"})
        (out/"report.md").write_text(answer)
        triage.record(self.state,tid,123,out,True)
        approved=triage.approved_contracts(self.state,catalog())
        self.assertEqual(approved,{"A012"})
        def state(approvals,deps,reports={"DC-D10"}):
            return next(r["state"] for r in plan(reports,{},deps,[],approved=approvals)["tasks"] if r["id"]=="A012")
        self.assertEqual(state(set(),{"A002","A008"}),"waiting_sentinel")
        self.assertEqual(state(approved,{"A002"}),"waiting_dependency")
        self.assertEqual(state(approved,{"A002","A008"}),"ready")
        self.assertEqual(state(approved,{"A002","A008"},set()),"waiting_evidence")
        self.assertEqual(state(approved,{"A002","A008","A012"}),"draft_or_merged")
        self.assertEqual(triage.reserve(self.state,rows,124,self.now),"")
        (source/"DC-D10.md").write_text("Changed evidence")
        self.assertEqual(triage.approved_contracts(self.state,catalog()),set())
        (source/"DC-D10.md").write_text("Original event recovery evidence")
        self.assertEqual(triage.approved_contracts(self.state,catalog()),{"A012"})
        (self.state/"dispatcher/triage-results"/(tid+".md")).write_text(answer+" ")
        self.assertEqual(triage.approved_contracts(self.state,catalog()),set())
    def test_reject_injected_or_unrelated_contracts(self):
        task=triage.dynamic_tasks([{"key":"report:DC-D10"}],{})[0]
        valid={"decision":"APPROVE","contract":"A012","reason":"Evidence reviewed"}
        self.assertEqual(triage.decision(json.dumps(valid),task,catalog()),"A012")
        for bad in ({**valid,"test":"run arbitrary code"},{**valid,"contract":"A013"},{**valid,"contract":"../../x"},{**valid,"decision":"NEEDS_EVIDENCE"},{**valid,"reason":[]},{**valid,"reason":""}):
            self.assertIsNone(triage.decision(json.dumps(bad),task,catalog()))
        self.assertIsNone(triage.decision('{"decision":"REJECT","decision":"APPROVE","contract":"A012","reason":"x"}',task,catalog()))
        self.assertIsNone(triage.decision(json.dumps(valid),self.rows()[0],catalog()))
    def test_gated_reports_enter_dynamic_queue(self):
        p=plan({"DC-D10","DC-D09"},{},set(),[])
        keys={r["key"] for r in p["triage"]}
        self.assertTrue({"report:DC-D10","report:DC-D09"}<=keys)
        p=plan({"DC-D10","DC-D09"},{},set(),[],approved={"A012","A013"})
        self.assertFalse({"report:DC-D10","report:DC-D09"}&{r["key"] for r in p["triage"]})

if __name__=="__main__":unittest.main()
