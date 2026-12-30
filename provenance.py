"""Revision-pinned topic/claim provenance and conservative review candidates."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import quote

from build_federated_index import checked_manifest
from federated_search import load_topics, OWNER
from knowledge_metadata import validate

ROOT = Path(__file__).resolve().parent
PILOT = ROOT / "metadata/pilot.json"
ASSERTIONS = ROOT / "metadata/assertions-pilot.json"
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def stable_id(kind, *parts):
    # Encode boundaries so different inputs never concatenate ambiguously.
    raw = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return kind + ":" + hashlib.sha256(raw.encode()).hexdigest()


def file_url(repo, revision, path):
    return f"https://github.com/{OWNER}/{repo}/blob/{revision}/{quote(path, safe='/')}"


def topic_key(repo, revision, path):
    return repo, revision, path


def topic_id(repo, revision, path):
    return stable_id("topic", repo, revision, path)


def claim_id(topic, claim):
    return stable_id("claim", topic["repository"], topic["revision"], topic["path"], claim["id"])


def graph(indexed, records, indexes, assertions=()):
    """Only explicit relationships from the pinned index and metadata manifests."""
    nodes, edges = {}, set()

    def add(kind, identity, **attrs):
        key = stable_id(kind, *identity)
        node = dict(id=key, kind=kind, **attrs)
        if key in nodes and nodes[key] != node:
            raise ValueError(f"inconsistent graph node: {key}")
        nodes[key] = node
        return key

    def edge(a, rel, b):
        if a not in nodes or b not in nodes:
            raise ValueError("unresolved graph edge")
        edges.add((a, rel, b))

    indexed_keys = {}
    for t in indexed:
        key = topic_key(t.repo, t.revision, t.row["path"])
        if key in indexed_keys:
            raise ValueError("duplicate indexed topic")
        index_key = (t.repo, t.revision, t.row["index"])
        if index_key not in indexes:
            raise ValueError("missing index provenance")
        repo_node = add("repository-revision", (t.repo, t.revision),
                        repository=t.repo, revision=t.revision)
        index_node = add("index", index_key, repository=t.repo, revision=t.revision,
                         path=t.row["index"], git_blob_sha=indexes[index_key],
                         url=file_url(*index_key))
        topic = add("topic", key, repository=t.repo, revision=t.revision, path=t.row["path"],
                    title=t.row["title"], status_reported=t.row["status_reported"],
                    date_reported=t.row["date_reported"], url=file_url(*key))
        edge(repo_node, "contains-index", index_node)
        edge(index_node, "indexes-topic", topic)
        indexed_keys[key] = topic

    attached, unmatched = 0, []
    for t in records:
        key = topic_key(t["repository"], t["revision"], t["path"])
        # Older or absent metadata must not attach to the current topic revision.
        if key not in indexed_keys:
            unmatched.append({"repository": key[0], "revision": key[1], "path": key[2]})
            continue
        attached += 1
        topic = indexed_keys[key]
        sources = {}
        for s in t["sources"]:
            # A source URL is a locator, not an endorsement. Link check details
            # belong to a citation observation, not the shared source URL.
            source = add("source", (s["url"],), url=s["url"])
            citation = add("citation", (*key, s["id"]), source_id=s["id"],
                           title=s["title"], link_checked_on=s["link_checked_on"],
                           link_valid_until=s["link_valid_until"])
            edge(citation, "points-to-source", source)
            sources[s["id"]] = citation
        for c in t["claims"]:
            claim = add("claim", (*key, c["id"]), claim_id=c["id"], text=c["text"],
                        locator=c["locator"], repository=key[0], revision=key[1], path=key[2],
                        metadata_status=t["status"], recorded_review=c["review"])
            edge(topic, "contains-claim", claim)
            for sid in c["source_ids"]:
                edge(claim, "cites", sources[sid])
        for s in t["simulations"]:
            sim = add("simulation", (*key, s["id"]), simulation_id=s["id"], runtime=s["runtime"],
                      randomness=s["randomness"], seed=s["seed"], assumptions=s["assumptions"])
            edge(topic, "has-simulation", sim)
            for field, rel in (("script", "has-code"), ("test", "has-test")):
                p = s[field]
                artifact = add("artifact", (key[0], key[1], p),
                               repository=key[0], revision=key[1], path=p,
                               url=file_url(key[0], key[1], p))
                edge(sim, rel, artifact)

    for assertion in assertions:
        claim = assertion["node"]
        if claim not in nodes:
            continue
        scope = dict(sorted(assertion["scope"].items()))
        proposition = add("proposition", (assertion["proposition"], scope),
                          proposition=assertion["proposition"], scope=scope)
        observation = add("assertion", (claim,), polarity=assertion["polarity"],
                          disposition="recorded-not-verified")
        edge(claim, "has-assertion", observation)
        edge(observation, "about-proposition", proposition)
    return {"schema_version": 1, "coverage": {"indexed_topics": len(indexed_keys),
            "metadata_topics_attached": attached, "metadata_topics_unmatched": sorted(unmatched, key=lambda t: (t["repository"], t["revision"], t["path"]))},
            "nodes": [nodes[k] for k in sorted(nodes)],
            "edges": [{"from": a, "relation": rel, "to": b} for a, rel, b in sorted(edges)],
            "notice": "Index and metadata provenance only; no external source, claim, or simulation correctness independently established."}


def exact_title(value):
    # Preserve token order; do not equate reversed phrases.
    return tuple(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def jaccard(a, b):
    return len(a & b) / len(a | b) if a or b else 0.0


def topic_ref(t):
    return {"repository": t.repo, "revision": t.revision, "path": t.row["path"],
            "title": t.row["title"], "url": file_url(t.repo, t.revision, t.row["path"])}


def duplicate_candidates(indexed):
    """Cross-repository title/tag overlap; never claim duplicate prose."""
    # Candidate generation through a title token inverted index avoids all-pairs
    # iteration and excludes matches based solely on generic descriptive words.
    postings = defaultdict(list)
    for i, t in enumerate(indexed):
        for token in t.title:
            postings[token].append(i)
    pairs = set()
    for indices in postings.values():
        for i, j in combinations(indices, 2):
            if indexed[i].repo != indexed[j].repo:
                pairs.add((i, j))
    # Include exact titles even when normalization removes every word.
    exact = defaultdict(list)
    for i, t in enumerate(indexed):
        name = exact_title(t.row["title"])
        if name:
            exact[name].append(i)
    for indices in exact.values():
        for i, j in combinations(indices, 2):
            if indexed[i].repo != indexed[j].repo:
                pairs.add((i, j))
    results = []
    for i, j in sorted(pairs):
        a, b = indexed[i], indexed[j]
        title_similarity = jaccard(a.title, b.title)
        tags_similarity = jaccard(a.tags, b.tags)
        same = exact_title(a.row["title"]) == exact_title(b.row["title"])
        if same:
            reason = "same-normalized-title"
        elif {"scenario", "chooser"} <= a.title and {"scenario", "chooser"} <= b.title:
            # Cross-domain navigation pages intentionally share conventions.
            continue
        elif ((len(a.title & b.title) >= 2 and title_similarity >= .4 and tags_similarity >= .25)
              or (a.title & b.title and len(a.tags & b.tags) >= 3 and tags_similarity >= .4)):
            reason = "title-and-tag-overlap"
        else:
            continue
        results.append({"left": topic_ref(a), "right": topic_ref(b), "reason": reason,
                        "title_jaccard": round(title_similarity, 4), "tag_jaccard": round(tags_similarity, 4),
                        "shared_title_terms": sorted(a.title & b.title), "shared_tags": sorted(a.tags & b.tags),
                        "disposition": "human-review-required"})
    return sorted(results, key=lambda r: (r["reason"] != "same-normalized-title",
                    -r["title_jaccard"], -r["tag_jaccard"], r["left"]["repository"],
                    r["left"]["path"], r["right"]["repository"], r["right"]["path"]))


def validate_assertions(data, records):
    """Require explicit, curated proposition keys and matching qualifiers."""
    if not isinstance(data, dict) or set(data) != {"schema_version", "assertions"} or data["schema_version"] != 1:
        raise ValueError("invalid assertion manifest")
    if not isinstance(data["assertions"], list):
        raise ValueError("assertions must be a list")
    available = {(t["repository"], t["revision"], t["path"], c["id"]): (t,c)
                 for t in records for c in t["claims"]}
    result, seen = [], set()
    for a in data["assertions"]:
        fields = {"repository", "revision", "path", "claim_id", "proposition", "scope", "polarity"}
        if not isinstance(a, dict) or set(a) != fields:
            raise ValueError("invalid assertion fields")
        key = tuple(a[k] for k in ("repository", "revision", "path", "claim_id"))
        if not all(isinstance(x, str) for x in key) or key not in available:
            raise ValueError("assertion references unknown pinned claim")
        if key in seen:
            raise ValueError("duplicate assertion for claim")
        seen.add(key)
        if not isinstance(a["proposition"], str) or not ID.fullmatch(a["proposition"]):
            raise ValueError("invalid proposition key")
        if a["polarity"] not in ("affirm", "deny"):
            raise ValueError("invalid assertion polarity")
        scope = a["scope"]
        if not isinstance(scope, dict) or not scope or any(
            not isinstance(k,str) or not ID.fullmatch(k) or not isinstance(v,str) or not v.strip()
            or v != v.strip() or v != v.casefold() for k,v in scope.items()
        ):
            raise ValueError("explicit normalized scope required")
        t, c = available[key]
        result.append({**a, "node": claim_id(t, c), "url": file_url(*key[:3]),
                       "locator": c["locator"], "text": c["text"]})
    return result


def contradiction_candidates(assertions):
    """Flag opposed polarity under identical curated proposition and scope only."""
    grouped = defaultdict(list)
    for a in assertions:
        grouped[(a["proposition"], tuple(sorted(a["scope"].items())))].append(a)
    results = []
    for (prop, scope), values in sorted(grouped.items()):
        for left, right in combinations(sorted(values, key=lambda a:a["node"]),2):
            if left["polarity"] != right["polarity"]:
                results.append({"proposition": prop, "scope": dict(scope),
                                "left": left, "right": right, "reason": "opposite-recorded-polarity",
                                "disposition": "human-review-required"})
    return results


def review_disagreements(records):
    """Flag recorded reviews of identical normalized claim text that disagree."""
    groups = defaultdict(list)
    for t in records:
        for c in t["claims"]:
            review = c["review"]
            if review and review["outcome"] in ("supports", "contradicts"):
                # Exact normalized text only; punctuation is retained.
                key = " ".join(unicodedata.normalize("NFKC", c["text"]).casefold().split())
                groups[key].append({"node": claim_id(t,c), "url": file_url(t["repository"],t["revision"],t["path"]),
                                    "text": c["text"], "review": review})
    return [{"left": a, "right": b, "reason": "opposed-recorded-review-of-same-text",
             "disposition": "human-review-required"}
            for key, items in sorted(groups.items())
            for a,b in combinations(sorted(items,key=lambda x:x["node"]),2)
            if a["review"]["outcome"] != b["review"]["outcome"]]


def load_inputs(manifest=PILOT, assertions_path=ASSERTIONS):
    indexes = {(r["repository"],r["revision"],i["path"]):i["blob_sha"]
               for r in checked_manifest() for i in r["indexes"]}
    repos = {k[0] for k in indexes}
    records = validate(json.loads(manifest.read_text(encoding="utf-8")), repos, date.today())
    assertions = validate_assertions(json.loads(assertions_path.read_text(encoding="utf-8")),records)
    return load_topics(), records, indexes, assertions


def trace(g, repo, path):
    starts = [n["id"] for n in g["nodes"] if n["kind"] == "topic" and n["repository"] == repo and n["path"] == path]
    if len(starts) != 1:
        return {"nodes": [], "edges": [], "notice": "topic not found or ambiguous"}
    chosen = set(starts)
    # Incoming index and revision; outgoing claim/citation/source/simulation/artifacts.
    for relation in ("indexes-topic", "contains-index"):
        chosen.update(e["from"] for e in g["edges"] if e["to"] in chosen and e["relation"] == relation)
    current = set(starts)
    while current:
        new = {e["to"] for e in g["edges"] if e["from"] in current} - chosen
        chosen.update(new)
        current = new
    return {"nodes": [n for n in g["nodes"] if n["id"] in chosen],
            "edges": [e for e in g["edges"] if e["from"] in chosen and e["to"] in chosen],
            "notice": g["notice"]}


def audit(indexed, records, assertions):
    duplicates = duplicate_candidates(indexed)
    contradictions = contradiction_candidates(assertions)
    disagreements = review_disagreements(records)
    return {"coverage": {"indexed_topics": len(indexed), "claims": sum(len(t["claims"]) for t in records),
                         "structured_assertions": len(assertions)},
            "duplicates": duplicates, "contradiction_candidates": contradictions,
            "review_disagreements": disagreements,
            "notice": "Candidates require human review; no candidate is proof, and no candidates does not establish consistency."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["graph", "trace", "audit", "summary"])
    p.add_argument("--repository")
    p.add_argument("--path")
    p.add_argument("--metadata", type=Path, default=PILOT)
    p.add_argument("--assertions", type=Path, default=ASSERTIONS)
    args = p.parse_args()
    indexed, records, indexes, assertions = load_inputs(args.metadata,args.assertions)
    if args.action in ("graph", "trace", "summary"):
        g = graph(indexed,records,indexes,assertions)
    if args.action == "graph":
        out = g
    elif args.action == "trace":
        if not args.repository or not args.path:
            p.error("trace requires --repository and --path")
        out = trace(g,args.repository,args.path)
    else:
        result = audit(indexed,records,assertions)
        if args.action == "audit":
            out = result
        else:
            out = {"coverage": g["coverage"], "nodes_by_kind": dict(sorted(Counter(n["kind"] for n in g["nodes"]).items())),
                   "edges":len(g["edges"]), "audit": {**result["coverage"],
                   "duplicate_candidates":len(result["duplicates"]),"contradiction_candidates":len(result["contradiction_candidates"]),
                   "review_disagreements":len(result["review_disagreements"])}, "notice":result["notice"]}
    print(json.dumps(out,ensure_ascii=False,indent=2))
    return 1 if args.action == "trace" and not out["nodes"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
