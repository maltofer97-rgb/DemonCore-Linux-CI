import json
import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import audit
import develop
import planner
import triage

class ReleaseTests(unittest.TestCase):
    def test_quota_fail_closed(self):
        good={w:{"status":"ok","percent":1} for w in ("rolling","weekly","monthly")}
        self.assertEqual(develop.validate_meters(good),{w:1.0 for w in good})
        for invalid in (10,-1,float("nan"),float("inf"),True,"invalid"):
            with self.subTest(invalid=invalid),self.assertRaises((RuntimeError,ValueError)):
                develop.validate_meters({**good,"weekly":{"status":"ok","percent":invalid}})
        with self.assertRaises(RuntimeError):
            develop.validate_meters({**good,"monthly":{"status":"error","percent":1}})
        with self.assertRaises(KeyError):
            develop.validate_meters({"rolling":good["rolling"]})
    def test_audit_reservation_survives_lost_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d)
            t,entries,batch=audit.select(state)
            env={"STATE_DIR":d,"GITHUB_OUTPUT":str(state/"output"),"GITHUB_RUN_ID":"123"}
            import adaptive_budget as budget
            env["GO_BUDGET_SNAPSHOT"]=json.dumps(budget.snapshot({w:0 for w in budget.WINDOWS},"123"))
            with patch.dict(os.environ,env):
                audit.reserve()
            reservation=json.loads((state/"dispatcher/audit-attempts"/(batch+".json")).read_text())
            self.assertEqual(reservation["task"],t)
            self.assertEqual(reservation["entries"],entries)
            self.assertNotEqual(audit.select(state)[2],batch)
    def test_failed_retry_publication_blocks_all_work(self):
        attempts={"A001R1":{"state":"stopped","publish":"failure","review":"success","test":"success","propose":"success"}}
        q=planner.plan(set(),attempts,set(),[])
        self.assertTrue(q["publication_blocked"])
        self.assertIn("publish:A001R1",{r["key"] for r in q["triage"]})
        self.assertFalse(planner.plan(set(),attempts,{"A001R1"},[])["publication_blocked"])
    def test_catalog_paths_and_cycles(self):
        t={"id":"A100","file":"x","depends":["A101"]}
        for other in ({"id":"A100","file":"y"}, {"id":"A101","file":"x"}, {"id":"A101","file":"y","depends":["A100"]}):
            with patch("planner.read",side_effect=[[t],[other]]):
                with self.assertRaises(ValueError): planner.catalog()
    def test_alternate_preprocessing_rejected(self):
        for header in ("#pragma once\n%:include <cstdlib>\n","#pragma once\n??=include <cstdlib>\n","#pragma once\n"+chr(92)+"\n#include <cstdint>\n"):
            with self.assertRaises(ValueError):develop.validate(header)
    def test_report_digest_and_manifest_validation(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d);batch="a"*24
            p=state/"dispatcher/results"/batch;p.mkdir(parents=True)
            raw=b"Original evidence"
            report=p/"DC-D10.md";report.write_bytes(raw)
            m={"batch":batch,"core":audit.CORE,"bots":audit.BOTS,"complete":True,"results":[{"id":"DC-D10","status":"review_required","billing_source":"go-plus","cost":0,"source_context_sha256":"b"*64,"report_sha256":hashlib.sha256(raw).hexdigest()}]}
            (p/"manifest.json").write_text(json.dumps(m))
            self.assertIsNotNone(triage.report_evidence(state,"DC-D10"))
            report.write_bytes(b"Changed")
            self.assertIsNone(triage.report_evidence(state,"DC-D10"))
            report.write_bytes(raw)
            m["complete"]=False
            (p/"manifest.json").write_text(json.dumps(m))
            self.assertIsNone(triage.report_evidence(state,"DC-D10"))


    def test_unverified_or_paid_report_never_admitted(self):
        import hashlib
        raw=b"fixture"
        row={"status":"review_required","billing_source":"go-plus","cost":0,
             "report_sha256":hashlib.sha256(raw).hexdigest(),"source_context_sha256":"b"*64}
        self.assertTrue(triage.verified_report(row,raw))
        for key in ("billing_source","cost","report_sha256","source_context_sha256"):
            self.assertFalse(triage.verified_report({k:v for k,v in row.items() if k!=key},raw))
        for cost in (False,0.01,None,"0"):
            self.assertFalse(triage.verified_report({**row,"cost":cost},raw))
        self.assertFalse(triage.verified_report({**row,"billing_source":"balance"},raw))
        self.assertFalse(triage.verified_report(row,b"modified"))

if __name__=="__main__":unittest.main()
