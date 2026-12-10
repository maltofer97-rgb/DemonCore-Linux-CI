import hashlib
import importlib
from types import SimpleNamespace
import json
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import audit
import develop
import planner
import recover_artifacts as recovery
import triage

class CycleTests(unittest.TestCase):
    def test_recovery_to_compiled_candidate(self):
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d)/"state";state.mkdir()
            out=pathlib.Path(d)/"artifact";out.mkdir()
            batch="a"*24;run="123";repo="owner/repo"
            p=state/"dispatcher/audit-attempts";p.mkdir(parents=True)
            entries=audit.EVIDENCE["D10"]
            (p/(batch+".json")).write_text(json.dumps({"batch":batch,"run":run,"task":{"id":"DC-D10","agent":"Titan"},"entries":entries}))
            raw=b"Fixture: restore only an active matching identity and epoch, never spawn twice."
            m={"batch":batch,"core":audit.CORE,"bots":audit.BOTS,"complete":True,"results":[{"id":"DC-D10","agent":"Titan","status":"review_required","billing_source":"go-plus","cost":0,"sources":entries,"report_sha256":hashlib.sha256(raw).hexdigest(),"source_context_sha256":"b"*64}]}
            meta={"id":123,"workflow_id":447409641,"head_branch":"main","run_attempt":1,"status":"completed","repository":{"full_name":repo},"head_repository":{"full_name":repo},"head_sha":"a"*40}
            jobs=[{"name":n,"conclusion":"success"} for n in ("reserve","audit")]
            artifacts=[{"name":"demoncore-audit-reports","expired":False,"size_in_bytes":1000}]
            def api(path):
                if path.endswith("/jobs?per_page=100"):return {"jobs":jobs}
                if path.endswith("/artifacts"):return {"artifacts":artifacts}
                return meta
            def download(r,n,p):
                self.assertEqual((r,n),(run,"demoncore-audit-reports"))
                (p/"manifest.json").write_text(json.dumps(m))
                (p/"DC-D10.md").write_bytes(raw)
            with patch("develop.model",side_effect=AssertionError("Recovery must not infer")):
                self.assertTrue(recovery.recover(state,repo,api,download))
                self.assertFalse(recovery.recover(state,repo,api,download))
            self.assertTrue(triage.report_evidence(state,"DC-D10"))
            rows=planner.plan({"DC-D10"},{},{"A002","A008"},[])["triage"]
            tid=triage.reserve(state,triage.dynamic_tasks(rows,{}),124)
            answer=json.dumps({"decision":"APPROVE","contract":"A012","reason":"Fixture evidence supports exact predicate"})
            with patch("develop.model",return_value=answer) as model:
                triage.execute(state,tid,124,out)
                model.assert_called_once()
                self.assertEqual(model.call_args.args[0],"minimax-m3")
            triage.record(state,tid,124,out,True)
            approved=triage.approved_contracts(state,planner.catalog())
            self.assertEqual(approved,{"A012"})
            plan=planner.plan({"DC-D10"},{},{"A002","A008"},[],approved)
            self.assertEqual(next(t["state"] for t in plan["tasks"] if t["id"]=="A012"),"ready")
            candidate="#pragma once\n#include <cstdint>\nnamespace demoncore::living { inline bool restoreAllowed(std::uint64_t p,std::uint64_t r,std::uint64_t e,std::uint64_t c,bool a,bool s){return a&&!s&&p&&p==r&&e&&e==c;} }\n"
            build=pathlib.Path(d)/"build"
            devout=pathlib.Path(d)/"devout"
            env={"DEV_TASK":"A012","SANDBOX_DIR":str(build),"GITHUB_OUTPUT":str(pathlib.Path(d)/"output")}
            with patch.dict(os.environ,env),patch.object(develop,"OUT",devout),patch("develop.model",side_effect=[candidate,"APPROVE"]) as model:
                develop.propose()
                develop.prepare()
                # Only this hard-coded trusted test fixture is compiled here, never model output from a live call.
                subprocess.run(["g++","-std=c++17","-Wall","-Wextra","-Werror","-pedantic","-fsanitize=undefined","-fno-sanitize-recover=all",str(build/"test.cpp"),"-o",str(build/"test")],check=True,timeout=30)
                subprocess.run([str(build/"test")],check=True,timeout=5)
                develop.review()
                self.assertEqual(model.call_count,2)
                self.assertEqual(model.call_args.args[0],"minimax-m3")
            self.assertEqual(triage.reserve(state,triage.dynamic_tasks(rows,{}),125),"")
    def test_publication_is_draft_only(self):
        with patch.dict(os.environ,{"GITHUB_REPOSITORY":"owner/repo"}):
            pub=importlib.import_module("publish_candidate")
        t=planner.catalog()["A012"]
        raw="#pragma once\n#include <cstdint>\n"
        commands=[]
        def run(*args,**kwargs):
            commands.append(args)
            if args[:3]==("gh","pr","list"): return SimpleNamespace(stdout="[]",returncode=0)
            if args[:2]==("git","ls-remote"): return SimpleNamespace(stdout="",returncode=0)
            if args[:2]==("git","show"): return SimpleNamespace(stdout=raw,returncode=0)
            return SimpleNamespace(stdout="fixture",returncode=0)
        def git(*args):
            if args[:1]==("rev-parse",): return "a"*40
            if args[:1]==("rev-list",): return "a"*40+" "+"b"*40
            if args[:1]==("diff",): return "A\t"+t["file"]
            return ""
        with patch.object(pub,"run",side_effect=run),patch.object(pub,"git",side_effect=git),patch.object(pub,"load_historical",return_value=t):
            pub.publish("A012",raw)
        create=[a for a in commands if a[:3]==("gh","pr","create")]
        self.assertEqual(len(create),1)
        self.assertIn("--draft",create[0])
        self.assertNotIn("merge",create[0])
        self.assertIn("agents/A012",create[0])

    def test_owner_authorized_gated_merge(self):
        with patch.dict(os.environ,{"GITHUB_REPOSITORY":"owner/repo"}):
            pub=importlib.import_module("publish_candidate")
        base="a"*40
        head="b"*40
        repo="owner/repo"
        env={"GITHUB_ACTIONS":"true","GITHUB_REF":"refs/heads/main",
             "GITHUB_RUN_ATTEMPT":"1","GITHUB_WORKFLOW_REF":repo+"/.github/workflows/demoncore-development.yml@refs/heads/main",
             "GITHUB_SHA":base}
        pr={"state":"open","draft":True,"user":{"id":41898282},
            "head":{"sha":head,"repo":{"full_name":repo}},
            "base":{"sha":base,"ref":"main"},"commits":1,"changed_files":1,"mergeable":True}
        url="https://github.com/"+repo+"/pull/23"
        commands=[]
        def run(*args,**kwargs):
            commands.append(args)
            return SimpleNamespace(stdout='{"merged":true}',returncode=0)
        with patch.dict(os.environ,env),patch.object(pub,"REPO",repo),patch.object(pub,"run",side_effect=run),patch.object(pub,"git",return_value=base),patch.object(pub,"api",side_effect=[pr,{**pr,"draft":False}]):
            self.assertTrue(pub.gated_merge(url,head,base,base))
        self.assertIn("sha="+head,commands[-1])
        self.assertIn("PUT",commands[-1])
        for bad in ({**pr,"changed_files":2},{**pr,"mergeable":False},
                    {**pr,"head":{"sha":"c"*40,"repo":{"full_name":repo}}},
                    {**pr,"user":{"id":123}},{**pr,"base":{"sha":"c"*40,"ref":"main"}}):
            with patch.dict(os.environ,env),patch.object(pub,"REPO",repo),patch.object(pub,"run") as call,patch.object(pub,"api",return_value=bad):
                self.assertFalse(pub.gated_merge(url,head,base,base))
                call.assert_not_called()
        with patch.dict(os.environ,{**env,"GITHUB_RUN_ATTEMPT":"2"}),patch.object(pub,"REPO",repo),patch.object(pub,"api") as call:
            self.assertFalse(pub.gated_merge(url,head,base,base))
            call.assert_not_called()
        with patch.dict(os.environ,env),patch.object(pub,"REPO",repo),patch.object(pub,"run") as call,patch.object(pub,"api") as read:
            self.assertFalse(pub.gated_merge(url,head,base,"c"*40))
            call.assert_not_called()
            read.assert_not_called()
        commands.clear()
        with patch.dict(os.environ,env),patch.object(pub,"REPO",repo),patch.object(pub,"run",side_effect=run),patch.object(pub,"git",return_value="c"*40),patch.object(pub,"api",side_effect=[pr,{**pr,"draft":False},{**pr,"draft":False}]):
            self.assertFalse(pub.gated_merge(url,head,base,base))
        self.assertTrue(any("--undo" in c for c in commands))
        self.assertFalse(any("PUT" in c for c in commands))

    def test_untrusted_or_expired_run_denied(self):
        meta={"id":123,"workflow_id":447409641,"head_branch":"main","run_attempt":1,"status":"completed","repository":{"full_name":"o/r"},"head_repository":{"full_name":"o/r"},"head_sha":"a"*40}
        jobs=[{"name":n,"conclusion":"success"} for n in ("reserve","audit")]
        a={"name":"demoncore-audit-reports","expired":False,"size_in_bytes":100}
        self.assertTrue(recovery.trusted_run(meta,jobs,[a],"o/r",123,"audit"))
        for bad in ({"head_branch":"fork"},{"run_attempt":2},{"workflow_id":1},{"head_repository":{"full_name":"x/r"}}):
            self.assertFalse(recovery.trusted_run({**meta,**bad},jobs,[a],"o/r",123,"audit"))
        self.assertFalse(recovery.trusted_run(meta,jobs,[{**a,"expired":True}],"o/r",123,"audit"))
        self.assertFalse(recovery.trusted_run(meta,jobs,[a,a],"o/r",123,"audit"))

if __name__=="__main__":unittest.main()
