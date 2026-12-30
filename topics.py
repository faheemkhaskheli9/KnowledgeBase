"""Federated topic discovery from committed public repository indexes (offline)."""
import argparse
from collections import Counter
import json
from math import log
from pathlib import Path, PurePosixPath
import re
import subprocess
from urllib.parse import quote, urlsplit
from router import catalog, tokens

PILOT = frozenset({"Mathematics-Knowledge-Base", "Scientific-Research-Knowledge-Base", "Social-Sciences-Knowledge-Base"})
MAX_INDEX = 2_000_000

def safe_path(value):
    return (isinstance(value, str) and bool(value) and not value.startswith("/")
            and all(re.fullmatch(r"[A-Za-z0-9_.-]+", p) and p not in (".", "..") for p in value.split("/"))
            and PurePosixPath(value).suffix == ".md")

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE, timeout=15)

def normalize(records, repo, revision, exists):
    if repo["id"] not in PILOT or repo["visibility"] != "public" or repo["kind"] != "knowledge":
        raise ValueError("repository not in supported public pilot")
    if not re.fullmatch(r"[a-f0-9]{40}", revision) or not isinstance(records, list):
        raise ValueError("invalid revision or index format")
    seen_ids, seen_paths, result = set(), set(), []
    for r in records:
        if not isinstance(r, dict) or not all(isinstance(r.get(k),str) and r[k].strip() for k in ("id","title","domain","status","path")):
            raise ValueError("invalid index record")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", r["id"]) or not safe_path(r["path"]) or r["id"] in seen_ids or r["path"] in seen_paths:
            raise ValueError("invalid or duplicate topic identity")
        if not exists(r["path"]):
            raise ValueError("topic not present in pinned revision: "+r["path"])
        if r["status"] not in {"draft","reviewed","review-recorded"}:
            raise ValueError("unknown topic status")
        for field in ("tags","sources"):
            if not isinstance(r.get(field),list) or not r[field] or not all(isinstance(x,str) and x.strip() for x in r[field]):
                raise ValueError("invalid "+field)
        for source in r["sources"]:
            u=urlsplit(source)
            if u.scheme!="https" or not u.hostname or u.username or u.password:
                raise ValueError("invalid source")
        seen_ids.add(r["id"]);seen_paths.add(r["path"])
        result.append(dict(repository=repo["id"],revision=revision,id=r["id"],title=r["title"],
                           path=r["path"],domain=r["domain"],tags=r["tags"],status=r["status"],
                           sources=r["sources"],url=repo["url"]+"/blob/"+revision+"/"+quote(r["path"],safe="/")))
    return result

def build(checkouts):
    """Read only public pilot names, committed index blobs and regular committed topic paths."""
    records={r["id"]:r for r in catalog() if r["id"] in PILOT and r["visibility"]=="public" and r["kind"]=="knowledge"}
    topics, diagnostics=[],[]
    for name,repo in sorted(records.items()):
        root=Path(checkouts)/name
        if not root.is_dir() or root.is_symlink():
            diagnostics.append({"repository":name,"error":"checkout missing or symlink"});continue
        try:
            origin=git(root,"config","--get","remote.origin.url").decode().strip()
            if origin not in (repo["url"],repo["url"]+".git"):
                raise ValueError("checkout origin does not match public catalog")
            revision=git(root,"rev-parse","HEAD").decode().strip()
            if revision != git(root,"rev-parse","refs/remotes/origin/main").decode().strip():
                raise ValueError("HEAD does not match cached origin/main; fetch or checkout explicitly")
            if not re.fullmatch(r"[a-f0-9]{40}",revision): raise ValueError("invalid HEAD")
            # Reject symlinks and gitlinks; never execute files from source repos.
            lines=git(root,"ls-tree","-rlz",revision).split(b"\0")
            sizes={}
            for item in lines:
                if not item:continue
                meta,path=item.split(b"\t",1);mode,kind,sha,size=meta.decode().split()
                if mode in ("100644","100755") and kind=="blob":
                    sizes[path.decode("utf-8")]=int(size)
            if "index.json" not in sizes or sizes["index.json"]>MAX_INDEX:
                raise ValueError("missing/oversized index")
            data=json.loads(git(root,"show",revision+":index.json"))
            topics.extend(normalize(data,repo,revision,lambda path:path in sizes))
        except (ValueError, OSError, subprocess.SubprocessError, UnicodeError) as exc:
            diagnostics.append({"repository":name,"error":type(exc).__name__+": "+str(exc)[:160]})
    return {"schema_version":1,"supported":sorted(records),"topics":topics,"diagnostics":diagnostics}

def search(snapshot,query,limit=5):
    if type(limit) is not int or not 1<=limit<=50: raise ValueError("limit must be 1..50")
    words=set(tokens(query))
    words-={"a","an","the","what","is","how","of","and","in","for","to","on","with","from","do","does","can","explain"}
    rows=snapshot["topics"]
    term_sets=[set(tokens(" ".join([r["title"],r["domain"],*r["tags"]]))) for r in rows]
    df=Counter(t for terms in term_sets for t in terms)
    matches=[]
    for r,terms in zip(rows,term_sets):
        hits=terms & words
        if not hits:continue
        title_terms=set(tokens(r["title"]))
        score=sum(log((1+len(rows))/(1+df[t]))+1+(t in title_terms) for t in hits)
        matches.append(dict(r,score=round(score,6),matched_terms=sorted(hits)))
    return sorted(matches,key=lambda r:(-r["score"],r["repository"],r["id"]))[:limit]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=["build","search"])
    p.add_argument("value",help="parent checkout directory for build; query for search")
    p.add_argument("--snapshot",type=Path,default=Path("topic-snapshot.json"));p.add_argument("--limit",type=int,default=5)
    args=p.parse_args()
    if args.action=="build":
        snapshot=build(args.value)
        args.snapshot.write_text(json.dumps(snapshot,indent=2)+"\n",encoding="utf-8")
        print(json.dumps({"topics":len(snapshot["topics"]),"diagnostics":snapshot["diagnostics"]},indent=2))
        return 1 if snapshot["diagnostics"] else 0
    snapshot=json.loads(args.snapshot.read_text(encoding="utf-8"))
    result=search(snapshot,args.value,args.limit)
    print(json.dumps({"results":result,"diagnostics":snapshot["diagnostics"],"scope":snapshot["supported"]},indent=2))
    return 0 if result else 1
if __name__=="__main__":raise SystemExit(main())
