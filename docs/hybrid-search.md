# Experimental offline hybrid topic retrieval

The optional engine combines existing lexical ranking and local latent semantic
analysis (TF-IDF + seeded truncated SVD) using reciprocal rank fusion. It fits on
the validated, revision-pinned topic index metadata, not article bodies. No
model download, external API, credentials, cache, or source-file execution is
needed. Python 3.12:

```sh
python -m pip install -r requirements-hybrid.txt
python hybrid_search.py "simple harmonic oscillator mechanical damping"
python evaluate_hybrid.py --suite diagnostic --summary
python evaluate_hybrid.py --suite breadth --summary
```

Lexical retrieval remains the default in the router, existing CLI and MCP.
Hybrid is a reranker: it cannot return a topic rejected by the lexical engine.
Latent matches require title/tag anchors and at least two literal matches, plus
a cosine threshold. Out-of-vocabulary queries use lexical fallback; queries
with no lexical results abstain. This cannot solve zero-overlap paraphrases.
The fit is deterministic for the tested environment and fixed corpus; library
or hardware changes may affect floating-point ties. Fits are in memory per
process, suitable for this small corpus, not a production serving architecture.

The score is weighted reciprocal rank, not a probability. The output retains
the original lexical score, pinned topic and index links, discovery-only trust
notice, and latent cosine for admitted semantic candidates. The latent vector
is trained on topic metadata and is not a general-purpose language embedding.

## Baseline (2026-12-30, 1,186 indexed topics, top 5)

| Suite | Positive / negative | Lexical recall | Hybrid recall | Lexical MRR | Hybrid MRR | Both abstention |
|---|---:|---:|---:|---:|---:|---:|
| Existing diagnostic | 14 / 4 | 0.8000 | 0.8000 | 0.7143 | 0.7500 | 1.0000 |
| Cross-domain breadth | 12 / 4 | 0.9167 | 0.9167 | 0.8611 | 0.8611 | 1.0000 |

Both sets are small author-curated diagnostics, not independent user queries;
the labels are minimum acceptable targets rather than exhaustive relevance
judgments. No recall improvement or generalization is established. Keep this
engine opt-in until independently collected queries, relevance judgments and
adversarial out-of-domain cases establish benefits. A future dense embedding
backend should use an explicitly authorized model and independently compare
quality, cost, latency, and index version compatibility.
