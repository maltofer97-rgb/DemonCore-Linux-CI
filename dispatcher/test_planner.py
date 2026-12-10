import unittest
from planner import plan
class PlannerTests(unittest.TestCase):
    def rows(self, result):return {x["id"]:x for x in result["tasks"]}
    def test_evidence_dependency_priority(self):
        r=plan({"DC-D02","DC-D05","DC-D06"},{},{"A001"},[])
        rows=self.rows(r)
        self.assertEqual(rows["A004"]["state"],"waiting_dependency")
        self.assertEqual(rows["A005"]["state"],"ready")
        self.assertEqual(rows["A007"]["state"],"ready")
        self.assertEqual(rows["A006"]["state"],"waiting_evidence")
        self.assertLess([x["id"] for x in r["tasks"]].index("A007"),[x["id"] for x in r["tasks"]].index("A005"))
    def test_no_repeat_and_single_retry(self):
        a={"A001":{"state":"stopped","propose":"success","test":"failure","failure_kind":"test_failure"}}
        rows=self.rows(plan(set(),a,set(),[]))
        self.assertEqual(rows["A001R1"]["state"],"ready")
        a["A001R1"]={"state":"stopped"}
        rows=self.rows(plan(set(),a,set(),[]))
        self.assertNotIn("A001R1",rows)
        self.assertEqual(rows["A001"]["state"],"retry_exhausted")
    def test_invalid_candidate_retry_once(self):
        a={"A007":{"state":"stopped","propose":"failure","failure_kind":"invalid_candidate"}}
        self.assertEqual(self.rows(plan({"DC-D05"},a,set(),[]))["A007R1"]["state"],"ready")
        a["A007R1"]={"state":"stopped"}
        self.assertEqual(self.rows(plan({"DC-D05"},a,set(),[]))["A007"]["state"],"retry_exhausted")
    def test_no_retry_ambiguous(self):
        rows=self.rows(plan(set(),{"A001":{"state":"reserved"}},set(),[]))
        self.assertNotIn("A001R1",rows)
        self.assertEqual(rows["A001"]["state"],"reserved_or_blocked")
    def test_publish_block(self):
        a={"A001":{"state":"stopped","propose":"success","test":"success","review":"success","publish":"failure"}}
        r=plan(set(),a,set(),[])
        self.assertTrue(r["publication_blocked"])
        self.assertEqual(self.rows(r)["A002"]["state"],"waiting_publication")
        r=plan(set(),a,{"A001"},[])
        self.assertFalse(r["publication_blocked"])
        self.assertEqual(self.rows(r)["A002"]["state"],"ready")
    def test_ci_triage_deduplicated(self):
        f={"workflowName":"Living World SQL transaction tests","headBranch":"integration/living-world-signals","status":"completed","conclusion":"failure","databaseId":123,"headSha":"abc"}
        r=plan({"DC-D01"},{},set(),[f,f,{**f,"headBranch":"untrusted"}])
        self.assertEqual([x["key"] for x in r["triage"]],["ci:123","report:DC-D01"])
if __name__=="__main__":unittest.main()
