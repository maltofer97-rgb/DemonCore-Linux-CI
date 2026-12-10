import io
import json
import unittest
from unittest.mock import patch
from sentinel_protocol import parse_decision
from sentinel_go import structured_call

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
    def test_transport_zero_cost_and_json_mode(self):
        answer='{"decision":"APPROVE","contract":"A012","reason":"valid"}'
        r={"usage":{"opencode":{"billing_source":"go-plus"},"cost":0},"choices":[{"finish_reason":"stop","message":{"content":answer}}]}
        quota=lambda k:{"rolling":0,"weekly":0,"monthly":0}
        with patch("sentinel_go.urllib.request.build_opener") as b:
            b.return_value.open.return_value=io.BytesIO(json.dumps(r).encode())
            self.assertEqual(structured_call("fixture-key","JSON test",quota),answer)
            req=b.return_value.open.call_args.args[0]
            self.assertEqual(json.loads(req.data)["response_format"],{"type":"json_object"})
            self.assertEqual(json.loads(req.data)["model"],"minimax-m3")
            self.assertEqual(b.return_value.open.call_count,1)
        for usage in ({"opencode":{"billing_source":"balance"},"cost":0},{"opencode":{"billing_source":"go-plus"},"cost":0.01}):
            with patch("sentinel_go.urllib.request.build_opener") as b:
                b.return_value.open.return_value=io.BytesIO(json.dumps({**r,"usage":usage}).encode())
                with self.assertRaises(ValueError):structured_call("fixture-key","JSON test",quota)
                self.assertEqual(b.return_value.open.call_count,1)

if __name__=="__main__":unittest.main()
