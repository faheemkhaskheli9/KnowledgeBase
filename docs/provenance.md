# Knowledge provenance and cross-repository review

Run offline from the hub:

```sh
python provenance.py summary
python provenance.py graph > graph.json
python provenance.py trace --repository Physical-Sciences-Knowledge-Base --path physics/topics/harmonic-oscillator.md
python provenance.py audit > audit.json
```

The graph records repository revisions, index blobs, indexed topic paths, explicit pilot claims, citation observations, source URLs, simulation code/tests and curated assertions. Every identifier is stable for the same revision and path. Metadata missing from a pinned snapshot is reported separately, never silently attached to another revision. Links to code/tests are recorded provenance, not a test execution. Unknown or stale source checks are not evidence verification.

## Review candidates, not factual judgments

- Topic overlap: same normalized title, or substantial title/tag overlap across repositories. Generic cross-domain scenario-chooser pages are excluded from the approximate rule. This is a metadata comparison, not duplicate-document detection or license analysis. Keep different audience treatments and cross-link when useful.
- Structured contradiction: [assertion pilot](../metadata/assertions-pilot.json) assigns an explicit proposition identifier, normalized scope qualifiers and polarity to existing pinned claims. Opposite polarity with exactly matching proposition and scope is a review candidate; different scope is not automatically comparable. The tool does not infer semantics, generalize scientific statements, compare numerical units or declare which claim is correct.
- Review disagreement: opposite recorded review outcomes on identical normalized claim text form a separate review queue; they may reflect differing evidence or contexts.

## Snapshot audit (2026-12-30)

1,161 indexed topics across ten repositories; three draft claims and three structured assertions covered. 1,218 graph nodes and 1,208 explicit edges.

Four overlap candidates:

| AI topic | Other topic | Suggested action |
|---|---|---|
| Vector databases and indexes | Computer Science: Vector databases for engineers | Cross-link AI retrieval and systems architecture |
| Gradient descent (batch, mini-batch, stochastic) | Mathematics: Gradient descent | Cross-link mathematical prerequisite and ML application |
| Coding agents (Claude Code, Codex, Cursor) and project instruction files | Computer Science: AI-assisted software development | Clarify boundaries between agent configuration and engineering workflows |
| LLM observability | Computer Science: Observability | Cross-link shared telemetry concepts and LLM-specific evaluation |

No opposing structured assertions or recorded-review disagreements were found **within the three-claim pilot**. This is not evidence of consistency across the corpus. No topic is deleted, merged or promoted automatically.

## Expanding coverage

Use the [metadata standard](../standards.md) and validate new claim manifests before assigning curated proposition keys. Pass `--metadata` and `--assertions` together for alternative inputs. Obtain actual source text and expert review before recording support, contradiction or an evidence decision. Preserve source revision, scope, units, validity dates and uncertainty; future numeric/fuzzy conflict detection requires additional structured context and evaluation.

The tool does not fetch links, execute simulations, use an LLM or require a paid service.

## Citation freshness monitoring

Run `python check_sources.py` for the recorded date/expiry report. The optional `--remote` mode checks link reachability using an HTTPS host allowlist ([policy](../metadata/citation-hosts.json)), bounded redirects and request timeouts. It checks HEAD first, falling back to a range GET only when HEAD is unsupported; it never reads response bodies. The weekly read-only workflow reports missing, blocked, unavailable and reachable links without editing metadata or promoting claims. A successful probe establishes neither a source's scientific currency nor claim support. The initial coverage is only three cited pilot sources; expanded manifests and explicit review remain required.

## Simulation reproducibility

The separate [reproducibility inventory and report](simulation-reproducibility.md) records exact model/test blobs and local repeat-run results. This does not attach historical claims to newer topic revisions or establish scientific validity.
