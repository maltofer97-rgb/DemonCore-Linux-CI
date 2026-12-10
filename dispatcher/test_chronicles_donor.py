"""Offline regression for the immutable Chronicles admission; no inference or donor execution."""
import json
import pathlib
import unittest
import audit
import discovery

ROOT = pathlib.Path(__file__).resolve().parent
REV = "8c4cf6f8573acd3c5da98c225827001d04d079c2"
class ChroniclesTests(unittest.TestCase):
    def test_pins_roles_and_ranges(self):
        backlog = json.loads((ROOT / "donor-backlog.json").read_text())
        self.assertIn(REV, [x["ref"] for x in backlog["primary_donors"] if x["repo"] == "Chronoicle/Chronicles"])
        self.assertEqual(backlog["core"], audit.CORE)
        self.assertEqual(backlog["bots"], audit.BOTS)
        ids = {f"DC-D{i}" for i in range(96, 100)}
        tasks = [t for t in backlog["tasks"] if t["id"] in ids]
        self.assertEqual({t["agent"] for t in tasks}, {"Titan", "Phantom", "Atlas", "Sentinel"})
        self.assertEqual(len(tasks), 4)
        self.assertTrue(all(t["requires_source_and_license_clearance"] and t["status"] == "pending" for t in tasks))
        pins = {(p["repo"], p["path"], p["sha"]): p["ref"] for p in json.loads((ROOT / "evidence.json").read_text())}
        for t in tasks:
            entries = audit.EVIDENCE[t["id"][3:]]
            self.assertTrue(any(repo == "Chronoicle/Chronicles" for repo, _, _ in entries))
            for repo, path, sha in entries:
                ref = pins[(repo, path, sha)]
                first, last = audit.CLASS_EXCERPTS[sha]
                discovery.source(dict(repo=repo,path=path,sha=sha,ref=ref,first=first,last=last))
                if repo == "Chronoicle/Chronicles":
                    self.assertEqual(ref, REV)
        self.assertEqual(len({t["id"] for t in backlog["tasks"]}), len(backlog["tasks"]))
        self.assertFalse(backlog["limits"]["extra_spend"])
        self.assertTrue(backlog["limits"]["merge_owner_only"])
