"""Evaluate repository routing; labels are development judgments, not ground truth."""
import argparse
import json
from pathlib import Path
from router import route

ROOT = Path(__file__).resolve().parent


def evaluate(cases, router=route):
    total = relevant = out_of_scope = top1 = all_top3 = abstain = found = possible = 0
    misses = []
    for c in cases:
        total += 1
        results = [r["id"] for r in router(c["query"])]
        expected = set(c["expected_top3"])
        if not expected:
            out_of_scope += 1
            if not results:
                abstain += 1
            else:
                misses.append({"id": c["id"], "query": c["query"], "expected": [], "actual": results[:3]})
            continue
        relevant += 1
        correct_top1 = bool(results and results[0] in c["acceptable_top1"])
        retrieved = set(results[:3])
        complete = expected <= retrieved
        top1 += correct_top1
        all_top3 += complete
        found += len(expected & retrieved)
        possible += len(expected)
        if not correct_top1 or not complete:
            misses.append({"id":c["id"],"query":c["query"],"expected":sorted(expected),"actual":results[:3]})
    def ratio(n, d):
        return round(n / d, 4) if d else None
    return {"cases": total, "in_scope": relevant, "out_of_scope": out_of_scope,
            "top1_accuracy": ratio(top1, relevant),
            "recall_at_3": ratio(found, possible),
            "all_expected_at_3": ratio(all_top3, relevant),
            "out_of_scope_abstention": ratio(abstain, out_of_scope), "misses": misses}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--federated", action="store_true", help="evaluate combined catalog and topic discovery")
    parser.add_argument("--challenge", action="store_true", help="report untuned diagnostic corpus")
    args = parser.parse_args()
    path = "evals/router-challenge.json" if args.challenge else "evals/router-cases.json"
    data = json.loads((ROOT / path).read_text(encoding="utf-8"))
    if args.federated:
        from federated_search import federated_route
        result = evaluate(data["cases"], federated_route)
    else:
        result = evaluate(data["cases"])
    if args.summary:
        result.pop("misses")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
