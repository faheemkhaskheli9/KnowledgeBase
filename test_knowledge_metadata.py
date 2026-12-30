import copy
from datetime import date
import json
import unittest
from knowledge_metadata import ROOT, assess, validate

AS_OF = date(2026, 12, 30)


class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / "metadata/pilot.json").read_text())
        self.repos = {r["id"] for r in json.loads((ROOT / "catalog.json").read_text())["repositories"]
                      if r["visibility"] == "public" and r["kind"] == "knowledge"}

    def check(self):
        return validate(self.manifest, self.repos, AS_OF)

    def test_pilot_records_remain_draft(self):
        topics = self.check()
        self.assertEqual(len(topics), 3)
        for t in topics:
            self.assertEqual(assess(t, AS_OF)["assessment"], "needs-review")
            self.assertEqual(len(t["simulations"]), 1)

    def test_duplicate_topic_or_source(self):
        topic = self.manifest["topics"][0]
        self.manifest["topics"].append(copy.deepcopy(topic))
        with self.assertRaisesRegex(ValueError, "duplicate topic"):
            self.check()
        self.manifest["topics"].pop()
        topic["sources"].append(copy.deepcopy(topic["sources"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate id"):
            self.check()

    def test_invalid_source_reference(self):
        self.manifest["topics"][0]["claims"][0]["source_ids"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "unresolved source"):
            self.check()

    def test_no_auto_promotion(self):
        t = self.manifest["topics"][0]
        t["status"] = "review-recorded"
        with self.assertRaisesRegex(ValueError, "without claim review"):
            self.check()

    def test_link_check_alone_not_evidence_review(self):
        t = self.manifest["topics"][0]
        t["sources"][0].update(link_checked_on="2026-12-01", link_valid_until="2027-01-01")
        self.check()
        self.assertEqual(assess(t, AS_OF)["assessment"], "needs-review")

    def test_recorded_review_not_trust_guarantee(self):
        t = self.manifest["topics"][0]
        t["status"] = "review-recorded"
        t["sources"][0].update(link_checked_on="2026-12-01", link_valid_until="2027-01-01")
        t["claims"][0]["review"] = {"reviewer": "fixture", "role": "test reviewer",
                                    "reviewed_on": "2026-12-02", "outcome": "supports"}
        self.check()
        self.assertEqual(assess(t, AS_OF)["assessment"], "review-recorded")
        self.assertEqual(assess(t, date(2027, 1, 2))["assessment"], "needs-review")
        t["claims"][0]["review"]["outcome"] = "contradicts"
        self.assertEqual(assess(t, AS_OF)["assessment"], "needs-review")

    def test_invalid_future_and_unpaired_dates(self):
        s = self.manifest["topics"][0]["sources"][0]
        s["link_checked_on"] = "2027-01-01"
        with self.assertRaisesRegex(ValueError, "paired"):
            self.check()
        s["link_valid_until"] = "2027-01-02"
        with self.assertRaisesRegex(ValueError, "future"):
            self.check()

    def test_unsafe_paths_revisions_and_repos(self):
        for field, value in (("path", "../secret.md"), ("revision", "main"), ("repository", "Personal-Knowledge-Base")):
            with self.subTest(field=field):
                original = self.manifest["topics"][0][field]
                self.manifest["topics"][0][field] = value
                with self.assertRaises(ValueError):
                    self.check()
                self.manifest["topics"][0][field] = original

    def test_seed_required_and_test_path_distinct(self):
        sim = self.manifest["topics"][2]["simulations"][0]
        sim["seed"] = None
        with self.assertRaisesRegex(ValueError, "seed"):
            self.check()
        sim["seed"] = 42
        sim["test"] = sim["script"]
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.check()

    def test_credentialed_source_rejected(self):
        self.manifest["topics"][0]["sources"][0]["url"] = "https://user:secret@example.org/"
        with self.assertRaisesRegex(ValueError, "credentials"):
            self.check()
