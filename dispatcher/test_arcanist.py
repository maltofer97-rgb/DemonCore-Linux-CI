import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import audit

class ArcanistAdmission(unittest.TestCase):
    def test_pinned_role(self):
        root=audit.ROOT/"dispatcher"
        policy=json.loads((root/"class-audit-policy.json").read_text())
        self.assertEqual(len(policy["classes"]),12)
        self.assertEqual(audit.ROLES["Arcanist"][0],policy["model"])
        self.assertEqual(sum(v[1] for v in audit.ROLES.values()),100)
        self.assertEqual(len(audit.EVIDENCE["D14"]),3)
        pins={(r["repo"],r["path"],r["sha"]):r["ref"] for r in json.loads((root/"evidence.json").read_text())}
        for entry in audit.EVIDENCE["D14"]:
            self.assertEqual(pins[tuple(entry)],policy["core"])
            self.assertIn(entry[2],audit.CLASS_EXCERPTS)
    def test_single_batch_and_no_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            state=pathlib.Path(temp)
            with patch.object(audit,"EVIDENCE",{"D14":audit.EVIDENCE["D14"]}):
                task,entries,batch=audit.select(state)
                self.assertEqual(task["agent"],"Arcanist")
                self.assertEqual(task["id"],"DC-D14")
                p=state/"dispatcher/audit-attempts"
                p.mkdir(parents=True)
                (p/(batch+".json")).write_text("{}")
                self.assertIsNone(audit.select(state))
