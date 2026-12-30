import json
import unittest
from pathlib import Path

from evaluate_topics import evaluate
from federated_search import FederatedSearch


class Fake:
    class T:
        repo="repo"
        row={"path":"a.md"}
    topics=[T()]

    def search(self,query,limit):
        return [{"repository":"repo","path":"a.md"}] if query=="match" else []


class TopicEvaluationTests(unittest.TestCase):
    def test_metrics(self):
        cases=[{"id":"a","query":"match","expected":[{"repository":"repo","path":"a.md"}]},
               {"id":"b","query":"irrelevant","expected":[]}]
        m=evaluate(cases,Fake())
        self.assertEqual((m["hit_rate"],m["recall"],m["mrr"],m["abstention"]),(1,1,1,1))
        self.assertFalse(m["misses"])
        cases[0]["query"]="miss"
        self.assertEqual(evaluate(cases,Fake())["recall"],0)

    def test_stale_label_and_duplicate_rejected(self):
        c={"id":"a","query":"match","expected":[{"repository":"repo","path":"missing.md"}]}
        with self.assertRaisesRegex(ValueError,"stale benchmark"):
            evaluate([c],Fake())
        c["expected"]=[]
        with self.assertRaisesRegex(ValueError,"invalid case"):
            evaluate([c,c],Fake())

    def test_current_corpus_runs(self):
        cases=json.loads(Path("evals/topic-diagnostic.json").read_text())["cases"]
        result=evaluate(cases,FederatedSearch())
        self.assertEqual(result["cases"],18)
        self.assertEqual(result["in_scope"],14)
        self.assertEqual(result["out_of_scope"],4)
