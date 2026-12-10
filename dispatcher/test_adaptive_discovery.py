import datetime as dt
import json
import pathlib
import tempfile
import unittest
import urllib.error
from unittest.mock import patch
import adaptive_discovery as a
import discovery as d
import adaptive_budget as b

class AdaptiveDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,10,17,0,tzinfo=dt.timezone.utc)
        self.clock=lambda:self.now.timestamp()
        self.alloc={"peak_percent":0,"remaining_units":10}
    def test_capacity_tracks_throughput_and_backlog(self):
        self.assertEqual(a.admission(0,0,9,self.alloc),(2,2))
        self.assertEqual(a.admission(12,2,0,self.alloc),(10,4))
        self.assertEqual(a.admission(12,10,0,self.alloc),(10,0))
        self.assertEqual(a.admission(12,0,0,{"peak_percent":8,"remaining_units":10})[1],0)
        self.assertEqual(a.admission(12,0,0,{"peak_percent":0,"remaining_units":1})[1],0)
    def test_primary_limit_and_secondary_cooldown(self):
        def request(url,limit,timeout):
            if url.endswith("/rate_limit"):
                return json.dumps({"resources":{"core":{"remaining":10,"limit":60,"reset":int(self.clock()+1000)},"search":{"remaining":1,"limit":10,"reset":int(self.clock()+80)}}}).encode(),{}
            raise AssertionError("Must not search")
        s=a.Session(request=request,clock=self.clock)
        s.probe()
        with self.assertRaises(a.Pause) as cm:s.api("search/repositories?q=legion")
        self.assertEqual(cm.exception.reason,"primary_headroom")
        self.assertEqual(s.calls,1)
        def blocked(url,limit,timeout):
            raise urllib.error.HTTPError(url,429,"fixture",{"retry-after":"600"},None)
        s=a.Session(request=blocked,clock=self.clock)
        with self.assertRaises(a.Pause) as cm:s.probe()
        self.assertEqual(cm.exception.until,int(self.clock()+600))
        self.assertEqual(s.calls,1)
    def test_no_fallback_after_rate_limit_and_resume_later(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=pathlib.Path(tmp)
            class Fake:
                calls=1;meters={}
                def probe(self):pass
                def api(self,path):raise a.Pause("http_403",self_now+600)
                def raw(self,*args):raise AssertionError("No alternate request")
            self_now=self.clock();s=Fake()
            n={"repo":d.CORE_REPO,"path":d.NATIVE["classes"][0][1],"ref":d.CORE,"sha":"a"*40,"first":1,"last":20}
            with patch.object(d,"native_window",side_effect=lambda topic,*args:{**n,"path":d.NATIVE[topic][0][1],"repo":d.NATIVE[topic][0][0],"ref":d.NATIVE[topic][0][2]}):
                self.assertEqual(a.replenish(state,{},self.alloc,0,"123",self.now,s),["DC-D20"])
                self.assertEqual(a.replenish(state,{},self.alloc,0,"124",self.now+dt.timedelta(seconds=100),s),[])
                self.assertEqual(a.replenish(state,{},self.alloc,0,"123",self.now+dt.timedelta(seconds=601),s),[])
            m=json.loads((state/"dispatcher/discovered-research/scan-123.json").read_text())
            self.assertEqual(m["reason"],"http_403")
            self.assertEqual(m["added"],["DC-D20"])
            self.assertEqual(m["failures"],1)
    def test_no_network_when_queue_full_or_quota_low(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=pathlib.Path(tmp)
            with patch.object(a.Session,"probe",side_effect=AssertionError("No network")):
                self.assertEqual(a.replenish(state,{},{"peak_percent":9,"remaining_units":2},0,"1",self.now),[])
    def test_unfinished_reservations_count_as_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=pathlib.Path(tmp);p=state/"dispatcher/audit-attempts";p.mkdir(parents=True)
            (p/("a"*24+".json")).write_text(json.dumps({"task":{"id":"DC-D20"}}))
            self.assertEqual(a.metrics(state,{"DC-D20":{"topic":"classes"}},self.now),(0,[{"topic":"classes"}],{"DC-D20"}))
