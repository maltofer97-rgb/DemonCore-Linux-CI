import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import audit
import discovery

class ForumAuditTests(unittest.TestCase):
    def test_exact_five_roles_and_reserved_ids(self):
        root=audit.ROOT/"dispatcher"
        tasks={t["id"]:t for t in json.loads((root/"donor-backlog.json").read_text())["tasks"]}
        pins={(x["repo"],x["path"],x["sha"]) for x in json.loads((root/"evidence.json").read_text())}
        roles=set()
        for rid in discovery.STATIC_FORUM_IDS:
            self.assertFalse(discovery.ID.fullmatch(rid))
            t=tasks[rid]
            roles.add(t["agent"])
            self.assertTrue(t["requires_source_and_license_clearance"])
            self.assertTrue(1<=len(audit.EVIDENCE[rid[3:]])<=3)
            for e in audit.EVIDENCE[rid[3:]]:
                self.assertIn(tuple(e),pins)
                lo,hi=audit.CLASS_EXCERPTS[e[2]]
                self.assertTrue(1<=lo<=hi<=200000)
                self.assertLessEqual(hi-lo+1,100)
        self.assertEqual(roles,set(audit.ROLES))
    def test_forum_audit_is_selectable_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=pathlib.Path(tmp)
            with patch.object(audit,"EVIDENCE",{"D92":audit.EVIDENCE["D92"]}):
                task,entries,batch=audit.select(state)
                self.assertEqual(task["id"],"DC-D92")
                p=state/"dispatcher/audit-attempts";p.mkdir(parents=True)
                (p/(batch+".json")).write_text("{}")
                self.assertIsNone(audit.select(state))
