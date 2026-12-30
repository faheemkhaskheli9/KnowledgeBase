# Repository routing evaluation

Run `python evaluate_router.py` for development metrics and misses, or add `--challenge` for diagnostic cases (and `--summary` to omit misses). Top-1 is the fraction of in-scope questions where the first repository is acceptable. Recall@3 is the fraction of all expected repositories found among the first three. All-expected@3 measures complete multi-repository retrieval. Abstention is the fraction of out-of-scope questions producing no candidate.

Development comparison (38 manually authored cases, old lexical router versus phrase-aware routing):

| Metric | Old | Updated |
|---|---:|---:|
| Top-1 in-scope | 72.41% | 100% |
| Recall@3 | 69.05% | 100% |
| All expected@3 | 58.62% | 100% |
| Out-of-scope abstention | 66.67% | 100% |

The updated keywords and scoring were tuned against the development cases. These results are **not** out-of-sample evidence. After tuning, 16 additional diagnostic cases were authored, which were not used to tune keywords. They yield 33.33% top-1 and recall@3, 16.67% all-expected@3, and 100% out-of-scope abstention (4 examples). They expose gaps in paraphrase and unseen terminology. This is not an independent, representative benchmark. Next, derive routing candidates from versioned topic indexes and use independently authored and held-out questions.

These metrics assess repository selection, not topic-level retrieval, factual accuracy, or an LLM's answer quality. No external model or paid service is needed.
