import io
import json
import unittest
from unittest.mock import patch
from sentinel_protocol import parse_decision
from sentinel_go import structured_call, call_agent

class ProtocolTests(unittest.TestCase):
    def test_exact_and_fenced_json(self):
        d={"decision":"APPROVE","contract":"A012","reason":"Evidence supports fixed contract"}
        raw=json.dumps(d)
        for s in (raw," \n"+raw+"\n","\x60\x60\x60json\n"+raw+"\n\x60\x60\x60","\x60\x60\x60\n"+raw+"\n\x60\x60\x60"):
            self.assertEqual(parse_decision(s,{"A012"}),d)
    def test_negative_is_not_approval(self):
        d={"decision":"NEEDS_EVIDENCE","contract":"","reason":"No evidence"}
        self.assertEqual(parse_decision(json.dumps(d),{"A012"}),d)
        with self.assertRaises(ValueError):parse_decision(json.dumps({**d,"contract":"A012"}),{"A012"})
    def test_reject_ambiguous_and_malformed(self):
        raw='{"decision":"APPROVE","contract":"A012","reason":"valid"}'
        for s in (raw+raw,"prefix "+raw,raw+" suffix",raw[:-1],'{"decision":"APPROVE","decision":"NEEDS_EVIDENCE","contract":"A012","reason":"x"}',raw.replace('"valid"','NaN'),raw.replace('"valid"','"\\ud800"'),raw.replace('"A012"','"A013"'),raw.replace('"valid"','" "'),raw.replace('"valid"','"x\\u0000"'),"\x60\x60\x60python\n"+raw+"\n\x60\x60\x60","x"*16001):
            with self.subTest(s=s[:80]),self.assertRaises(ValueError):parse_decision(s,{"A012"})
    def test_transport_zero_cost_and_native_messages(self):
        answer='{"decision":"APPROVE","contract":"A012","reason":"valid"}'
        r={"usage":{"opencode":{"billing_source":"go-plus"},"cost":0},"type":"message","role":"assistant","stop_reason":"end_turn","content":[{"type":"thinking","thinking":"internal"},{"type":"text","text":answer}]}
        quota=lambda k:{"rolling":0,"weekly":0,"monthly":0}
        with patch("sentinel_go.urllib.request.build_opener") as b:
            b.return_value.open.return_value=io.BytesIO(json.dumps(r).encode())
            self.assertEqual(structured_call("fixture-key","JSON test",quota),answer)
            req=b.return_value.open.call_args.args[0]
            self.assertTrue(req.full_url.endswith("/go/anthropic/v1/messages"))
            self.assertEqual(req.get_header("Anthropic-version"),"2023-06-01")
            self.assertNotIn("tools",json.loads(req.data))
            self.assertNotIn("response_format",json.loads(req.data))
            self.assertEqual(json.loads(req.data)["model"],"minimax-m3")
            self.assertEqual(b.return_value.open.call_count,1)
        for usage in ({"opencode":{"billing_source":"balance"},"cost":0},{"opencode":{"billing_source":"go-plus"},"cost":0.01}):
            with patch("sentinel_go.urllib.request.build_opener") as b:
                b.return_value.open.return_value=io.BytesIO(json.dumps({**r,"usage":usage}).encode())
                with self.assertRaises(ValueError):structured_call("fixture-key","JSON test",quota)
                self.assertEqual(b.return_value.open.call_count,1)

    def test_native_rejects_tools_and_truncation(self):
        quota=lambda k:{"rolling":0,"weekly":0,"monthly":0}
        r={"usage":{"opencode":{"billing_source":"go-plus"},"cost":0},"type":"message","role":"assistant","stop_reason":"end_turn","content":[{"type":"text","text":"{}"}]}
        for bad in ({**r,"stop_reason":"max_tokens"},{**r,"content":[{"type":"tool_use","name":"x"}]},{**r,"content":[{"type":"thinking","thinking":"no final answer"}]},{**r,"content":[{"type":"unknown"}]}):
            with patch("sentinel_go.urllib.request.build_opener") as b:
                b.return_value.open.return_value=io.BytesIO(json.dumps(bad).encode())
                with self.assertRaises(ValueError):structured_call("fixture-key","JSON test",quota)
                self.assertEqual(b.return_value.open.call_count,1)

    def test_all_agents_require_zero_cost_and_one_request(self):
        quota=lambda k:{"rolling":0,"weekly":0,"monthly":0}
        for model in ("glm-5.3","deepseek-v4.1-flash","mimo-v2.6-flash","minimax-m3"):
            for cost in (0,0.01,None):
                usage={"opencode":{"billing_source":"go-plus"},"cost":cost}
                r={"usage":usage,"choices":[{"finish_reason":"stop","message":{"content":"READY"}}]}
                if model=="minimax-m3":r={"usage":usage,"type":"message","role":"assistant","stop_reason":"end_turn","content":[{"type":"text","text":"READY"}]}
                with self.subTest(model=model,cost=cost),patch("sentinel_go.urllib.request.build_opener") as b:
                    b.return_value.open.return_value=io.BytesIO(json.dumps(r).encode())
                    if cost==0:self.assertEqual(call_agent("fixture-key",model,"test",quota),"READY")
                    else:
                        with self.assertRaises(ValueError):call_agent("fixture-key",model,"test",quota)
                    self.assertEqual(b.return_value.open.call_count,1)
                    self.assertEqual(b.return_value.open.call_args.kwargs["timeout"],150 if model=="mimo-v2.6-flash" else 90)
                    req=b.return_value.open.call_args.args[0]
                    self.assertEqual(json.loads(req.data)["model"],model)
                    self.assertNotIn("tools",json.loads(req.data))
                    self.assertTrue(req.full_url.startswith("https://opencode.ai/inference/go/"))
    def test_no_inference_on_quota_failure_or_unknown_model(self):
        with patch("sentinel_go.urllib.request.build_opener") as b:
            with self.assertRaises(ValueError):call_agent("fixture-key","paid-model","test",lambda k:{})
            def closed(k):raise RuntimeError("Quota closed")
            with self.assertRaises(RuntimeError):call_agent("fixture-key","glm-5.3","test",closed)
            b.return_value.open.assert_not_called()

    def test_timeout_does_not_repeat_inference(self):
        from unittest.mock import Mock
        q=Mock(return_value={"rolling":0,"weekly":0,"monthly":0})
        with patch("sentinel_go.urllib.request.build_opener") as b:
            b.return_value.open.side_effect=TimeoutError("fixture")
            with self.assertRaises(TimeoutError):call_agent("fixture-key","mimo-v2.6-flash","test",q)
            self.assertEqual(b.return_value.open.call_count,1)
            self.assertEqual(b.return_value.open.call_args.kwargs["timeout"],150)
            self.assertEqual(q.call_count,2)

if __name__=="__main__":unittest.main()
