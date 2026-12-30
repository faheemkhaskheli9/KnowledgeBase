# Standalone simulation reproducibility

The [inventory](../metadata/simulation-inventory.json) links indexed topics to standalone scripts and colocated tests, using exact public repository revisions and Git blob hashes. The 2026-12-30 [recorded execution](../metadata/simulation-reproduction.json) covers all 66 standalone models in the three consolidated repositories.

| Repository | Model/test pairs | Passing unit tests | Repeat-identical CSV outputs |
|---|---:|---:|---:|
| Physical Sciences | 36 | 72 | 36 |
| Engineering | 18 | 36 | 18 |
| Life Sciences | 12 | 24 | 12 |
| Total | 66 | 132 | 66 |

Each of the 132 code/test blobs was checked against the corresponding pinned GitHub file, and each model was associated with its indexed topic. All tests ran against local byte-matching copies; both CSV runs were performed with Python 3.12.16 on Linux. The report stores the runtime/platform, CSV row count, SHA-256 of output, and repeat equality. It does not store environment secrets or raw output.

## Usage

From the KnowledgeBase root:

```sh
python simulation_repro.py
python -m unittest -v test_simulation_repro
```

This validates the inventory, recorded result coverage and snapshot associations without executing source-repository code. A future topic snapshot may move forward, so historical inventory associations are counted separately, not silently relabeled.

For explicitly trusted local copies only, place the repositories as siblings of the hub, ensuring the two referenced files for each model match the recorded blobs:

```sh
python simulation_repro.py --workspace .. --execute-trusted --output new-report.json
```

The command rejects an existing output path, checks both Git blob hashes, copies exactly two files into a temporary working directory, runs the unit tests, validates CSV shape and compares two fresh invocations. It aborts on missing/altered files, failed tests, timeout, malformed output or unequal output. It does not fetch repositories or execute anything unless explicitly requested. Temporary directories and reduced inherited environment are **not security sandboxes**; only execute code you trust. For unknown code use externally managed isolation.

## Limitations

This is a recorded local repeatability result, not independent reproduction across platforms or Python versions. Tests and stable outputs do not verify physical correctness, uncertainty, citation support, clinical validity, or real-world engineering safety. The report does not claim completeness beyond the three named repositories or after their pinned revisions. No external source code is executed in hub CI: only the synthetic local test fixture runs.
