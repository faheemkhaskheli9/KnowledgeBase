# Legacy-domain migration verification — 2026-12-30

This is a snapshot audit, not a promise that future changes remain synchronized.

| Historical source | Canonical destination | Source tracked files | Missing | Content changed in destination |
|---|---|---:|---:|---:|
| [Software Engineering](https://github.com/faheemkhaskheli9/Software-Engineering-KnowledgeBase) | [Computer Science / software-engineering](https://github.com/faheemkhaskheli9/Computer-Science-Knowledge-Base/tree/main/software-engineering) | 265 | 0 | 1 |
| [Cybersecurity](https://github.com/faheemkhaskheli9/Cyber-Security-Knowledge-Base) | [Computer Science / cybersecurity](https://github.com/faheemkhaskheli9/Computer-Science-Knowledge-Base/tree/main/cybersecurity) | 148 | 0 | 1 |
| [Chemistry](https://github.com/faheemkhaskheli9/Chemistry-Knowledge-Base) | [Physical Sciences / chemistry](https://github.com/faheemkhaskheli9/Physical-Sciences-Knowledge-Base/tree/main/chemistry) | 25 | 0 | 6 |

Method: compare recursive main-branch Git trees by domain-relative paths and blob SHA. All 438 historical source files are represented. Software engineering and cybersecurity differ in README only. Chemistry differences are INDEX.md, README.md, ROADMAP.md, SOURCES.md, llms.txt and test_kb.py, which require human review if exact equivalence is needed. This does not imply that scientific claims have been verified.

All open legacy issues were already migrated:
- [Software Engineering #56 → Computer Science #1](https://github.com/faheemkhaskheli9/Computer-Science-Knowledge-Base/issues/1)
- [Cybersecurity #36 → Computer Science #2](https://github.com/faheemkhaskheli9/Computer-Science-Knowledge-Base/issues/2)
- [Cybersecurity #20 → Computer Science #3](https://github.com/faheemkhaskheli9/Computer-Science-Knowledge-Base/issues/3)

No open legacy pull requests were returned. Original branches, issue discussion and Git history stay in the legacy repositories. New contributions should target the canonical destinations. Archive only after the owner reviews migration readiness; do not delete the sources. Confirm no new source changes or unmerged branches before archiving.

License status: do not treat public visibility as a grant of reuse rights. The imported software-engineering license remains domain-specific. Other content/code licenses require an explicit owner decision and third-party attribution review.

Update 2027-01-02: this directory repository is now MIT licensed by owner decision, after a review found no third-party content in it. The statement above still applies to the linked knowledge bases.
