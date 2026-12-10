import datetime as dt
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import triage
from planner import plan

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
    def test_reserve_once_and_daily_limit(self):
        rows=self.rows(8)
        ids=[triage.reserve(self.state,rows,i,self.now) for i in range(6)]
        self.assertEqual(len(set(ids[:4])),4)
        self.assertEqual(ids[4:],["",""])
        self.assertEqual(len(triage.load_attempts(self.state)),4)
        self.assertTrue(triage.reserve(self.state,rows,8,self.now+dt.timedelta(days=1)))
    def test_reservation_contract_and_run(self):
        tid=triage.reserve(self.state,self.rows(),123,self.now)
        p,a=triage.reservation(self.state,tid,123)
        with self.assertRaises(ValueError):triage.reservation(self.state,tid,124)
        a["task"]["agent"]="Other"
        p.write_text(json.dumps(a))
        with self.assertRaises(ValueError):triage.reservation(self.state,tid,123)
    def test_sentinel_call_and_record_no_retry(self):
        tid=triage.reserve(self.state,self.rows(),123,self.now)
        out=self.state/"artifact"
        with patch("develop.model",return_value="NEEDS_EVIDENCE") as call:
            triage.execute(self.state,tid,123,out)
            self.assertEqual(call.call_args.args[0],"minimax-m3")
            self.assertIn("Only trusted event metadata",call.call_args.args[1])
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
            with self.assertRaises(RuntimeError):triage.execute(self.state,tid,123,out)
        self.assertFalse(out.exists())
        self.assertEqual(triage.reserve(self.state,self.rows(),124,self.now),"")

if __name__=="__main__":unittest.main()
