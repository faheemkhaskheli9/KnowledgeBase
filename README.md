# Knowledge Base — Education, Science, Engineering and AI

A public directory of source-oriented learning and reference repositories for students, software developers, researchers, engineers and AI agents. Browse by discipline to find educational Markdown notes, topic indexes, practical code examples, and standalone computational simulations where available.

## Public knowledge base directory

| Knowledge base | Topics | Status |
|---|---|---|
| [Artificial Intelligence and Machine Learning](https://github.com/faheemkhaskheli9/AI-Knowledge-Base) | AI, deep learning, LLMs, RAG, AI agents, computer vision, reinforcement learning, MLOps | Populated |
| [Computer Science](https://github.com/faheemkhaskheli9/Computer-Science-Knowledge-Base) | Software engineering, system design, distributed systems, databases, cybersecurity | Populated; other domains planned |
| [Mathematics](https://github.com/faheemkhaskheli9/Mathematics-Knowledge-Base) | Linear algebra, calculus, statistics, optimization, discrete mathematics | Draft reference resources |
| [Physical Sciences](https://github.com/faheemkhaskheli9/Physical-Sciences-Knowledge-Base) | Physics, chemistry, astronomy, earth science, materials science | Draft resources and simulations |
| [Life Sciences](https://github.com/faheemkhaskheli9/Life-Sciences-Knowledge-Base) | Biology, genetics, molecular biology, cell biology, ecology, [agricultural science and vertical farming](https://github.com/faheemkhaskheli9/Life-Sciences-Knowledge-Base/tree/main/agricultural-science) | Draft resources and simulations |
| [Engineering](https://github.com/faheemkhaskheli9/Engineering-Knowledge-Base) | Robotics, electrical, mechanical, civil, chemical engineering, energy systems | Draft resources and simulations |
| [Medical and Healthcare AI](https://github.com/faheemkhaskheli9/Medical-Knowledge-Base) | Medical conditions, medicines, pharmacology, clinical references | Populated; pending clinical review |
| [Game Design and Development](https://github.com/faheemkhaskheli9/Game-Design-KnowledgeBase) | Gameplay, RPG progression, level design, game mechanics, procedural generation | Populated |
| [Scientific Research](https://github.com/faheemkhaskheli9/Scientific-Research-Knowledge-Base) | Research methods, experimental design, reproducibility, literature review | Draft reference resources |
| [Social Sciences](https://github.com/faheemkhaskheli9/Social-Sciences-Knowledge-Base) | Sociology, economics, politics, psychology, demography | Draft reference resources |

## How to use this collection

Choose a discipline above and start with that repository's README, topic index and agent instructions. Drafts and planned areas are not verified reference material. Check cited primary sources and current guidance before relying on technical or clinical claims.

Software engineering and cybersecurity have been consolidated into Computer Science; chemistry has been consolidated into Physical Sciences. This directory points to active destinations rather than duplicate historical repositories.

AI assistants can also use the [knowledge base routing guide](https://github.com/faheemkhaskheli9/AI-Knowledge-Base/blob/main/CHATGPT-KB-ROUTER.md) to select relevant references. This does not automatically grant repository access or synchronize content.

## Use offline

`python router.py search 'chemical experiment'` returns ranked repository candidates. `python router.py list` returns the catalog. Read the matched domain's agent instructions, index and full topic files before using evidence.

- [Agent instructions](AGENTS.md)
- [Metadata and trust standards](standards.md)
- [Knowledge metadata schema](schemas/knowledge-metadata.schema.json) and [three-model pilot](metadata/pilot.json)
- [Cross-domain routes](cross-domain.md)
- [Machine-readable catalog](catalog.json)
- [Local read-only MCP server](docs/mcp.md) — search, route, inspect references, and optionally read pinned public topic files from authorized clones.
- [Pilot citation freshness monitoring](docs/provenance.md#citation-freshness-monitoring) — recorded dates and scheduled reachability checks.
- [Simulation reproducibility inventory](docs/simulation-reproducibility.md) — 66 revision-pinned model/test pairs and recorded repeat-run CSV hashes.
- [Provenance graph and review audit](docs/provenance.md) — trace claims, citations and simulations; identify cross-repository overlap candidates.
- [Federated topic index and search](federated/README.md) — pinned topic records across the ten public knowledge repositories (1,193 as of the 2026-12-31 partial refresh).

Run `python federated_search.py search 'cache eviction'` for topic paths, or `python federated_search.py route 'membrane permeability'` to supplement catalog routing. Run tests: `python -m unittest -v`. Run `python knowledge_metadata.py` for the pilot evidence-metadata assessment. Validate catalog entries locally with `python check_catalog.py`, or check public GitHub entry paths with `python check_catalog.py --remote` (network required; unverified requests are reported separately from missing entries). Run `python evaluate_router.py --summary` for development routing metrics and `python evaluate_router.py --challenge` for diagnostic misses. See [routing evaluation](evals/README.md). Run `python evaluate_topics.py --summary` for topic-path diagnostics. The default CLI uses lexical routing; an [optional offline latent-semantic reranker](docs/hybrid-search.md) is available for experiments; the separate read-only MCP server exposes these discovery tools.

## Local checkout compatibility pilot

Clone the Mathematics, Scientific Research and Social Sciences repositories as sibling directories; then run `python topics.py build /path/to/checkouts --snapshot topic-snapshot.json` and `python topics.py search "statistical power" --snapshot topic-snapshot.json`. The pilot requires HEAD to match cached origin/main and the catalog URL; run git fetch explicitly to refresh. It does not prove the cached revision is current or reachable remotely. The pilot uses committed indexes only and returns revision-pinned Markdown URLs, draft status, source URLs and matched terms. Missing or invalid checkouts are reported; a partial snapshot is not complete ecosystem coverage. No source files are executed. Scores are lexical, not evidence confidence.

## License

[MIT](LICENSE). This covers this repository only. Each linked knowledge base has its own terms.
