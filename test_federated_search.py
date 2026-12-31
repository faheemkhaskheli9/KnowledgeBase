import json
from pathlib import Path
import shutil
import tempfile
import unittest

from build_federated_index import OUT, git_blob_sha, markdown_rows, normalize, normalize_row, json_rows
from federated_search import FederatedSearch, load_topics
from evaluate_router import ROOT, evaluate


class FederatedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = FederatedSearch()

    def test_snapshot_coverage(self):
        snapshot = json.loads((OUT / "snapshot.json").read_text())
        self.assertEqual(len(self.engine.topics), sum(x["count"] for x in snapshot["shards"].values()))
        self.assertEqual(len({t.repo for t in self.engine.topics}), 10)

    def test_pinned_results_and_filter(self):
        hits = self.engine.search("cache eviction strategies for a scalable backend", 3, "Computer-Science-Knowledge-Base")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["title"], "Caching strategies")
        self.assertTrue(all(h["repository"] == "Computer-Science-Knowledge-Base" for h in hits))
        for h in hits:
            self.assertIn("/blob/" + h["revision"] + "/", h["url"])
            self.assertIn("/blob/" + h["revision"] + "/", h["index_url"])
            self.assertIn("discovery-only", h["trust"])
            self.assertTrue(h["matched_terms"])

    def test_agricultural_topics_discoverable(self):
        for query, suffix in (("vertical farming", "/vertical-farming.md"),
                              ("aeroponics nutrient film hydroponics", "/growing-systems-and-water.md"),
                              ("LED lighting HVAC climate control", "/facility-engineering-and-automation.md")):
            with self.subTest(query=query):
                hits = self.engine.search(query, 5, "Life-Sciences-Knowledge-Base")
                self.assertTrue(any(h["path"].endswith(suffix) for h in hits))
                self.assertTrue(all(h["status_reported"] == "draft" for h in hits))
    def test_empty_and_freshness_abstention(self):
        self.assertEqual(self.engine.search("zzzzunmatched"), [])
        self.assertEqual(self.engine.repositories("What is today's weather forecast in Karachi?"), [])

    def test_blobs_and_paths(self):
        self.assertEqual(git_blob_sha(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
        row = ("../secret.md","Secret",[],[],"draft",None)
        with self.assertRaises(ValueError):
            normalize_row(row,"INDEX.md",{"secret.md"})
        with self.assertRaisesRegex(ValueError,"not in pinned tree"):
            normalize_row(("missing.md","Missing",[],[],"draft",None),"INDEX.md",set())

    def test_index_parsers(self):
        md = "| Topic | Tags | Use when | Status | Verified |\n|---|---|---|---|---|\n| [A](topics/a.md) | algorithms | x \\| y | draft | 2026-12-30 |\n"
        row, = list(markdown_rows(md))
        self.assertEqual(row[0],"topics/a.md")
        self.assertIn("x | y", row[3])
        m = normalize_row(row,"physics/INDEX.md",{"physics/topics/a.md"})
        self.assertEqual(m["path"], "physics/topics/a.md")
        self.assertEqual(m["status_reported"], "draft")
        rows = list(json_rows('{"pages":[{"path":"docs/a.md","title":"Medical","topics":["medicine"],"reviewed_by":"pending clinical review"}]}'))
        m = normalize_row(rows[0],"docs/kb-index.json",{"docs/a.md"})
        self.assertEqual(m["status_reported"], "pending clinical review")
        self.assertNotIn("trusted", m)

    def test_checksum_corruption_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp) / "topics"
            shutil.copytree(OUT, copy)
            p = next(copy.glob("*.jsonl"))
            p.write_bytes(p.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                load_topics(copy)

    def test_topic_route_diagnostic_recall(self):
        cases = json.loads((ROOT / "evals/router-challenge.json").read_text())["cases"]
        metrics = evaluate(cases, self.engine.repositories)
        self.assertGreaterEqual(metrics["recall_at_3"], .65)
        self.assertGreaterEqual(metrics["top1_accuracy"], .65)
        # This is a development regression guard, not out-of-sample evidence.
        self.assertGreaterEqual(metrics["out_of_scope_abstention"], .75)
