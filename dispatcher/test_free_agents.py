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

    def test_actual_model_provenance(self):
        import json
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            db = root / ".local/share/opencode/opencode.db"
            db.parent.mkdir(parents=True)
            model = f.MODELS[0]
            with sqlite3.connect(db) as con:
                con.execute("CREATE TABLE session_message(session_id TEXT,type TEXT,data TEXT)")
                for sid, provider in (("normal","opencode"),("paid","opencode-go")):
                    info = {"model":{"id":model,"providerID":provider}}
                    con.execute("INSERT INTO session_message VALUES (?, 'assistant', ?)",
                                (sid, json.dumps(info)))
            self.assertTrue(f.verify_model(root,"normal",model))
            self.assertFalse(f.verify_model(root,"normal",f.MODELS[1]))
            self.assertFalse(f.verify_model(root,"paid",model))
            self.assertFalse(f.verify_model(root,"absent",model))

    def test_four_functions_and_nine_models(self):
        self.assertEqual(len(f.SPECS), 4)
        self.assertEqual(len(set(f.MODELS)), 9)
        self.assertTrue(all(m.endswith("-free") or m == "big-pickle" for m in f.MODELS))
        for _, _, rows in f.SPECS:
            self.assertEqual(len(rows),8)
            self.assertTrue(all(0 <= i < 256 for row in rows for i in row))

class LocalQA(unittest.TestCase):
    def test_quality_peak_excludes_wrong_and_queued(self):
        from local_free_qa import summarize
        sample = [
            {"task":"A","attempts":[{"row":[1],"text":[1,4],"pass":True}]},
            {"task":"B","attempts":[{"row":[2],"text":[2,5],"pass":False},
                                    {"row":[1],"text":[6,9],"pass":True}]},
            {"task":"A","attempts":[{"row":[1],"text":[3,6],"pass":True}]},
        ]
        self.assertEqual(summarize(sample),dict(agents=3,first_pass=2,verified=3,
                           stream_peak=3,verified_stream_peak=2,unique_valid=2))

    def test_feedback_and_fixed_inputs(self):
        import local_free_qa as q
        with patch.object(q,"infer",side_effect=[([1,1,1],(10,12)),([4,4,1],(16,18))]), \
                patch.object(q.subprocess,"check_output",return_value="0\n"):
            r = q.agent(12,q.Barrier(1),"fake",1)
            self.assertEqual([a["pass"] for a in r["attempts"]],[False,True])

    def test_429_wait(self):
        error = {"type":"provider.free-limit","status":429,"retryAfterMs":3900000}
        self.assertEqual(f.parse([{"type":"error","error":error}],[]),
                         {"status":"http-429","free_limit":True,"retry_ms":3900000})

    def test_recorded_qa_against_ports(self):
        import json
        import subprocess
        import local_free_qa as q
        folder = Path(__file__).resolve().parent
        batches = json.loads((folder/"free_qa_samples.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            oracle = Path(tmp)/"oracle"
            subprocess.run(["g++","-std=c++17",str(folder/"free_oracle.cpp"),"-o",oracle],
                           check=True,timeout=30)
            inputs, outputs = [], []
            for batch in batches:
                self.assertEqual(len(batch["results"]), len(q.CASES))
                for i,job in enumerate(batch["results"]):
                    op, target, fixed = q.CASES[i]
                    self.assertEqual((job["task"],job["goal"]),(f.SPECS[op][0],target))
                    self.assertIn(len(job["attempts"]), (1,2))
                    for attempt in job["attempts"]:
                        row = attempt["row"]
                        self.assertEqual(len(row),len(f.SPECS[op][2][0]))
                        inputs.append(" ".join(map(str,[op]+row+[0]*(7-len(row)))))
                        outputs.append(attempt["value"])
                        self.assertEqual(attempt["pass"], attempt["value"] == target
                                         and all(row[k] == v for k,v in fixed.items()))
                self.assertEqual(q.summarize(batch["results"]),batch["summary"])
            actual = subprocess.check_output([oracle],input="\n".join(inputs)+"\n",
                                             text=True,timeout=10)
            self.assertEqual(list(map(int,actual.splitlines())),outputs)
