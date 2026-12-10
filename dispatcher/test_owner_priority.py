import pathlib
import tempfile
import unittest
import adaptive_budget as budget
import develop

class OwnerPriorityTests(unittest.TestCase):
    def test_owner_priority_preserves_all_gates(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)
            allocation=budget.allocation(p,{w:0 for w in budget.WINDOWS})
            cat={"A007":{"agent":"Phantom"},"A201":{"agent":"Arcanist"}}
            retry={"id":"A007R1","state":"ready","priority":-1}
            target={"id":"A201","state":"ready","priority":0}
            q={"tasks":[retry,target],"dynamic_tasks":[],"publication_blocked":False}
            self.assertEqual(develop.select_ready(q,cat,p,allocation),target)
            self.assertEqual(develop.select_ready({**q,"tasks":[retry,{**target,"state":"waiting_sentinel"}]},cat,p,allocation),retry)
            self.assertIsNone(develop.select_ready({**q,"publication_blocked":True},cat,p,allocation))
            self.assertIsNone(develop.select_ready({**q,"dynamic_tasks":[{"priority":-1}]},cat,p,allocation))
            self.assertIsNone(develop.select_ready(q,cat,p,{**allocation,"remaining_units":1}))
            (p/"A201.json").write_text("{}")
            self.assertEqual(develop.select_ready(q,cat,p,allocation),retry)
