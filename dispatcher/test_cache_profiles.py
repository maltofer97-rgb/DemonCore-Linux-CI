import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import cache_profiles as p

class CacheProfilesTests(unittest.TestCase):
    def test_memory_admission(self):
        for cpu,mem,expected in ((4,15,4),(4,13,3),(4,8,2),(2,15,2),(8,15,4)):
            self.assertEqual(p.jobs_for(cpu,mem*p.GIB),expected)
        with self.assertRaises(ValueError):p.jobs_for(4,4*p.GIB)
    def test_only_manual_main_nonagent(self):
        env={"GITHUB_REPOSITORY":p.old.REPO,"GITHUB_REF":"refs/heads/main","GITHUB_EVENT_NAME":"workflow_dispatch","GITHUB_RUN_ATTEMPT":"1","FAST_REQUEST":"true"}
        p.admit(env)
        for changed in ({"AGENT_REQUEST":"true"},{"GITHUB_REF":"refs/pull/1/merge"},{"FAST_REQUEST":"false"},{"CACHE_BENCHMARK":"true","DISABLE_PCH_REQUEST":"true"}):
            with self.assertRaises(ValueError):p.admit({**env,**changed})
    def test_disjoint_caches_and_remote_disabled(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            ssl,sc=p.create_cache(root/"ssl",p.SSL_LIMIT)
            srv,cc=p.create_cache(root/"server",p.SERVER_LIMIT)
            self.assertNotEqual(ssl,srv);self.assertNotEqual(sc,cc)
            self.assertIn("remote_storage =\n",sc.read_text())
            self.assertIn("sloppiness =\n",cc.read_text())
            env=p.env_for(srv,cc,{"CCACHE_REMOTE_STORAGE":"bad","CCACHE_SLOPPINESS":"bad"})
            self.assertEqual(set(env),{"CCACHE_DIR","CCACHE_CONFIGPATH"})
            self.assertEqual(p.inventory(srv)["objects"],0)
            (srv/"item").write_bytes(b"abc");self.assertEqual(p.inventory(srv)["bytes"],3)
            (srv/"bad").symlink_to(sc)
            with self.assertRaises(ValueError):p.inventory(srv)
        with patch.object(p.old,"output") as output,patch.object(p.old,"gh",side_effect=AssertionError("Remote access forbidden")):
            p.old.remote_gate(True);output.assert_called_once_with("allowed","false")
    def test_stats_report_uncacheable_calls_and_bytes(self):
        a={"stats":{"direct_cache_hit":0,"preprocessed_cache_hit":1,"cache_miss":2,"could_not_use_precompiled_header":3},"inventory":{"bytes":10,"files":2}}
        b={"stats":{"direct_cache_hit":0,"preprocessed_cache_hit":4,"cache_miss":3,"could_not_use_precompiled_header":7},"inventory":{"bytes":20,"files":3}}
        r=p.delta(a,b);self.assertEqual(r["hits"],3);self.assertEqual(r["misses"],1);self.assertEqual(r["cache_bytes"],20)
        self.assertEqual(r["other_counter_deltas"]["could_not_use_precompiled_header"],4)
    def test_staged_workflow_no_remote_and_cold_gates(self):
        text=(p.ROOT/"dispatcher/cache/profiles-native.yml").read_text()
        wrapper=(p.ROOT/"dispatcher/cache/profiles-linux.yml").read_text()
        for forbidden in ("actions/cache/","GH_TOKEN","OPENCODE_API_KEY","pull_request_target"):
            self.assertNotIn(forbidden,text)
        for gate in ("python3 -m py_compile native/test_native.py","python3 native/test_native.py core 2>&1 | tee logs/native-fixture.log","native/source_identity.py core","native/verify_native_build.py build build logs","cmake --build build --parallel 3","sha256sum --check","ARGON2ID","timeout 30 \"$path\" --version","timeout 30 \"$path\" --help","ldd \"$path\""):
            self.assertIn(gate,text)
        self.assertIn('if: inputs.fast_cache == true',text)
        self.assertIn('USE_COREPCH="$DEMONCORE_PCH"',text)
        self.assertIn('USE_SCRIPTPCH="$DEMONCORE_PCH"',text)
        self.assertIn('uses: ./.github/workflows/demoncore-native.yml',wrapper)
        self.assertNotIn("demoncore-local-profiles\n",text)
        self.assertEqual(set(p.benchmark.extract_steps(text)),set(p.NAMES))
