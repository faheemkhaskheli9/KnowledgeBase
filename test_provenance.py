import copy
import unittest

from federated_search import Topic
from build_federated_index import normalize
from provenance import (audit, claim_id, contradiction_candidates, duplicate_candidates,
                        graph, load_inputs, review_disagreements, stable_id, trace, validate_assertions)


def fixture(repo, title, path, tags):
    row = {"path": path, "title": title, "index": "INDEX.md", "status_reported": "draft", "date_reported": None}
    return Topic(repo,"a"*40,row,frozenset(normalize(title)),frozenset(tags),frozenset())


class ProvenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.indexed, cls.records, cls.indexes, cls.assertions = load_inputs()
        cls.graph = graph(cls.indexed,cls.records,cls.indexes,cls.assertions)
        # Fixed revision fixtures keep claim-chain tests valid after a live
        # snapshot moves forward while the pilot manifest stays historical.
        cls.pinned=[]
        cls.pinned_indexes={}
        for t in cls.records:
            x=fixture(t["repository"],t["title"],t["path"],t["tags"])
            x.revision=t["revision"]
            cls.pinned.append(x)
            cls.pinned_indexes[(x.repo,x.revision,x.row["index"])]="a"*40
        cls.pinned_graph=graph(cls.pinned,cls.records,cls.pinned_indexes,cls.assertions)

    def test_graph_coverage_and_integrity(self):
        g = self.graph
        ids = {n["id"] for n in g["nodes"]}
        self.assertEqual(len(ids),len(g["nodes"]))
        self.assertEqual(g["coverage"]["indexed_topics"],len(self.indexed))
        pinned={(t.repo,t.revision,t.row["path"]) for t in self.indexed}
        attached=sum((t["repository"],t["revision"],t["path"]) in pinned for t in self.records)
        self.assertEqual(g["coverage"]["metadata_topics_attached"],attached)
        self.assertEqual(len(g["coverage"]["metadata_topics_unmatched"]),len(self.records)-attached)
        self.assertTrue(all(e["from"] in ids and e["to"] in ids for e in g["edges"]))
        self.assertEqual(g,graph(list(reversed(self.indexed)),list(reversed(self.records)),self.indexes,self.assertions))

    def test_trace_includes_provenance_chain(self):
        t = self.records[0]
        g = trace(self.pinned_graph,t["repository"],t["path"])
        kinds = {n["kind"] for n in g["nodes"]}
        self.assertTrue({"topic","claim","citation","source","index","repository-revision",
                         "simulation","artifact","assertion","proposition"} <= kinds)
        self.assertEqual(sum(n["kind"]=="topic" for n in g["nodes"]),1)
        self.assertTrue(all("/blob/"+t["revision"]+"/" in n["url"] for n in g["nodes"]
                            if n["kind"] in ("topic","index","artifact")))
        self.assertFalse(trace(self.graph,"unknown","missing.md")["nodes"])

    def test_unmatched_revision_not_attached(self):
        records=copy.deepcopy(self.records)
        records[0]["revision"]="b"*40
        g=graph(self.pinned,records,self.pinned_indexes)
        self.assertEqual(g["coverage"]["metadata_topics_attached"],len(records)-1)
        self.assertEqual(g["coverage"]["metadata_topics_unmatched"][0]["revision"],"b"*40)

    def test_source_reuse_is_distinct_citations(self):
        records=copy.deepcopy(self.records)
        records[1]["sources"][0]["url"]=records[0]["sources"][0]["url"]
        g=graph(self.pinned,records,self.pinned_indexes)
        self.assertEqual(sum(n["kind"]=="source" for n in g["nodes"]),2)
        self.assertEqual(sum(n["kind"]=="citation" for n in g["nodes"]),3)

    def test_duplicate_candidates_require_cross_repo_overlap(self):
        a=fixture("AI","Vector databases", "a.md",["vector","database","index","search"])
        b=fixture("CS","Vector databases for engineers","b.md",["vector","database","index","search"])
        c=fixture("AI","Vector databases","c.md",["vector","database"])
        d=fixture("Medical","Rate control", "d.md",["cardiac"])
        out=duplicate_candidates([a,b,c,d])
        self.assertTrue(out)
        self.assertTrue(all(x["left"]["repository"]!=x["right"]["repository"] for x in out))
        self.assertTrue(all(x["disposition"]=="human-review-required" for x in out))
        self.assertTrue(all("Medical" not in (x["left"]["repository"],x["right"]["repository"]) for x in out))

    def test_exact_title_and_no_navigation_noise(self):
        a=fixture("A","Gradient descent","a.md",[])
        b=fixture("B","Gradient Descent","b.md",[])
        x=fixture("A","Scenario chooser - what to read","x.md",["scenario","chooser","router"])
        y=fixture("B","Scenario chooser - entry point","y.md",["scenario","chooser","router"])
        out=duplicate_candidates([a,b,x,y])
        self.assertEqual(len(out),1)
        self.assertEqual(out[0]["reason"],"same-normalized-title")

    def test_assertion_unknown_duplicate_and_scope(self):
        a=copy.deepcopy(self.assertions[0])
        a={k:v for k,v in a.items() if k in {"repository","revision","path","claim_id","proposition","scope","polarity"}}
        malformed=copy.deepcopy(a);malformed["revision"]="f"*40
        with self.assertRaisesRegex(ValueError,"unknown pinned claim"):
            validate_assertions({"schema_version":1,"assertions":[malformed]},self.records)
        with self.assertRaisesRegex(ValueError,"duplicate assertion"):
            validate_assertions({"schema_version":1,"assertions":[a,a]},self.records)
        malformed=copy.deepcopy(a);malformed["scope"]={}
        with self.assertRaisesRegex(ValueError,"scope"):
            validate_assertions({"schema_version":1,"assertions":[malformed]},self.records)

    def test_opposing_assertions_only_identical_scope(self):
        left=copy.deepcopy(self.assertions[0])
        right=copy.deepcopy(left)
        right["node"]="fixture:second"
        right["polarity"]="deny"
        result=contradiction_candidates([left,right])
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["disposition"],"human-review-required")
        right["scope"]={"motion":"damped linear spring"}
        self.assertEqual(contradiction_candidates([left,right]),[])
        right["scope"]=left["scope"];right["polarity"]="affirm"
        self.assertEqual(contradiction_candidates([left,right]),[])

    def test_review_disagreement_is_separate(self):
        records=copy.deepcopy(self.records[:2])
        first,second=(x["claims"][0] for x in records)
        second["text"]=first["text"]
        first["review"]={"outcome":"supports"}
        second["review"]={"outcome":"contradicts"}
        out=review_disagreements(records)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0]["reason"],"opposed-recorded-review-of-same-text")
        second["text"]+=" with different assumptions"
        self.assertEqual(review_disagreements(records),[])

    def test_current_pilot_no_inferred_contradictions(self):
        result=audit(self.indexed,self.records,self.assertions)
        self.assertEqual(result["coverage"]["structured_assertions"],3)
        self.assertFalse(result["contradiction_candidates"])
        self.assertFalse(result["review_disagreements"])
        self.assertIsInstance(result["duplicates"],list)

    def test_stable_id_boundaries(self):
        self.assertNotEqual(stable_id("node","ab","c"),stable_id("node","a","bc"))
