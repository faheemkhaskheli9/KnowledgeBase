# Federated topic discovery (offline)

The 2026-12-30 partially refreshed snapshot contains **1,186 topic records** from 28 pinned index files across all ten public knowledge repositories. Physical Sciences (48), Engineering (18) and Life Sciences (12) use their updated pinned revisions; the other seven shards retain their previously pinned revisions. Implementation and private repositories are excluded. Records contain title, path, index reference, normalized index terms and source-reported status/date, not article text or clinical evidence.

```sh
python federated_search.py search "cache eviction strategies" --limit 5
python federated_search.py search "membrane transport" --repository Life-Sciences-Knowledge-Base
python federated_search.py route "medication reconciliation assistant"
python evaluate_router.py --federated --challenge --summary
```

Each topic hit links to the exact commit and corresponding index. Read the full applicable topic and primary sources before using its content. A relevance score is not a confidence or evidence score. Status/date are index-provided metadata, not validated review or freshness. The existing `router.py` behavior is intentionally preserved; federated routing is an opt-in discovery enhancement.

The 2026-12-31 partial refresh verified all nine Life Sciences index blob hashes and the pinned paths; the Life Sciences shard now contains 19 topics (seven new agricultural science topics), bringing total records to 1,193. All other shards retain their existing pins and checksums. Prior evaluation figures below are historical; the federation regression suite passed on this refresh.

## Snapshot reproducibility

[source-manifest.json](source-manifest.json) lists each repository's pinned Git commit and source index blob hashes. [topics/snapshot.json](topics/snapshot.json) records the manifest hash and generated shard checksums/counts. Loading fails on inconsistent or missing shards.

Build from local repository clones which contain the pinned commits:

```sh
python build_federated_index.py /path/to/cloned-repositories
```

For an authorized GitHub connector export, supply each repository's pinned index files and `paths.json` (a JSON array of blob paths from its complete pinned Git tree) under its repository-named directory, then run with `--export`. The builder verifies index Git blob hashes, rejects unsafe/missing topic paths and creates deterministic JSONL. The initial snapshot was built by that export method. This partial refresh verified each of the 78 updated topic paths individually at its pinned revision and checked all 20 updated index blob hashes; untouched shards retain their original checksums. To update, obtain new complete source trees and index hashes, update the manifest and rebuild all shards before committing them atomically. The scheduled refresh workflow updates the source manifest and regenerated shards twice weekly after tests. To preview fresh clones locally, run `python refresh_federation.py --fetch`; add `--apply` to replace the local snapshot. Existing clones can use `--workspace /path/to/clones` (explicitly fetch first; reads cached origin/main). Refresh retains known index paths and discovers top-level domain indexes in the three consolidated science/engineering repositories only when their README.md, AGENTS.md and SOURCES.md are present; it fails on malformed/missing inputs, and never executes source-repository files. The workflow commits generated artifacts only, uses no force push, and fails safely when another main update wins. Snapshot checksums detect interrupted local publication.

## Evaluation

| Metric | Catalog-only diagnostic (16 cases) | Topic-enhanced diagnostic |
|---|---:|---:|
| Top-1 accuracy | 33.33% | 75.00% |
| Recall@3 | 33.33% | 73.33% |
| Complete multi-repository routing | 16.67% | 66.67% |
| Out-of-scope abstention | 100% | 100% |

On the 38 development cases, topic-enhanced routing retained 100% top-1 and recall@3 but out-of-scope abstention fell from 100% to 88.89% (one false positive). Topic discovery was tuned against these available corpora; neither is an independent validation set. Remaining failures include missing research terminology, ambiguous engineering terms and cross-domain medical citations. Route retrieval is lexical, not embedding-based or factual question answering. The snapshot covers indexed topics only, so unindexed material may be absent.

## Topic-level diagnostic (18 curated cases)

Run `python evaluate_topics.py --summary` or omit the flag to inspect misses. At k=5, the updated snapshot recorded hit rate 78.57%, recall 80%, MRR 0.7143 and abstention 100% (four out-of-scope examples). The corpus is authored for the populated science and engineering domains, not independently sampled, and labels are not exhaustive judgments. Misses include climate transient response, bounded feedback and symbolic inheritance paraphrases. Search ranking was not tuned against these cases. The original routing comparison above refers to the initial snapshot; the refreshed 16-case routing diagnostic has top-1 83.33%, recall@3 73.33%, all-expected@3 66.67%, and abstention 100%.

The three pilot claim manifests in provenance remain pinned to historical revisions; they must not be attached to a refreshed topic without explicit re-verification. No scientific review is implied by indexing.
