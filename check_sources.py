"""Report recorded source freshness and optionally probe allowlisted HTTPS links.

A successful probe is only reachability, not evidence support or expert review.
Never read or execute remote content, write review state or change citations.
"""
import argparse
from datetime import date
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import (HTTPRedirectHandler, ProxyHandler, Request, build_opener)

from knowledge_metadata import validate

ROOT=Path(__file__).resolve().parent
PILOT=ROOT/"metadata/pilot.json"
POLICY=ROOT/"metadata/citation-hosts.json"


class PolicyError(ValueError):
    pass


def approved_url(value,allowed):
    try:
        p=urlsplit(value)
        if (p.scheme!="https" or p.username is not None or p.password is not None
                or p.hostname not in allowed or p.port not in (None,443)):
            raise PolicyError("URL outside explicit HTTPS host policy")
        if any(c.isspace() or ord(c)<32 for c in value):
            raise PolicyError("invalid URL characters")
    except ValueError as exc:
        if isinstance(exc,PolicyError):
            raise
        raise PolicyError("invalid URL") from None
    # Fragments locate evidence but are not transmitted in HTTP.
    return urlunsplit((p.scheme,p.netloc,p.path,p.query,""))


def load_policy(path=POLICY):
    data=json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version")!=1 or not isinstance(data.get("hosts"),list):
        raise ValueError("invalid citation host policy")
    hosts=set(data["hosts"])
    if not hosts or len(hosts)!=len(data["hosts"]) or any(
        not isinstance(h,str) or h!=h.casefold() or "." not in h
        or not all(c.isalnum() or c in ".-" for c in h) for h in hosts
    ):
        raise ValueError("invalid citation host allowlist")
    return hosts


class RestrictedRedirect(HTTPRedirectHandler):
    max_redirections=4
    max_repeats=2

    def __init__(self,allowed):
        self.allowed=allowed
        super().__init__()

    def redirect_request(self,req,fp,code,msg,headers,newurl):
        # Explicitly revalidate every redirect; fail closed on policy change.
        safe=approved_url(newurl,self.allowed)
        return Request(safe,headers={"User-Agent":"KnowledgeBase-Source-Check/1",
                       "Range":"bytes=0-0"} if req.get_method()=="GET" else
                       {"User-Agent":"KnowledgeBase-Source-Check/1"},method=req.get_method())


def probe(url,allowed,opener=None):
    try:
        clean=approved_url(url,allowed)
    except PolicyError as exc:
        return {"state":"blocked","detail":str(exc)}
    if opener is None:
        opener=build_opener(ProxyHandler({}),RestrictedRedirect(allowed)).open
    for method in ("HEAD","GET"):
        headers={"User-Agent":"KnowledgeBase-Source-Check/1","Accept":"*/*"}
        if method=="GET":
            headers["Range"]="bytes=0-0"
        try:
            # Only response status and final location are used; the body is
            # never read even if a server ignores Range.
            with opener(Request(clean,headers=headers,method=method),timeout=12) as response:
                approved_url(response.geturl(),allowed)
                status=response.status
            state="reachable" if 200<=status<300 else "unverified"
            return {"state":state,"http_status":status,"method":method}
        except HTTPError as exc:
            if method=="HEAD" and exc.code in (405,501):
                continue
            if exc.code in (404,410):
                return {"state":"missing","http_status":exc.code,"method":method}
            return {"state":"unverified","http_status":exc.code,"method":method}
        except PolicyError as exc:
            return {"state":"blocked","detail":str(exc)}
        except (URLError,TimeoutError,OSError,ValueError):
            return {"state":"unverified","detail":"network or TLS failure","method":method}
    return {"state":"unverified","detail":"method unavailable"}


def freshness(s,as_of):
    if s["link_checked_on"] is None:
        return "not-recorded"
    return "expired" if date.fromisoformat(s["link_valid_until"])<as_of else "within-recorded-window"


def report(records,as_of,allowed,remote=False,opener=None):
    results=[]
    seen={}
    for t in records:
        for s in t["sources"]:
            url=s["url"]
            if remote and url not in seen:
                seen[url]=probe(url,allowed,opener)
            results.append({"repository":t["repository"],"revision":t["revision"],"path":t["path"],
                            "source_id":s["id"],"url":url,"recorded_freshness":freshness(s,as_of),
                            "recorded_link_checked_on":s["link_checked_on"],
                            "recorded_link_valid_until":s["link_valid_until"],
                            "probe":seen.get(url,{"state":"not-run"})})
    return {"as_of":as_of.isoformat(),"source_observations":len(results),
            "unique_urls":len({r["url"] for r in results}),"results":results,
            "notice":"Reachability is not source correctness, currency, claim support or independent review. No metadata is changed."}


def exit_status(result,remote):
    if not remote:
        return 0
    states={r["probe"]["state"] for r in result["results"]}
    return 1 if states & {"blocked","missing"} else 2 if states & {"unverified"} else 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--metadata",type=Path,default=PILOT)
    p.add_argument("--as-of",type=date.fromisoformat,default=date.today())
    p.add_argument("--remote",action="store_true",help="opt-in bounded link reachability probes")
    args=p.parse_args()
    catalog=json.loads((ROOT/"catalog.json").read_text(encoding="utf-8"))
    allowed_repos={r["id"] for r in catalog["repositories"] if r["visibility"]=="public" and r["kind"]=="knowledge"}
    records=validate(json.loads(args.metadata.read_text(encoding="utf-8")),allowed_repos,args.as_of)
    result=report(records,args.as_of,load_policy(),args.remote)
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return exit_status(result,args.remote)


if __name__=="__main__":
    raise SystemExit(main())
