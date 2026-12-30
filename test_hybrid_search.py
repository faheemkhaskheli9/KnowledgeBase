import importlib.util
import json
import unittest
from pathlib import Path

from evaluate_topics import evaluate
from federated_search import FederatedSearch
from hybrid_search import HybridSearch

HAS_DEPS = all(importlib.util.find_spec(p) for p in ("numpy","sklearn","scipy","threadpoolctl"))
ROOT = Path(__file__).resolve().parent


@unittest.skipUnless(HAS_DEPS, "optional hybrid dependencies not installed")
class HybridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = HybridSearch()

    def test_no_unanchored_or_unknown_results(self):
        for q in ("", "xqzv blorf quuxx", "Will it rain in Karachi tomorrow?"):
            self.assertEqual(self.engine.search(q), [])
        self.assertEqual(HybridSearch(FederatedSearch([])).search("cache eviction"), [])

    def test_references_filters_and_score_disclosure(self):
        q = "distributed cache eviction strategies"
        repo = "Computer-Science-Knowledge-Base"
        results = self.engine.search(q, repository=repo)
        self.assertTrue(results)
        baseline = {(r["repository"],r["path"]):r for r in
                    self.engine.lexical.search(q,limit=len(self.engine.topics),repository=repo)}
        for h in results:
            self.assertEqual(h["repository"],repo)
            ref = baseline[(h["repository"],h["path"])]
            for field in ("revision","url","index_url","trust"):
                self.assertEqual(h[field],ref[field])
            self.assertEqual(h["lexical_score"],ref["score"])
            self.assertLessEqual(h["score"],1)
            self.assertIn("semantic_cosine",h)
        self.assertEqual(self.engine.search(q,repository="nonexistent"),[])
        self.assertEqual(self.engine.search(q,0),[])

    def test_determinism_and_prefix(self):
        q = "simple harmonic oscillator mechanical damping"
        a = self.engine.search(q, 10)
        self.assertTrue(a)
        self.assertEqual(a,self.engine.search(q,10))
        self.assertEqual(a[:3],self.engine.search(q,3))
        self.assertEqual(a,HybridSearch().search(q,10))

    def test_single_term_fallback(self):
        q = "parallax"
        rows = self.engine.search(q)
        self.assertTrue(rows)
        self.assertEqual([r["path"] for r in rows],
                         [r["path"] for r in self.engine.lexical.search(q)])
        self.assertTrue(all(r["retrieval"] == "lexical-fallback" and
                            r["semantic_cosine"] is None for r in rows))

    def test_benchmark_labels_and_abstention(self):
        cases = json.loads((ROOT/"evals/topic-breadth.json").read_text())["cases"]
        self.assertEqual(len(cases),16)
        self.assertEqual(len({r["repository"] for c in cases for r in c["expected"]}),10)
        for engine in (self.engine.lexical,self.engine):
            m = evaluate(cases,engine)
            self.assertEqual(m["in_scope"],12)
            self.assertEqual(m["out_of_scope"],4)
            self.assertEqual(m["abstention"],1)


if __name__ == "__main__":
    unittest.main()
