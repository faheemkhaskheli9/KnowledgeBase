"""Deterministic lexical routing of public knowledge repositories."""
import argparse
from collections import Counter
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Generic terms should not by themselves trigger a domain.
AMBIGUOUS = frozenset("science engineering development design systems system learning data mechanics business weather networks architecture simulation social balance control".split())


def catalog():
    return json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))["repositories"]


def tokens(value):
    return tuple(re.findall(r"\w+", value.casefold()))


def route(query):
    words = tokens(query)
    if not words:
        return []
    terms = set(words)
    records = catalog()
    keywords = {r["id"]: {tokens(k) for k in r["keywords"] if tokens(k)} for r in records}
    frequencies = Counter(k for keys in keywords.values() for k in keys)
    hits = []
    for r in records:
        # Allow an exact human-readable discipline name as a broad query.
        exact_title = words == tokens(r["title"])
        matches = []
        for key in keywords[r["id"]]:
            if len(key) == 1:
                if key[0] in terms and key[0] not in AMBIGUOUS:
                    matches.append(key)
            elif any(words[i:i+len(key)] == key for i in range(len(words)-len(key)+1)):
                matches.append(key)
        # More specific, uncommon multiword phrases carry more information.
        # Suppress individual tokens already covered by a matched longer phrase.
        covered = {word for key in matches if len(key) > 1 for word in key}
        matches = [key for key in matches if len(key) > 1 or key[0] not in covered]
        score = (8 if exact_title else 0) + sum(
            (2 * len(key) + max(0, 3-frequencies[key])) for key in matches
        )
        if score:
            hits.append(dict(score=score, **r))
    return sorted(hits, key=lambda r: (-r["score"], r["kind"] != "knowledge", r["id"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list", "search"])
    parser.add_argument("query", nargs="?", default="")
    args = parser.parse_args()
    result = catalog() if args.action == "list" else route(args.query)
    print(json.dumps(result, indent=2))
    return 0 if result else 1


if __name__ == "__main__":
    raise SystemExit(main())
