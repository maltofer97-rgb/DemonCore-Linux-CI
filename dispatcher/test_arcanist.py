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

    def test_expanded_batches_cover_all_classes(self):
        root=audit.ROOT/"dispatcher"
        policy=json.loads((root/"class-audit-policy.json").read_text())
        tasks={t["id"]:t for t in json.loads((root/"donor-backlog.json").read_text())["tasks"]}
        pins={(r["repo"],r["path"],r["sha"]):r["ref"] for r in json.loads((root/"evidence.json").read_text())}
        entries=[entry for batch in ("D14","D15","D16","D17") for entry in audit.EVIDENCE[batch]]
        self.assertEqual(len(entries),12)
        self.assertEqual({pathlib.Path(e[1]).name for e in entries},set(policy["source_files"]))
        for batch in ("D15","D16","D17","D18"):
            self.assertEqual(tasks["DC-"+batch]["agent"],"Sentinel" if batch=="D18" else "Arcanist")
            self.assertLessEqual(len(audit.EVIDENCE[batch]),3)
            for e in audit.EVIDENCE[batch]:
                self.assertEqual(pins[tuple(e)],policy["core"])
                first,last=audit.CLASS_EXCERPTS[e[2]]
                self.assertTrue(1<=first<=last)
                self.assertLessEqual(last-first+1,100)
        self.assertTrue(all(e in entries for e in audit.EVIDENCE["D18"]))
