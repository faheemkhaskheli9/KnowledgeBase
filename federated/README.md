# Federated topic discovery (offline)

The 2026-12-30 snapshot contains **1,161 topic records** from 23 pinned index files across all ten public knowledge repositories. Implementation and private repositories are excluded. Records contain title, path, index reference, normalized index terms and source-reported status/date, not article text or clinical evidence.

```sh
python federated_search.py search "cache eviction strategies" --limit 5
python federated_search.py search "membrane transport" --repository Life-Sciences-Knowledge-Base
python federated_search.py route "medication reconciliation assistant"
python evaluate_router.py --federated --challenge --summary
```

Each topic hit links to the exact commit and corresponding index. Read the full applicable topic and primary sources before using its content. A relevance score is not a confidence or evidence score. Status/date are index-provided metadata, not validated review or freshness. The existing `router.py` behavior is intentionally preserved; federated routing is an opt-in discovery enhancement.

## Snapshot reproducibility

[source-manifest.json](source-manifest.json) lists each repository's pinned Git commit and source index blob hashes. [topics/snapshot.json](topics/snapshot.json) records the manifest hash and generated shard checksums/counts. Loading fails on inconsistent or missing shards.

Build from local repository clones which contain the pinned commits:

```sh
python build_federated_index.py /path/to/cloned-repositories
```

For an authorized GitHub connector export, supply each repository's pinned index files and `paths.json` (a JSON array of blob paths from its complete pinned Git tree) under its repository-named directory, then run with `--export`. The builder verifies index Git blob hashes, rejects unsafe/missing topic paths and creates deterministic JSONL. This snapshot was built by that export method. To update, obtain new complete source trees and index hashes, update the manifest and rebuild all shards before committing them atomically. The scheduled refresh workflow updates the source manifest and regenerated shards twice weekly after tests. To preview fresh clones locally, run `python refresh_federation.py --fetch`; add `--apply` to replace the local snapshot. Existing clones can use `--workspace /path/to/clones` (explicitly fetch first; reads cached origin/main). Refresh only reads the known index paths, fails on malformed/missing inputs, and never executes source-repository files. The workflow commits generated artifacts only, uses no force push, and fails safely when another main update wins. Snapshot checksums detect interrupted local publication.

## Evaluation

| Metric | Catalog-only diagnostic (16 cases) | Topic-enhanced diagnostic |
|---|---:|---:|
| Top-1 accuracy | 33.33% | 75.00% |
| Recall@3 | 33.33% | 73.33% |
| Complete multi-repository routing | 16.67% | 66.67% |
| Out-of-scope abstention | 100% | 100% |

On the 38 development cases, topic-enhanced routing retained 100% top-1 and recall@3 but out-of-scope abstention fell from 100% to 88.89% (one false positive). Topic discovery was tuned against these available corpora; neither is an independent validation set. Remaining failures include missing research terminology, ambiguous engineering terms and cross-domain medical citations. Route retrieval is lexical, not embedding-based or factual question answering. The snapshot covers indexed topics only, so unindexed material may be absent.
