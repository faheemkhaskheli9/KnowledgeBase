# Shared knowledge standards

## Topic metadata

Use stable ID, title, relative path, domain, tags, status, source URLs and where available source date, applicability and review provenance. Status draft means not independently reviewed; reviewed requires documented reviewer and evidence. Never invent dates or citations.

## Content

Explain concepts, assumptions, worked examples, limitations and references. Prefer primary sources and original explanations; cross-link rather than copy. Store private or restricted material only with authorization.

## Tests

Validate schema, unique IDs, relative links, current indexes and deterministic simulations. Evaluate retrieval with held-out questions, unanswerable cases, citation precision and abstention. Record benchmark datasets and code revision.

## Research integrity

Use documented source evidence and independent review. See [National Academies reproducibility report](https://www.nationalacademies.org/read/25303/chapter/4) and [NIST experimental design](https://itl.nist.gov/div898/handbook/pri/section1/pri11.htm).

## Migration policy

One canonical home per topic; preserve source repository history and migration provenance. Archive redundant repositories only after verifying content, open work and history retention. Avoid deleting without owner approval.

## Cross-repository metadata manifest (v1)

The [JSON Schema](schemas/knowledge-metadata.schema.json) and [pilot](metadata/pilot.json) define an additive exchange format. Existing domain formats remain canonical; a manifest is a snapshot, not a replacement for the full topic.

- A topic is identified by repository and stable ID, with a repository-relative path and exact Git commit revision.
- Sources have local IDs and HTTPS URLs. A link check and its expiry record availability only; they do not establish that the source supports a claim.
- Each claim carries its own ID, statement, location in the topic, cited source IDs, and optional recorded review. A review records reviewer, role, date and outcome. A reviewed topic must have a review for every listed claim. Reviewed is not equivalent to clinically vetted, independently confirmed or safe to act on.
- Simulation metadata identifies standalone code and colocated tests, runtime, dependencies, seed policy, CSV output and explicit modeling assumptions. It does not assert that tests passed at the pinned revision.
- Run `python knowledge_metadata.py` to validate the pilot or pass another manifest path. It flags missing/stale link checks, draft topics and absent or non-supporting claim reviews. The `review-recorded` result merely summarizes supplied metadata, not independent verification or a confidence score.
- Run `python -m unittest -v` for offline validation regression tests, including malformed identifiers, missing citations, stale checks and unsafe paths.

The pilot references three existing educational models from Physics, Robotics and Genetics. No source links were independently checked for the pilot and no expert review is claimed. Do not promote these draft claims solely because their simulation code runs. Clinical and safety-sensitive use requires separate expert and current primary-source verification.
