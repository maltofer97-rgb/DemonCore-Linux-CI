import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import free_agents as f


class ContractPool(unittest.TestCase):
    def test_closed_catalog(self):
        row = dict(id=f.MODELS[0], type="chat",
                   cost={"text":{"input":{"price":0},"output":{"price":0}}})
        self.assertTrue(f.free_chat(row))
        for mid in ("glm-5.3", "deepseek-v4.1-flash", "iceman-contributor-free", "other-free"):
            self.assertFalse(f.free_chat(dict(row, id=mid)))
        self.assertFalse(f.free_chat(dict(row, type="decision")))
        row["cost"]["text"]["output"]["price"] = .01
        self.assertFalse(f.free_chat(row))
        self.assertFalse(f.free_chat(dict(row, cost={})))

    def test_no_inheritance(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,
                OPENCODE_API_KEY="synthetic", OPENCODE_CONFIG_CONTENT="synthetic"):
            self.assertNotIn("synthetic", str(f.profile(Path(d))))

    def test_overlap(self):
        self.assertEqual(f.peak([]),0)
        self.assertEqual(f.peak([(0,2),(2,5),(5,5)]),1)
        self.assertEqual(f.peak([(0,7),(3,4),(1,5),(5,9)]),3)

    def test_verdict(self):
        events = [{"type":"step_start","timestamp":10},
                  {"type":"text","part":{"text":"[0,1]","time":{"start":20,"end":23}}},
                  {"type":"step_finish","timestamp":24,"part":{"cost":0,"reason":"stop"}}]
        self.assertEqual(f.parse(events,[0,1])["status"],"pass")
        self.assertEqual(f.parse(events,[1,1])["status"],"wrong-answer")
        self.assertEqual(f.parse(events+[{"type":"tool_use"}],[])["status"],"unexpected-tool")
        events[-1]["part"]["cost"] = .01
        self.assertEqual(f.parse(events,[0,1])["status"],"unverified-cost")
        self.assertEqual(f.parse([{"type":"error","error":{"status":429}}],[])["status"],"http-429")
