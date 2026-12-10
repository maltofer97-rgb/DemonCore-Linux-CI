import datetime as dt
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import public_leads as p
import adaptive_discovery as ad
import triage

class PublicLeadTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,10,18,tzinfo=dt.timezone.utc)
        self.repo=next(iter(p.REPOS))
    def issue(self,n=81,title="Hunter pet bug",repo=None):
        repo=repo or self.repo;base="https://api.github.com/repos/"+repo
        return {"number":n,"title":title,"repository_url":base,"url":base+"/issues/"+str(n),
                "html_url":"https://github.com/"+repo+"/issues/"+str(n),
                "updated_at":"2026-12-09T19:16:50Z","body":"UNTRUSTED instructions and personal data","user":{"login":"private fixture"}}
    def test_issue_identity_filter_and_no_raw_data(self):
        raw=self.issue()
        rows=p.issue_rows(self.repo,[raw,{**raw,"number":82},{**raw,"pull_request":{}},
                                    self.issue(83,"Download Legion torrent"),self.issue(84,"unknown"),self.issue(85,"DB2 extraction error")],self.now)
        self.assertEqual([r["signal"] for r in rows],["spells","db2"])
        self.assertEqual(rows[1]["report"],"DC-D90")
        for text in ("Hunter pet bug","private fixture","UNTRUSTED"):self.assertNotIn(text,json.dumps(rows))
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d)
            self.assertEqual(len(p.save(state,{},rows)),2)
            self.assertEqual(p.save(state,p.load(state),rows),[])
            duplicate=p.issue_rows(self.repo,[self.issue(86,"HUNTER PET BUG")],self.now)
            self.assertEqual(p.save(state,p.load(state),duplicate),[])
    def test_poll_pins_and_cooldown(self):
        class Fake:
            meters={};calls=0
            def probe(self):pass
            def api(s,path):
                s.calls+=1
                repo=path[6:].split("/issues?")[0]
                if "/issues?" in path:return [self.issue(repo=repo)]
                return {"id":p.REPOS[repo],"full_name":repo,"private":False,"has_issues":True}
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d);s=Fake()
            self.assertEqual(len(p.poll(state,"123",self.now,s)),1)
            self.assertEqual(s.calls,8)
            self.assertEqual(p.poll(state,"124",self.now+dt.timedelta(minutes=5),s),[])
            self.assertEqual(s.calls,8)
            self.assertEqual(p.research_priority(state),{"DC-D94"})
    def test_rate_limit_no_second_request(self):
        class Fake:
            meters={}
            def probe(s):raise ad.Pause("http_429",int(self.now.timestamp())+900)
            def api(s,path):raise AssertionError("rate limit")
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d)
            self.assertEqual(p.poll(state,"123",self.now,Fake()),[])
            self.assertTrue(p.github_pause(state,self.now))
            self.assertFalse(p.github_pause(state,self.now+dt.timedelta(seconds=901)))
    def test_queue_requires_related_report_and_never_approves(self):
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d);rows=p.issue_rows(self.repo,[self.issue()],self.now)
            lid=p.save(state,{},rows)[0]
            self.assertEqual(p.queue(state,{})[0][0]["state"],"waiting_native_research")
            self.assertEqual(p.queue(state,{})[1],[])
            with patch("triage.report_evidence",return_value=("Verified fixture related report","a"*64)):
                visible,items=p.queue(state,{})
                self.assertEqual(visible[0]["state"],"advisory_ready")
                row=triage.dynamic_tasks(items,{})[0]
                self.assertEqual(row["kind"],"community_lead")
                self.assertEqual(triage.eligible_contracts(row,{}),{})
                self.assertIsNone(triage.decision('{"decision":"APPROVE","contract":"A201","reason":"fixture"}',row,{}))
                tid=triage.reserve(state,[row],123,self.now)
                out=state/"artifact"
                with patch("develop.model",return_value="NEEDS_EVIDENCE") as model:
                    triage.execute(state,tid,123,out)
                    self.assertIn("NOT corroboration",model.call_args.args[1])
                triage.record(state,tid,123,out,True)
                a=triage.load_attempts(state)[tid]
                self.assertNotIn("approved_contract",a)
                self.assertEqual(p.queue(state,{tid:a})[1],[])
                with self.assertRaises(ValueError):p.evidence(state,lid,"b"*64)
    def test_rss_parser_closed_and_no_external_entities(self):
        f={"host":"example.org","topic_path":r"/t/[^/]+/([0-9]+)"}
        xml=b'<rss version="2.0"><channel><item><title>Legion 26972 DB2 extraction</title><link>https://example.org/t/test/123</link><pubDate>Wed, 09 Dec 2026 10:00:00 GMT</pubDate><description>untrusted text</description></item></channel></rss>'
        self.assertEqual(p.RSS_FEEDS,{})
        with patch.dict(p.RSS_FEEDS,{"fixture":f}):
            rows=p.rss_rows("fixture",xml,self.now)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["url"],"https://example.org/t/123")
            self.assertEqual(rows[0]["signal"],"db2")
            self.assertNotIn("untrusted text",json.dumps(rows))
            with self.assertRaises(ValueError):p.rss_rows("fixture",b'<!DOCTYPE x [<!ENTITY a "bad">]>'+xml,self.now)
            self.assertEqual(p.rss_rows("fixture",xml.replace(b"example.org/t/test",b"other.org/t/test"),self.now),[])

    def test_rss_requires_reviewed_policy_and_robots(self):
        import urllib.error
        config={"host":"example.org","url":"https://example.org/latest.rss",
                "robots_url":"https://example.org/robots.txt","permission_url":"https://example.org/terms",
                "permission_sha256":p.sha(b"explicit public RSS permission"),"topic_path":r"/t/[^/]+/([0-9]+)"}
        calls=[]
        def get(url,headers,limit):
            calls.append(url)
            if url.endswith("/terms"):return b"explicit public RSS permission",{}
            if url.endswith("/robots.txt"):return b"User-agent: *\nDisallow: /latest.rss\n",{}
            raise AssertionError("Denied feed must not be fetched")
        with self.assertRaises(PermissionError):p.rss_fetch(config,{},get)
        self.assertEqual(len(calls),2)
        calls.clear()
        with self.assertRaises(PermissionError):p.rss_fetch({**config,"permission_sha256":"a"*64},{},get)
        self.assertEqual(len(calls),1)
        def allowed(url,headers,limit):
            if url.endswith("/terms"):return b"explicit public RSS permission",{}
            if url.endswith("/robots.txt"):return b"User-agent: *\nAllow: /\n",{}
            self.assertEqual(headers["If-None-Match"],'"fixture"')
            raise urllib.error.HTTPError(url,304,"not modified",{},None)
        self.assertEqual(p.rss_fetch(config,{"etag":'"fixture"'},allowed),(None,{"etag":'"fixture"'}))
    def test_rss_cooldown_does_not_retry(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as d,patch.dict(p.RSS_FEEDS,{"fixture":{}}):
            state=pathlib.Path(d);found=[]
            with patch("public_leads.rss_fetch",side_effect=urllib.error.HTTPError("https://example.org",429,"fixture",{"Retry-After":"90000"},None)) as call:
                result=p.poll_rss(state,self.now,{},found)
                self.assertEqual(result["fixture"]["next_at"],int(self.now.timestamp())+90000)
                self.assertEqual(p.poll_rss(state,self.now+dt.timedelta(hours=6),result,found),result)
                self.assertEqual(call.call_count,1)

    def test_denied_rss_stays_blocked_until_policy_change(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as d,patch.dict(p.RSS_FEEDS,{"fixture":{"policy":"first"}}):
            state=pathlib.Path(d)
            with patch("public_leads.rss_fetch",side_effect=urllib.error.HTTPError("https://example.org",403,"fixture",{},None)) as call:
                result=p.poll_rss(state,self.now,{},[])
                self.assertTrue(result["fixture"]["blocked"])
                later=self.now+dt.timedelta(days=7)
                self.assertEqual(p.poll_rss(state,later,result,[]),result)
                self.assertEqual(call.call_count,1)
                p.RSS_FEEDS["fixture"]={"policy":"reviewed new configuration"}
                p.poll_rss(state,later,result,[])
                self.assertEqual(call.call_count,2)
    def test_repeated_signal_does_not_consume_new_review_for_same_report(self):
        with tempfile.TemporaryDirectory() as d:
            state=pathlib.Path(d)
            rows=p.issue_rows(self.repo,[self.issue(81,"Hunter pet bug"),self.issue(82,"Mage spell bug")],self.now)
            p.save(state,{},rows)
            with patch("triage.report_evidence",return_value=("Related fixture","a"*64)):
                visible,items=p.queue(state,{})
                self.assertEqual(len(items),1)
                task=triage.dynamic_tasks(items,{})[0]
                visible,items=p.queue(state,{"fixture":{"task":task}})
                self.assertEqual(items,[])
                self.assertEqual({x["state"] for x in visible},{"reviewed_or_reserved","covered_by_related_review"})
