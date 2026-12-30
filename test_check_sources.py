import copy
from datetime import date
import json
import unittest
from urllib.error import HTTPError, URLError
from urllib.request import Request
from check_sources import (PILOT, RestrictedRedirect, approved_url, exit_status,
                           freshness, load_policy, probe, report, PolicyError)


class Response:
    def __init__(self,url,status=200):
        self.url=url
        self.status=status
    def geturl(self):
        return self.url
    def __enter__(self):
        return self
    def __exit__(self,*args):
        pass


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.allowed=load_policy()
        self.records=json.loads(PILOT.read_text())["topics"]
        self.as_of=date(2026,12,30)

    def test_offline_unknown_dates_and_no_network(self):
        def fail(*args,**kwargs):
            self.fail("offline check attempted network")
        out=report(self.records,self.as_of,self.allowed,opener=fail)
        self.assertEqual(out["unique_urls"],3)
        self.assertTrue(all(r["recorded_freshness"]=="not-recorded" and r["probe"]["state"]=="not-run" for r in out["results"]))
        self.assertEqual(exit_status(out,False),0)

    def test_recorded_expiry_not_reverification(self):
        s={"link_checked_on":"2026-10-01","link_valid_until":"2026-12-29"}
        self.assertEqual(freshness(s,self.as_of),"expired")
        s["link_valid_until"]="2026-12-30"
        self.assertEqual(freshness(s,self.as_of),"within-recorded-window")

    def test_url_policy(self):
        for url in ("http://openstax.org/x","https://openstax.org.evil.test/x","https://user@openstax.org/",
                    "https://openstax.org:444/x","https://127.0.0.1/","https://openstax.org/\nsecret"):
            with self.subTest(url=url),self.assertRaises(PolicyError):
                approved_url(url,self.allowed)
        self.assertEqual(approved_url("https://openstax.org/test#p=5",self.allowed),"https://openstax.org/test")

    def test_redirect_policy(self):
        handler=RestrictedRedirect(self.allowed)
        req=Request("https://openstax.org/start",method="HEAD")
        with self.assertRaises(PolicyError):
            handler.redirect_request(req,None,302,"redirect",{},"https://internal.invalid/secret")
        result=handler.redirect_request(req,None,302,"redirect",{},"https://openstax.org/next")
        self.assertEqual(result.get_method(),"HEAD")

    def test_head_fallback_bounded_get(self):
        calls=[]
        def opener(req,timeout):
            calls.append(req.get_method())
            if req.get_method()=="HEAD":
                raise HTTPError(req.full_url,405,"HEAD not supported",{},None)
            self.assertEqual(req.get_header("Range"),"bytes=0-0")
            return Response(req.full_url,206)
        result=probe("https://openstax.org/test",self.allowed,opener)
        self.assertEqual(calls,["HEAD","GET"])
        self.assertEqual(result["state"],"reachable")
        self.assertEqual(result["method"],"GET")

    def test_failure_classes(self):
        for code,expected in ((404,"missing"),(410,"missing"),(403,"unverified"),(429,"unverified"),(503,"unverified")):
            def opener(req,timeout):
                raise HTTPError(req.full_url,code,"test",{},None)
            self.assertEqual(probe("https://openstax.org/x",self.allowed,opener)["state"],expected)
        def network(req,timeout):
            raise URLError("network")
        self.assertEqual(probe("https://openstax.org/x",self.allowed,network)["state"],"unverified")
        self.assertEqual(probe("https://evil.test/x",self.allowed,network)["state"],"blocked")

    def test_report_deduplicates_and_preserves_metadata(self):
        records=copy.deepcopy(self.records)
        records[1]["sources"][0]["url"]=records[0]["sources"][0]["url"]
        before=copy.deepcopy(records)
        calls=[]
        def opener(req,timeout):
            calls.append(req.full_url)
            return Response(req.full_url)
        out=report(records,self.as_of,self.allowed,remote=True,opener=opener)
        self.assertEqual(len(calls),2)
        self.assertEqual(len(out["results"]),3)
        self.assertEqual(records,before)
        self.assertEqual(exit_status(out,True),0)
        out["results"][0]["probe"]={"state":"missing"}
        self.assertEqual(exit_status(out,True),1)
        out["results"][0]["probe"]={"state":"unverified"}
        self.assertEqual(exit_status(out,True),2)
