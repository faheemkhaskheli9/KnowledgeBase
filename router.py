import argparse,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def catalog():
    return json.loads((ROOT/"catalog.json").read_text(encoding="utf-8"))["repositories"]
def route(query):
    terms=set(re.findall(r"\w+",query.casefold()))
    hits=[]
    for r in catalog():
        score=len(terms & set(r["keywords"]))
        if score: hits.append(dict(score=score,**r))
    return sorted(hits,key=lambda r:(-r["score"],r["kind"]!="knowledge",r["id"]))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["list","search"])
    parser.add_argument("query",nargs="?",default="")
    args=parser.parse_args()
    result=catalog() if args.action=="list" else route(args.query)
    print(json.dumps(result,indent=2))
    return 0 if result else 1
if __name__=="__main__": raise SystemExit(main())
