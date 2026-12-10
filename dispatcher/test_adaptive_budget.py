import datetime as dt
import json
import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import adaptive_budget as budget

class AdaptiveBudgetTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,10,17,tzinfo=dt.timezone.utc)
    def values(self,p):return {w:p for w in budget.WINDOWS}
    def test_pressure_uses_worst_window_and_fail_closed(self):
        self.assertEqual([budget.capacity(self.values(p)) for p in (0,2,5,8,9)],[16,12,8,4,2])
        self.assertEqual(budget.capacity({"rolling":0,"weekly":9,"monthly":1}),2)
        for v in (10,-1,True,float("nan"),float("inf"),"0"):
            with self.assertRaises((ValueError,RuntimeError)):budget.capacity(self.values(v))
        with self.assertRaises(ValueError):budget.capacity({"rolling":0})
    def test_fresh_same_run_snapshot_required(self):
        s=budget.snapshot(self.values(0),"123",self.now)
        with patch.dict(os.environ,{"GITHUB_RUN_ID":"123","GO_BUDGET_SNAPSHOT":json.dumps(s)}):
            self.assertEqual(budget.from_env(self.now),self.values(0))
            with self.assertRaises(ValueError):budget.from_env(self.now+dt.timedelta(seconds=901))
            with self.assertRaises(ValueError):budget.from_env(self.now-dt.timedelta(seconds=1))
        with patch.dict(os.environ,{"GITHUB_RUN_ID":"124","GO_BUDGET_SNAPSHOT":json.dumps(s)}):
            with self.assertRaises(ValueError):budget.from_env(self.now)
    def test_shared_slots_count_author_and_reviewer_and_expire(self):
        with tempfile.TemporaryDirectory() as d:
            s=pathlib.Path(d)
            for folder,id,row in (("audit-attempts","a"*24,{"task":{"agent":"Titan"},"state":"stopped"}),
                                  ("triage-attempts","T"+"b"*24,{"state":"reserved"}),
                                  ("dev-attempts","A201",{"agent":"Arcanist","state":"reserved"})):
                p=s/"dispatcher"/folder;p.mkdir(parents=True)
                (p/(id+".json")).write_text(json.dumps({**row,**budget.stamp(self.values(0),self.now)}))
            a=budget.allocation(s,self.values(0),now=self.now)
            self.assertEqual(a["role_units"],{"Titan":1,"Phantom":0,"Atlas":0,"Sentinel":2,"Arcanist":1})
            self.assertEqual(a["reserved_units"],4)
            self.assertEqual(a["remaining_units"],12)
            self.assertTrue(budget.rank("Phantom",a)<budget.rank("Titan",a))
            self.assertTrue(budget.permits(a,"development"))
            b=budget.allocation(s,self.values(8),now=self.now)
            self.assertFalse(budget.permits(b,"development"))
            self.assertFalse(budget.permits(b,"triage"))
            self.assertEqual(budget.allocation(s,self.values(0),now=self.now+dt.timedelta(hours=6))["reserved_units"],0)
    def test_review_headroom(self):
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d)
            a=budget.allocation(state,self.values(8.9),now=self.now)
            self.assertFalse(budget.permits(a,"development"))
            self.assertTrue(budget.permits(a,"triage"))
            a["remaining_units"]=1
            self.assertFalse(budget.permits(a,"audit"))
            self.assertTrue(budget.permits(a,"triage"))
            with self.assertRaises(RuntimeError):budget.preflight(self.values(8),"development")
    def test_legacy_attempts_conservative(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"dispatcher/triage-attempts";p.mkdir(parents=True)
            (p/("T"+"a"*24+".json")).write_text(json.dumps({"day":"2026-12-10"}))
            self.assertEqual(budget.counts(pathlib.Path(d),now=self.now)["Sentinel"],1)
            self.assertEqual(budget.counts(pathlib.Path(d),now=self.now+dt.timedelta(hours=14))["Sentinel"],0)
