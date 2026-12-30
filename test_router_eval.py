import json
import unittest
from evaluate_router import ROOT, evaluate
from router import catalog, route


class RouterEvaluationTests(unittest.TestCase):
    def load(self, name):
        return json.loads((ROOT / "evals" / name).read_text())["cases"]

    def test_corpus_integrity(self):
        repos = {r["id"] for r in catalog()}
        cases = self.load("router-cases.json") + self.load("router-challenge.json")
        self.assertEqual(len({c["id"] for c in cases}), len(cases))
        self.assertEqual(len({c["query"].casefold() for c in cases}), len(cases))
        for c in cases:
            expected, first = set(c["expected_top3"]), set(c["acceptable_top1"])
            with self.subTest(case=c["id"]):
                self.assertTrue(c["query"].strip())
                self.assertLessEqual(len(expected), 3)
                self.assertTrue(expected <= repos)
                self.assertTrue(first <= expected)
                self.assertEqual(bool(first), bool(expected))

    def test_development_regression(self):
        metrics = evaluate(self.load("router-cases.json"))
        self.assertGreaterEqual(metrics["top1_accuracy"], .95)
        self.assertGreaterEqual(metrics["recall_at_3"], .95)
        self.assertGreaterEqual(metrics["out_of_scope_abstention"], .95)

    def test_challenge_metrics_are_reported(self):
        metrics = evaluate(self.load("router-challenge.json"))
        self.assertGreater(metrics["in_scope"], 0)
        self.assertGreater(metrics["out_of_scope"], 0)
        for key in ("top1_accuracy", "recall_at_3", "all_expected_at_3", "out_of_scope_abstention"):
            self.assertGreaterEqual(metrics[key], 0)
            self.assertLessEqual(metrics[key], 1)

    def test_semantics_of_metrics(self):
        examples = [{"id": "a", "query": "x", "expected_top3": ["a", "b"], "acceptable_top1": ["a"]},
                    {"id": "b", "query": "y", "expected_top3": [], "acceptable_top1": []}]
        metrics = evaluate(examples, lambda q: [{"id": "a"}] if q == "x" else [])
        self.assertEqual(metrics["top1_accuracy"], 1)
        self.assertEqual(metrics["recall_at_3"], .5)
        self.assertEqual(metrics["all_expected_at_3"], 0)
        self.assertEqual(metrics["out_of_scope_abstention"], 1)

    def test_phrase_boundaries_and_generic_abstention(self):
        self.assertEqual(route("development design systems"), [])
        results = route("a secure distributed database")
        self.assertEqual(results[0]["id"], "Computer-Science-Knowledge-Base")
        self.assertEqual(route("physically unrelated phrase"), [])
