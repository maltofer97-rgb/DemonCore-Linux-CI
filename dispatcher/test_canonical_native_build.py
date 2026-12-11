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
        for row in active["patches"]:
            for rejected in held["patches"]:
                if (row["repo"],row["path"])==(rejected["repo"],rejected["path"]):
                    self.assertFalse(any(x["old"]==y["old"] or x["new"]==y["new"] for x in row["edits"] for y in rejected["edits"]))
