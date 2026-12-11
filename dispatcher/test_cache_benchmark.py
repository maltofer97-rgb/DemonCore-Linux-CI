import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import cache_benchmark as b
class CacheBenchmarkTests(unittest.TestCase):
    def test_fixed_steps(self):
        text=(b.ROOT/"dispatcher/cache/benchmark-native.yml").read_text()
        steps=b.extract_steps(text)
        self.assertEqual(set(steps),set(b.NAMES))
        self.assertIn("cmake --build build --parallel 3",steps[b.NAMES[2]])
        self.assertIn("verify_native_build.py build build logs",steps[b.NAMES[2]])
        self.assertIn("--version",steps[b.NAMES[3]])
        self.assertIn("sha256sum --check",steps[b.NAMES[0]])
        self.assertIn("python3 -m py_compile native/test_native.py",text)
        self.assertIn("python3 native/test_native.py core 2>&1 | tee logs/native-fixture.log",text)
        with self.assertRaises(ValueError):b.extract_steps(text.replace("Compile both servers","unknown step"))
    def test_matched_stage_timings(self):
        record={"steps":{n:{"start":10.0,"end":12.5} for n in b.NAMES}}
        self.assertEqual(sum(b.matched_steps(record).values()),10.0)
        record["steps"][b.NAMES[0]]["end"]=9
        with self.assertRaises(ValueError):b.matched_steps(record)
    def test_cache_delta_requires_real_monotonic_counters(self):
        before={"direct_cache_hit":0,"preprocessed_cache_hit":3,"cache_miss":5}
        after={"direct_cache_hit":0,"preprocessed_cache_hit":7,"cache_miss":6}
        self.assertEqual(b.stage_delta(before,after),{"hits":4,"misses":1,"hit_rate":0.8})
        self.assertIsNone(b.stage_delta(before,before)["hit_rate"])
        with self.assertRaises(ValueError):b.stage_delta(after,before)
        with self.assertRaises(ValueError):b.stage_delta(before,{})
    def test_identity_recomputed_and_mismatch_rejected(self):
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);(root/"logs").mkdir()
            (root/"logs/source-identity.json").write_text("exact")
            expected=hashlib.sha256(b"exact").hexdigest()
            def invoke(args,**kwargs):
                if str(args[1]).endswith("source_identity.py"):
                    pathlib.Path(args[-1]).write_text("exact")
            with patch.object(b,"ROOT",root),patch.object(b.subprocess,"run",side_effect=invoke) as run:
                self.assertEqual(b.verify_identity(expected),expected)
                self.assertEqual(run.call_count,2)
            def changed(args,**kwargs):
                if str(args[1]).endswith("source_identity.py"):
                    pathlib.Path(args[-1]).write_text("changed")
            with patch.object(b,"ROOT",root),patch.object(b.subprocess,"run",side_effect=changed):
                with self.assertRaisesRegex(ValueError,"Recomputed source identity changed"):
                    b.verify_identity(expected)
    def test_only_main_manual_fast_benchmark(self):
        env={"GITHUB_REPOSITORY":b.cache.REPO,"GITHUB_REF":"refs/heads/main","GITHUB_EVENT_NAME":"workflow_dispatch","GITHUB_RUN_ATTEMPT":"1","FAST_REQUEST":"true"}
        with patch.dict(os.environ,env,clear=True):b.admit()
        for change in ({"FAST_REQUEST":"false"},{"AGENT_REQUEST":"true"},{"GITHUB_EVENT_NAME":"pull_request"}):
            with patch.dict(os.environ,{**env,**change},clear=True):
                with self.assertRaises(ValueError):b.admit()
    def test_cleanup_rejects_symlink_and_wrong_path(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);(root/"build").symlink_to(root/"other")
            with self.assertRaises(ValueError):b.safe_remove(root/"build",root,"build")
            with self.assertRaises(ValueError):b.safe_remove(root/"other",root,"build")
    def test_benchmark_never_restores_or_saves_remote(self):
        text=(b.ROOT/"dispatcher/cache/benchmark-native.yml").read_text()
        self.assertIn("steps.cache_setup.outcome == 'success' && inputs.benchmark_cache != true",text)
        self.assertIn("if: inputs.benchmark_cache != true && steps.cache_setup.outcome",text)
        self.assertIn("python3 dispatcher/cache_benchmark.py compare",text)
        self.assertIn("benchmark_cache:",text)
