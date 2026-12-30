"""Compare fixed lexical and latent-semantic retrieval on named diagnostics."""
import argparse
import hashlib
import json
from pathlib import Path

from evaluate_topics import evaluate
from hybrid_search import HybridSearch

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite",choices=["diagnostic","breadth"],default="diagnostic")
    parser.add_argument("--k",type=int,default=5)
    parser.add_argument("--summary",action="store_true")
    args = parser.parse_args()
    if not 1 <= args.k <= 50:
        parser.error("k must be between 1 and 50")
    path=ROOT/"evals"/f"topic-{args.suite}.json"
    raw=path.read_bytes()
    cases=json.loads(raw)["cases"]
    h=HybridSearch()
    report={"suite":args.suite,"suite_sha256":hashlib.sha256(raw).hexdigest(),
            "topic_count":len(h.topics)}
    for name,engine in [("lexical",h.lexical),("hybrid",h)]:
        metrics=evaluate(cases,engine,args.k)
        if args.summary:
            metrics.pop("misses")
        report[name]=metrics
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
