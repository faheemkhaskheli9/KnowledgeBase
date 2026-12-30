"""Evaluate lexical topic discovery against curated repository/path labels."""
import argparse
import json
from pathlib import Path

from federated_search import FederatedSearch

ROOT = Path(__file__).resolve().parent


def evaluate(cases, engine, k=5):
    if k < 1 or not cases:
        raise ValueError("positive k and nonempty cases required")
    known = {(t.repo, t.row["path"]) for t in engine.topics}
    seen = set()
    positive = negative = hits = recovered = expected_count = abstentions = 0
    reciprocal = 0.0
    misses = []
    for case in cases:
        cid = case["id"]
        query = case["query"]
        refs = [(r["repository"], r["path"]) for r in case["expected"]]
        expected = set(refs)
        if not cid or cid in seen or not query.strip() or len(refs) != len(expected):
            raise ValueError(f"invalid case: {cid}")
        if expected - known:
            raise ValueError(f"stale benchmark labels: {cid}: {sorted(expected-known)}")
        seen.add(cid)
        actual = [(r["repository"], r["path"]) for r in engine.search(query, limit=k)]
        if not expected:
            negative += 1
            abstentions += not actual
            if actual:
                misses.append({"id":cid,"reason":"false-positive","retrieved":actual})
            continue
        positive += 1
        ranks = [i for i, ref in enumerate(actual, 1) if ref in expected]
        hits += bool(ranks)
        reciprocal += 1 / ranks[0] if ranks else 0
        recovered += len(set(actual) & expected)
        expected_count += len(expected)
        if not expected <= set(actual):
            misses.append({"id":cid,"reason":"missing-label","retrieved":actual,
                           "missing":sorted(expected-set(actual))})
    ratio = lambda n,d: round(n/d,4) if d else None
    return {"cases":len(cases),"k":k,"in_scope":positive,"out_of_scope":negative,
            "hit_rate":ratio(hits,positive),"recall":ratio(recovered,expected_count),
            "mrr":ratio(reciprocal,positive),"abstention":ratio(abstentions,negative),
            "misses":misses}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--k",type=int,default=5)
    p.add_argument("--summary",action="store_true")
    args=p.parse_args()
    cases=json.loads((ROOT/"evals/topic-diagnostic.json").read_text())["cases"]
    result=evaluate(cases,FederatedSearch(),args.k)
    if args.summary:
        result.pop("misses")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
