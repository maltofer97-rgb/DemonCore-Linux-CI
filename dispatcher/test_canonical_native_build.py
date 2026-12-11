"""Offline regression: canonical build is shared, rejected edits remain inactive."""
import json
import pathlib
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class CanonicalNativeTests(unittest.TestCase):
    def test_ordinary_and_agent_build_share_native_workflow(self):
        ordinary=(ROOT/".github/workflows/linux.yml").read_text()
        common=(ROOT/".github/workflows/demoncore-native.yml").read_text()
        self.assertIn("uses: ./.github/workflows/demoncore-native.yml",ordinary)
        self.assertIn("workflow_call:",common)
        self.assertIn("native/source_identity.py core",common)
        self.assertIn("native/apply_native.py core",common)
        self.assertIn("dispatcher/native_agent_tests.py core",common)
        self.assertIn('timeout 30 "$path" --version',common)
        if (ROOT/".github/workflows/native-agent-build.yml").is_file():
            agent=(ROOT/".github/workflows/native-agent-build.yml").read_text()
            self.assertIn("uses: ./.github/workflows/demoncore-native.yml",agent)
            self.assertIn("native_agent: true",agent)
    def test_rejected_edits_are_inactive(self):
        active=json.loads((ROOT/"native/patches.json").read_text())
        held=json.loads((ROOT/"native/deferred-patches.json").read_text())
        self.assertTrue(held["not_applied"])
        self.assertEqual({x["id"] for x in held["patches"]},{"N001","N003"})
        self.assertIn("N002",{x["id"] for x in active["patches"]})
        self.assertEqual(held["version"],2)
        self.assertFalse({x["id"] for x in held["patches"]}&{x["id"] for x in active["patches"]})
        for row in held["patches"]:
            self.assertNotIn("edits",row)
            self.assertTrue(row["anchors"])
        n002=next(x for x in active["patches"] if x["id"]=="N002")
        self.assertEqual(n002["after_blob"],"ca8eb9cf00b8d72de3ada93a4286a485a7a44ec3")
        self.assertEqual(n002["after_sha256"],"92465dc2c5749b7a411ea5ad58be859cc321e6048e5468e697756df14bfa05a2")
    def test_fixture_syntax_and_retained_execution(self):
        import ast
        ast.parse((ROOT/"native/test_native.py").read_bytes())
        workflow=(ROOT/".github/workflows/demoncore-native.yml").read_text()
        self.assertIn("python3 -m py_compile native/test_native.py",workflow)
        self.assertIn("python3 native/test_native.py core 2>&1 | tee logs/native-fixture.log",workflow)
