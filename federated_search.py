"""Offline topic discovery over pinned public indexes, not answer generation."""
import argparse
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
import json
import hashlib
import math
import re
from pathlib import Path
from urllib.parse import quote

from build_federated_index import MANIFEST, OUT, checked_manifest, normalize, safe_path
from router import route

OWNER = "faheemkhaskheli9"


@dataclass
class Topic:
    repo: str
    revision: str
    row: dict
    title: frozenset
    tags: frozenset
    terms: frozenset


def load_topics(output=OUT, manifest_path=MANIFEST):
    entries = []
    seen = set()
    sources = checked_manifest(manifest_path)
    snapshot = json.loads((output / "snapshot.json").read_text(encoding="utf-8"))
    if snapshot.get("schema_version") != 1 or snapshot.get("source_manifest_sha256") != hashlib.sha256(manifest_path.read_bytes()).hexdigest():
        raise ValueError("snapshot provenance mismatch; rebuild required")
    if set(snapshot["shards"]) != {s["repository"] for s in sources}:
        raise ValueError("snapshot shard coverage mismatch")
    for source in sources:
        repo, revision = source["repository"], source["revision"]
        indexes = {i["path"] for i in source["indexes"]}
        path = output / (repo + ".jsonl")
        raw = path.read_bytes()
        expected = snapshot["shards"][repo]
        if hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError(f"snapshot checksum mismatch: {repo}")
        rows = raw.decode("utf-8").splitlines()
        if not rows or len(rows) != expected["count"]:
            raise ValueError(f"empty or truncated topic snapshot: {repo}")
        for line in rows:
            r = json.loads(line)
            key = (repo, r["path"])
            if key in seen or not safe_path(r["path"]) or not r["path"].endswith(".md") or r["index"] not in indexes:
                raise ValueError(f"invalid or duplicate topic: {key}")
            if not isinstance(r["title"], str) or not r["title"].strip():
                raise ValueError(f"missing topic title: {key}")
            for name in ("tags", "terms"):
                if not isinstance(r[name], list) or not all(isinstance(x, str) for x in r[name]):
                    raise ValueError(f"invalid {name}: {key}")
                if r[name] != sorted(set(r[name])):
                    raise ValueError(f"noncanonical {name}: {key}")
            seen.add(key)
            entries.append(Topic(repo, revision, r, frozenset(normalize(r["title"])), frozenset(r["tags"]), frozenset(r["terms"])))
    return entries


class FederatedSearch:
    def __init__(self, topics=None):
        self.topics = load_topics() if topics is None else topics
        self.freq = Counter(word for topic in self.topics for word in topic.title | topic.tags | topic.terms)
        self.count = len(self.topics)

    def search(self, query, limit=10, repository=None):
        q = set(normalize(query))
        if not q or not self.count or limit < 1:
            return []
        hits = []
        for t in self.topics:
            if repository is not None and t.repo != repository:
                continue
            matches = q & (t.title | t.tags | t.terms)
            anchors = q & (t.title | t.tags)
            # Multiple content matches or a single exact title/tag query; avoid
            # returning arbitrary articles for one incidental description word.
            if not anchors:
                continue
            # Permit a partial topic match on a rare title term, but expose
            # matched terms so a caller sees what was not covered.
            rare_title = any(self.freq[w] <= 5 for w in q & t.title)
            if len(matches) < 2 and not (len(q) == 1 or rare_title):
                continue
            score = 0.0
            for w in matches:
                idf = math.log(1 + (self.count - self.freq[w] + .5) / (self.freq[w] + .5))
                weight = 3 if w in t.title else 2 if w in t.tags else 1
                score += weight * idf
            score *= (.5 + .5 * len(matches) / len(q))
            # Prefer a match with the concepts in title or tags.
            if not anchors:
                score *= .6
            path = t.row["path"]
            hits.append({
                "repository": t.repo, "revision": t.revision, "path": path,
                "title": t.row["title"], "source_index": t.row["index"],
                "status_reported": t.row["status_reported"], "date_reported": t.row["date_reported"],
                "score": round(score, 5), "matched_terms": sorted(matches),
                "url": f"https://github.com/{OWNER}/{t.repo}/blob/{t.revision}/{quote(path, safe='/')}",
                "index_url": f"https://github.com/{OWNER}/{t.repo}/blob/{t.revision}/{quote(t.row['index'], safe='/')}",
                "trust": "discovery-only; retrieve full topic and verify primary evidence; medical material requires clinical verification"
            })
        return sorted(hits, key=lambda h:(-h["score"], h["repository"], h["path"]))[:limit]

    def repositories(self, query):
        # Catalog priors and strongest distinct repository topic hits; no
        # preference for a repository simply because it contains many topics.
        base = route(query)
        # A pinned snapshot is not a live source. Without an explicit
        # catalog signal, don't route freshness-marked questions by topics.
        if not base and set(re.findall(r"\w+", query.casefold())) & {"today", "current", "latest", "now"}:
            return []
        topic_hits = self.search(query, limit=self.count)
        by_repo = {}
        for h in topic_hits:
            by_repo.setdefault(h["repository"], h)
        ordered_topic = sorted(by_repo.values(), key=lambda h:(-h["score"],h["repository"]))
        # Keep explicit catalog results as the primary route; append
        # evidence-backed candidates for previously missed domains.
        results = [{"id": h["id"], "score": h["score"], "basis": "catalog"} for h in base]
        seen = {h["id"] for h in results}
        for h in ordered_topic:
            if h["repository"] not in seen:
                results.append({"id": h["repository"], "score": h["score"], "basis": "topic-index"})
        return results


@lru_cache(maxsize=1)
def engine():
    return FederatedSearch()


def federated_route(query):
    return engine().repositories(query)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["search", "route"])
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--repository", help="restrict topic results to one knowledge repository")
    args = p.parse_args()
    if args.limit < 1:
        p.error("limit must be positive")
    e = engine()
    if args.action == "route":
        if args.repository:
            p.error("--repository only applies to search")
        rows = e.repositories(args.query)[:args.limit]
    else:
        rows = e.search(args.query, args.limit, args.repository)
    print(json.dumps(rows, indent=2, ensure_ascii=False))
    return 0 if rows else 1


if __name__ == "__main__":
    raise SystemExit(main())
