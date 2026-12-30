"""Offline validation and conservative evidence assessment for knowledge manifests."""
import argparse
from datetime import date
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SHA = re.compile(r"[0-9a-f]{40}")
PATH = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(record, names, label):
    require(isinstance(record, dict) and set(record) == set(names.split()), f"{label}: invalid fields")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def ident(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def relative(value):
    return isinstance(value, str) and PATH.fullmatch(value) is not None and not any(
        p in (".", "..") for p in value.split("/")
    )


def iso(value, label):
    require(isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value), f"{label}: invalid date")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{label}: invalid date") from None


def https(value):
    if not nonempty(value) or any(c.isspace() for c in value):
        return False
    try:
        url = urlsplit(value)
        return url.scheme == "https" and bool(url.hostname) and not url.username and not url.password
    except ValueError:
        return False


def unique_ids(records, label):
    require(isinstance(records, list) and records, f"{label}: expected nonempty list")
    ids = []
    for r in records:
        require(isinstance(r, dict) and ident(r.get("id")), f"{label}: invalid id")
        ids.append(r["id"])
    require(len(ids) == len(set(ids)), f"{label}: duplicate id")
    return set(ids)


def validate(manifest, repositories, as_of):
    fields(manifest, "schema_version topics", "manifest")
    require(type(manifest["schema_version"]) is int and manifest["schema_version"] == 1, "unsupported schema")
    topics = manifest["topics"]
    require(isinstance(topics, list) and topics, "topics must be nonempty")
    seen_ids, seen_paths = set(), set()
    for t in topics:
        fields(t, "repository id path revision title domain tags status sources claims simulations", "topic")
        require(isinstance(t["repository"], str) and t["repository"] in repositories, "unknown or private repository")
        require(ident(t["id"]) and ident(t["domain"]) and nonempty(t["title"]), "invalid topic identity")
        key = (t["repository"], t["id"])
        path_key = (t["repository"], t["path"]) if isinstance(t["path"], str) else None
        require(relative(t["path"]) and t["path"].endswith(".md"), "invalid topic path")
        require(key not in seen_ids and path_key not in seen_paths, "duplicate topic identity/path")
        seen_ids.add(key)
        seen_paths.add(path_key)
        require(isinstance(t["revision"], str) and SHA.fullmatch(t["revision"]), "revision must be full commit SHA")
        require(t["status"] in ("draft", "review-recorded"), "invalid topic status")
        require(isinstance(t["tags"], list) and t["tags"] and all(nonempty(tag) for tag in t["tags"]), "invalid tags")
        source_ids = unique_ids(t["sources"], "sources")
        sources = {}
        for s in t["sources"]:
            fields(s, "id title url link_checked_on link_valid_until", "source")
            require(nonempty(s["title"]) and https(s["url"]), "source must have title and HTTPS URL without credentials")
            checked, expiry = s["link_checked_on"], s["link_valid_until"]
            require((checked is None) == (expiry is None), "source check date and expiry must be paired")
            if checked is not None:
                require(iso(checked, "source check") <= as_of, "future source check date")
                require(iso(expiry, "source expiry") >= iso(checked, "source check"), "source expiry before check")
            sources[s["id"]] = s
        unique_ids(t["claims"], "claims")
        for c in t["claims"]:
            fields(c, "id text locator source_ids review", "claim")
            require(nonempty(c["text"]) and nonempty(c["locator"]), "claim text and locator required")
            refs = c["source_ids"]
            require(isinstance(refs, list) and refs and all(isinstance(ref, str) and ref in source_ids for ref in refs), "claim has unresolved source")
            require(len(set(refs)) == len(refs), "duplicate claim source")
            if c["review"] is not None:
                r = c["review"]
                fields(r, "reviewer role reviewed_on outcome", "review")
                require(nonempty(r["reviewer"]) and nonempty(r["role"]), "review provenance required")
                require(iso(r["reviewed_on"], "review") <= as_of, "future review date")
                require(r["outcome"] in ("supports", "contradicts", "inconclusive"), "invalid outcome")
        require(isinstance(t["simulations"], list), "simulations must be a list")
        if t["simulations"]:
            unique_ids(t["simulations"], "simulations")
        for s in t["simulations"]:
            fields(s, "id script test runtime dependencies randomness seed output assumptions", "simulation")
            require(relative(s["script"]) and relative(s["test"]), "unsafe simulation path")
            require(s["script"].endswith(".py") and s["test"].endswith(".py") and s["script"] != s["test"], "Python script and distinct tests required")
            require(PurePosixPath(s["script"]).parent == PurePosixPath(s["test"]).parent, "simulation tests must be colocated")
            require(nonempty(s["runtime"]) and isinstance(s["dependencies"], list) and all(nonempty(d) for d in s["dependencies"]), "invalid runtime/dependencies")
            require(s["randomness"] in ("deterministic", "seeded"), "simulation randomness must be reproducible")
            require((s["randomness"] == "deterministic" and s["seed"] is None) or (s["randomness"] == "seeded" and type(s["seed"]) is int), "invalid random seed")
            require(s["output"] == "csv" and nonempty(s["assumptions"]), "simulation output/assumptions required")
        if t["status"] == "review-recorded":
            require(all(c["review"] is not None for c in t["claims"]), "review status without claim review")
    return topics


def assess(topic, as_of):
    """Metadata indicators only: not a factual, clinical or source verification."""
    sources = {s["id"]: s for s in topic["sources"]}
    claims = []
    for claim in topic["claims"]:
        reasons = []
        for sid in claim["source_ids"]:
            s = sources[sid]
            if s["link_checked_on"] is None:
                reasons.append(f"link-unchecked:{sid}")
            elif iso(s["link_valid_until"], "expiry") < as_of:
                reasons.append(f"link-stale:{sid}")
        review = claim["review"]
        if review is None:
            reasons.append("no-recorded-claim-review")
        elif review["outcome"] != "supports":
            reasons.append("review-" + review["outcome"])
        if topic["status"] == "draft":
            reasons.append("topic-draft")
        claims.append({"id": claim["id"], "assessment": "needs-review" if reasons else "review-recorded", "reasons": reasons})
    return {
        "repository": topic["repository"], "id": topic["id"],
        "assessment": "needs-review" if any(c["reasons"] for c in claims) else "review-recorded",
        "claims": claims,
        "simulation_count": len(topic["simulations"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="?", type=Path, default=ROOT / "metadata/pilot.json")
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    repos = {r["id"] for r in catalog["repositories"] if r["visibility"] == "public" and r["kind"] == "knowledge"}
    try:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        topics = validate(data, repos, args.as_of)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"Invalid metadata: {exc}\n")
    print(json.dumps({"as_of": args.as_of.isoformat(), "topics": [assess(t, args.as_of) for t in topics]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
