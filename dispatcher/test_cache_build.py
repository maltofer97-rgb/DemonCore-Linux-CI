"""Offline security/compatibility tests; actual compiler smoke when ccache is installed."""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import cache_build as c

ROOT=pathlib.Path(__file__).resolve().parents[1]

class CacheTests(unittest.TestCase):
    def test_trust_and_free_limits(self):
        env={"GITHUB_REPOSITORY":c.REPO,"GITHUB_REF":"refs/heads/main","GITHUB_EVENT_NAME":"workflow_dispatch","GITHUB_RUN_ATTEMPT":"1"}
        self.assertTrue(c.trusted_fast(env))
        for k,v in (("GITHUB_REF","refs/pull/42/merge"),("GITHUB_EVENT_NAME","pull_request"),("GITHUB_RUN_ATTEMPT","2"),("GITHUB_REPOSITORY","other/repo")):
            self.assertFalse(c.trusted_fast({**env,k:v}))
        repo={"full_name":c.REPO,"private":False}
        lim={"max_cache_size_gb":10}
        use={"active_caches_size_in_bytes":6_000_000_000}
        self.assertTrue(c.admitted(repo,lim,use,2_000_000_000))
        for limit in ({},{"max_cache_size_gb":11},{"max_cache_size_gb":True},{"max_cache_size_gb":0}):
            self.assertFalse(c.admitted(repo,limit,use))
        self.assertFalse(c.admitted({**repo,"private":True},lim,use))
        self.assertFalse(c.admitted(repo,lim,{"active_caches_size_in_bytes":8_000_000_000}))
        self.assertFalse(c.admitted(repo,lim,use,c.MAX_CACHE_BYTES+1))
        self.assertFalse(c.admitted(repo,{"max_cache_size_gb":7},use,2_000_000_000))
    def test_namespace_and_local_safety(self):
        self.assertNotEqual(c.fingerprint({"compiler":"a"}),c.fingerprint({"compiler":"b"}))
        self.assertEqual(c.fingerprint({"a":1,"b":2}),c.fingerprint({"b":2,"a":1}))
        with tempfile.TemporaryDirectory() as d:
            root,conf=c.setup_local(pathlib.Path(d))
            self.assertNotIn(root,conf.parents)
            self.assertEqual(c.tree_size(root),0)
            (root/"objects"/"x").symlink_to(conf)
            with self.assertRaises(ValueError):c.tree_size(root)
            self.assertIn("direct_mode = false",conf.read_text())
            self.assertIn("compiler_check = content",conf.read_text())
    def test_remote_failure_is_local_only(self):
        with patch.object(c,"trusted_fast",return_value=True),patch.dict(os.environ,{"RUNNER_TEMP":"/tmp"}),patch.object(c,"gh",side_effect=ValueError("API denied")),patch.object(c,"output") as output:
            c.remote_gate()
            output.assert_called_once_with("allowed","false")
    def test_staged_workflow_keeps_all_original_gates(self):
        old=(ROOT/".github/workflows/demoncore-native.yml").read_text()
        new=(ROOT/"dispatcher/cache/canonical-native.yml").read_text()
        wrapper=(ROOT/"dispatcher/cache/linux.yml").read_text()
        for token in ("python3 native/apply_native.py core","python3 -m py_compile native/test_native.py","python3 native/test_native.py core 2>&1 | tee logs/native-fixture.log","python3 native/verify_native_build.py sources core","python3 native/source_identity.py core","python3 native/verify_native_build.py build build logs","timeout 30 \"$path\" --version","timeout 30 \"$path\" --help","cmake --install build","ldd \"$path\"","Retain diagnostics","cancel-in-progress: false","809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03"):
            self.assertIn(token,old);self.assertIn(token,new)
        self.assertIn("inputs.native_agent != true",new)
        self.assertIn("github.event_name == 'workflow_dispatch'",new)
        self.assertIn("github.ref == 'refs/heads/main'",new)
        self.assertNotIn("pull_request_target",new)
        self.assertNotIn("OPENCODE_API_KEY",new)
        self.assertIn("actions/cache/save@5a3ec84eff668545956fd18022155c47e93e2684",new)
        self.assertIn("steps.cache_budget.outputs.allowed == 'true'",new)
        self.assertIn("uses: ./.github/workflows/demoncore-native.yml",wrapper)
        self.assertIn("fast_cache:",wrapper)
    @unittest.skipUnless(shutil.which("ccache") and shutil.which("g++") and shutil.which("gcc"),"compiler cache not installed")
    def test_real_c_and_cpp_cache_invalidation(self):
        with tempfile.TemporaryDirectory() as d:
            work=pathlib.Path(d);root,conf=c.setup_local(work)
            env={**os.environ,"CCACHE_DIR":str(root/"objects"),"CCACHE_CONFIGPATH":str(conf)}
            def run(*cmd):return subprocess.check_output(cmd,cwd=work,env=env,text=True)
            def stats():return {k:int(v) for k,v in (row.split() for row in run("ccache","--print-stats").splitlines() if len(row.split())==2 and row.split()[1].isdigit())}
            def hits():return stats().get("preprocessed_cache_hit",0)+stats().get("direct_cache_hit",0)
            header=work/"value.h";header.write_text("#define VALUE 7\n")
            for ext,compiler in (("c","gcc"),("cpp","g++")):
                src=work/("probe."+ext)
                src.write_text('#include "value.h"\nint main(void){return VALUE;}\n')
                obj=work/("probe-"+ext+".o")
                def build(*flags):
                    run("ccache",compiler,"-c",str(src),"-o",str(obj),*flags)
                    run(compiler,str(obj),"-o",str(work/"probe"))
                    return subprocess.run([str(work/"probe")],cwd=work).returncode
                header.write_text("#define VALUE 7\n")
                self.assertEqual(build(),7)
                old=hits();obj.unlink()
                self.assertEqual(build(),7);self.assertGreater(hits(),old)
                header.write_text("#define VALUE 9\n")
                self.assertEqual(build(),9)
                self.assertEqual(build("-O2"),9)
            self.assertEqual(stats().get("direct_cache_hit",0),0)
if __name__=="__main__":unittest.main()
