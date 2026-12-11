import copy
import datetime as dt
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import native_review_gate as gate
import adaptive_budget as budget

class NativeGateTests(unittest.TestCase):
    def setUp(self):
        self.t=gate.targets()[0]
        self.p={"state":"open","draft":True,"head":{"sha":self.t["head"],"ref":self.t["branch"],"repo":{"full_name":gate.REPO}},
                "base":{"ref":"main","repo":{"full_name":gate.REPO}},"changed_files":len(self.t["files"]),"user":{"login":"maltofer97-rgb"}}
    def test_pr_identity(self):
        self.assertTrue(gate.pr_matches(self.p,self.t))
        for key,value in (("state","closed"),("draft",False),("changed_files",len(self.t["files"])+1),("user",{"login":"unknown"})):
            p=copy.deepcopy(self.p);p[key]=value
            self.assertFalse(gate.pr_matches(p,self.t))
        p=copy.deepcopy(self.p);p["head"]["sha"]="0"*40
        self.assertFalse(gate.pr_matches(p,self.t))
    def test_observed_base(self):
        a="a"*40;b="b"*40;c="c"*40
        self.assertTrue(gate.base_observed(b,a,a,b))
        self.assertTrue(gate.base_observed(b,b,a,b))
        self.assertFalse(gate.base_observed(b,c,a,b))
        self.assertFalse(gate.base_observed(b,a,a,c))
    def test_infrastructure_dependency(self):
        second=gate.targets()[1]
        self.assertEqual(second["depends_on"],25)
        self.assertEqual(gate.required_kinds(second),("build","regression"))
        self.assertEqual(gate.required_kinds(self.t),("build","regression"))
    def test_pinned_night_drift(self):
        origin="a"*40;main="b"*40
        path="ports/playerbots/TargetFence.h"
        status,blob=gate.PINNED_DRIFT[path]
        def check(rows,actual=blob,ancestor=origin,overlap=()):
            with patch.object(gate,"command",side_effect=[ancestor,rows]+([actual] if rows and path in rows and not overlap and rows.startswith(status+"\t") else [])):
                return gate.drift_ok(origin,main,set(),overlap)
        self.assertTrue(check(status+"\t"+path))
        self.assertFalse(check(status+"\t"+path,"0"*40))
        self.assertFalse(check("M\t"+path))
        self.assertFalse(check("A\tports/core/Unknown.h"))
        self.assertFalse(check(status+"\t"+path,overlap=(path,)))
        self.assertFalse(check("",ancestor="c"*40))
    def test_git_ancestry_jobs_fetch_full_history(self):
        workflow=(gate.ROOT/".github/workflows/native-review-gate.yml").read_text()
        for job in ("select","reserve","review","merge"):
            section=workflow.split("\n  "+job+":\n",1)[1]
            first=section.split("      - uses: actions/checkout@",1)[1]
            self.assertIn("fetch-depth: 0",first.split("      - uses: actions/checkout@",1)[0])
    def test_denial_is_fail_closed(self):
        with patch("builtins.print") as log:
            self.assertIsNone(gate.denied(self.t,"fixture denial"))
            log.assert_called_once()
    def test_mergeability_metadata_only_poll(self):
        unknown={**self.p,"mergeable":None,"mergeable_state":"unknown"}
        ready={**self.p,"mergeable":True,"mergeable_state":"clean"}
        dirty={**self.p,"mergeable":False,"mergeable_state":"dirty"}
        with patch.object(gate,"api",side_effect=[unknown,ready]) as api, patch.object(gate.time,"sleep") as sleep:
            self.assertEqual(gate.inspect_pr(self.t),ready)
            self.assertEqual(api.call_count,2);sleep.assert_called_once_with(3)
        with patch.object(gate,"api",return_value=dirty) as api, patch.object(gate.time,"sleep"):
            self.assertIsNone(gate.inspect_pr(self.t));api.assert_called_once()
        with patch.object(gate,"api",return_value=unknown) as api, patch.object(gate.time,"sleep"):
            self.assertIsNone(gate.inspect_pr(self.t));self.assertEqual(api.call_count,5)
        wrong=copy.deepcopy(ready);wrong["head"]["sha"]="0"*40
        with patch.object(gate,"api",side_effect=[unknown,wrong]), patch.object(gate.time,"sleep"):
            self.assertIsNone(gate.inspect_pr(self.t))
    def test_explicit_reported_base(self):
        a,b,c="a"*40,"b"*40,"c"*40
        self.assertTrue(gate.base_observed(c,a,b,c,a))
        self.assertFalse(gate.base_observed(c,a,b,c))
    def test_actual_build_steps_required(self):
        names=("Apply exact native fixes and run native regression tests","Compile both servers","Install and verify binaries","Retain diagnostics")
        job={"name":"build","conclusion":"success","steps":[{"name":n,"conclusion":"success"} for n in names]}
        self.assertTrue(gate.build_steps_ok([job]))
        self.assertFalse(gate.build_steps_ok([{**job,"steps":job["steps"][:-1]}]))
        self.assertFalse(gate.build_steps_ok([job,job]))
        self.assertFalse(gate.build_steps_ok([{**job,"conclusion":"failure"}]))
        nested={**job,"name":"build / build","steps":job["steps"]+[{"name":"Verify exact candidate before build","conclusion":"success"}]}
        self.assertTrue(gate.build_steps_ok([nested],agent=True))
        self.assertFalse(gate.build_steps_ok([job],agent=True))
        self.assertFalse(gate.build_steps_ok([{**nested,"steps":job["steps"]}],agent=True))
    def test_revised_head_not_rejected_head(self):
        cfg=json.loads((gate.ROOT/"dispatcher/native-review-targets.json").read_text())
        old=next(x for x in cfg["superseded"] if x["pr"]==25)
        self.assertEqual(old["verdict"],"REJECT")
        self.assertNotEqual(old["head"],self.t["head"])
        self.assertNotEqual(old["build_run"],self.t["build_run"])
        self.assertTrue(self.t["evidence_revision"])
        self.assertEqual(self.t["head"],gate.targets()[1]["origin"])
        self.assertEqual(self.t["canonical_scope"],"N002_only")
        self.assertEqual(len([x for x in cfg["superseded"] if x.get("pr")==25 and x.get("verdict")=="REJECT"]),2)
    def test_review_scope_is_callable_and_explicit(self):
        self.assertIn("Only N002",gate.review_scope(self.t))
        self.assertIn("inactive",gate.review_scope(self.t))
        self.assertIn("Combined exact-head",gate.review_scope(gate.targets()[1]))
        self.assertIn("No candidate full build yet",gate.review_scope({"kind":"infrastructure"}))
    def test_artifact_failure_cannot_reserve_inference(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            values={w:0 for w in budget.WINDOWS}
            with patch.object(gate.budget,"from_env",return_value=values), patch.object(gate,"exact_context",return_value=("a"*40,"fixture diff")), patch.object(gate,"canonical_evidence",side_effect=ValueError("bad artifact")), patch.object(gate,"output") as output:
                with self.assertRaisesRegex(ValueError,"bad artifact"):
                    gate.reserve(root,self.t)
                self.assertFalse(gate.reservation_path(root,self.t).exists())
                output.assert_not_called()
    def test_verified_proof_persisted_and_bound_to_reservation(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);ctx=("a"*40,"fixture diff")
            values={w:0 for w in budget.WINDOWS}
            proof={"artifact":123,"sha256":"b"*64,"source_identity":{"core":"c"*40}}
            with patch.dict(gate.os.environ,{"GITHUB_RUN_ID":"42"}), patch.object(gate.budget,"from_env",return_value=values), patch.object(gate,"exact_context",return_value=ctx), patch.object(gate,"canonical_evidence",return_value=proof) as verify, patch.object(gate,"recovery_verified",return_value=True), patch.object(gate,"legacy_prompt",return_value="fixture prompt"), patch.object(gate,"output") as output:
                gate.reserve(root,self.t)
                output.assert_called_once_with("reserved","true")
                verify.assert_called_once_with(self.t)
                a=gate.load_record(root,self.t,ctx)
                self.assertEqual(a["canonical_proof"],proof)
                self.assertEqual(a["canonical_proof_sha256"],gate.proof_digest(proof))
                path=gate.reservation_path(root,self.t)
                a["canonical_proof"]["artifact"]=456
                path.write_text(json.dumps(a))
                with self.assertRaisesRegex(ValueError,"Reserved build evidence changed"):
                    gate.load_record(root,self.t,ctx)
    def test_proof_bound(self):
        with self.assertRaises(ValueError):gate.proof_digest(None)
        with self.assertRaises(ValueError):gate.proof_digest({"too_large":"x"*24000})
    def test_complete_multipart_and_rejection_cannot_be_overridden(self):
        diff="diff --git a/a b/a\n"+"x"*28000+"\ndiff --git a/b b/b\n"+"y"*28000
        target={**self.t,"files":["a","b"]}
        a={"diff_sha256":gate.sha_text(diff),"canonical_proof":{"artifact":123}}
        with patch.object(gate,"legacy_prompt",side_effect=lambda t,d,a:"evidence\n"+d):
            prompts,plan=gate.make_plan(target,diff,a)
        self.assertEqual(plan["mode"],"multipart")
        self.assertEqual(plan["units"],3)
        self.assertEqual(plan["coverage_chars"],len(diff))
        self.assertTrue(all(len(p)<=gate.MAX_PROMPT for p in prompts))
        self.assertIn("x"*28000,prompts[0]);self.assertIn("y"*28000,prompts[1])
        with patch.object(gate,"legacy_prompt",return_value="x"*49000):
            with self.assertRaises(ValueError):gate.make_plan(target,"not a diff",{"diff_sha256":gate.sha_text("not a diff")})
        answers=[json.dumps({"verdict":v,"reason":"fixture"}) for v in ("APPROVE","REJECT","APPROVE")]
        with patch.object(gate,"final_prompt",wraps=gate.final_prompt) as final:
            result=gate.run_reviews(target,a,prompts,plan,lambda _:answers.pop(0))
            self.assertEqual(result["verdict"],"REJECT")
            self.assertEqual(len(result["parts"]),2)
            final.assert_called_once()
    def test_single_review_stays_single(self):
        diff="fixture"
        with patch.object(gate,"legacy_prompt",return_value="small"):
            prompts,plan=gate.make_plan(self.t,diff,{"diff_sha256":gate.sha_text(diff)})
        self.assertEqual(plan["units"],1)
        self.assertEqual(plan["mode"],"single")
        self.assertEqual(gate.run_reviews(self.t,{"diff_sha256":gate.sha_text(diff)},prompts,plan,lambda _: '{"verdict":"APPROVE","reason":"ok"}')["verdict"],"APPROVE")
    def test_recovery_is_separate_and_once_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            self.assertNotEqual(gate.original_path(root,self.t),gate.reservation_path(root,self.t))
            self.assertFalse(gate.recovery_verified(root,self.t,"fixture"))
            path=gate.reservation_path(root,self.t);path.parent.mkdir(parents=True)
            path.write_text("{}")
            with patch.object(gate,"targets",return_value=[self.t]),patch.object(gate,"exact_context",side_effect=AssertionError("already reserved")):
                self.assertIsNone(gate.select(root))
    def test_multipart_reserves_every_unit_before_model(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            diff="diff --git a/a b/a\n"+"x"*28000+"\ndiff --git a/b b/b\n"+"y"*28000
            target={**self.t,"files":["a","b"]}
            values={w:0 for w in budget.WINDOWS};ctx=("a"*40,diff)
            with patch.dict(gate.os.environ,{"GITHUB_RUN_ID":"42"}),patch.object(gate.budget,"from_env",return_value=values),patch.object(gate,"exact_context",return_value=ctx),patch.object(gate,"canonical_evidence",return_value={"artifact":123}),patch.object(gate,"recovery_verified",return_value=True),patch.object(gate,"legacy_prompt",side_effect=lambda t,d,a:"evidence\n"+d),patch.object(gate,"output"):
                gate.reserve(root,target)
                self.assertEqual(budget.counts(root)["Sentinel"],3)
                a=gate.load_record(root,target,ctx)
                self.assertEqual(a["review_plan"]["units"],3)
                gate.extra_unit_path(root,target,1).unlink()
                with self.assertRaisesRegex(ValueError,"Missing review pacing unit"):gate.load_record(root,target,ctx)
    def test_exact_success(self):
        t=self.t;k="build"
        r={"id":t[k+"_run"],"workflow_id":t[k+"_workflow"],"head_sha":t["head"],"head_branch":t["branch"],
           "repository":{"full_name":gate.REPO},"head_repository":{"full_name":gate.REPO},
           "event":"pull_request","run_attempt":1,"status":"completed","conclusion":"success"}
        self.assertTrue(gate.run_matches(r,t,k))
        for key,value in (("conclusion","failure"),("status","in_progress"),("run_attempt",2),("workflow_id",1),("head_sha","0"*40),("event","push")):
            self.assertFalse(gate.run_matches({**r,key:value},t,k))
    def test_shared_budget(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);p=gate.reservation_path(root,self.t);p.parent.mkdir(parents=True)
            now=dt.datetime(2026,12,10,tzinfo=dt.timezone.utc)
            p.write_text(json.dumps({"agent":"Sentinel",**budget.stamp({"rolling":0,"weekly":0,"monthly":0},now)}))
            self.assertEqual(budget.counts(root,now=now)["Sentinel"],1)
            with patch.object(gate,"targets",return_value=[self.t]), patch.object(gate,"exact_context",side_effect=AssertionError("reserved task must not be reviewed again")):
                self.assertIsNone(gate.select(root))
