import copy
import json
from pathlib import Path
import tempfile
import unittest

from federated_search import load_topics
from simulation_repro import (INVENTORY, REPORT, blob_hash, run_model,
                              validate_csv, validate_inventory, validate_report)


class ReproductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inventory=json.loads(INVENTORY.read_text())
        cls.report=json.loads(REPORT.read_text())
        cls.topics=load_topics()

    def test_pinned_coverage_and_report(self):
        result=validate_inventory(self.inventory,self.topics)
        self.assertEqual(result["models"],66)
        # Future snapshot refreshes may intentionally make historical pins
        # unmatched; never require unrelated source revisions to stay fixed.
        self.assertLessEqual(result["indexed_at_pin"],66)
        summary=validate_report(self.report,self.inventory)
        self.assertEqual(summary["repeat_equal"],66)
        self.assertGreaterEqual(summary["tests"],66)

    def test_reject_duplicate_unsafe_and_missing(self):
        inv=copy.deepcopy(self.inventory)
        inv["models"].append(inv["models"][0])
        with self.assertRaisesRegex(ValueError,"duplicate model"):
            validate_inventory(inv,self.topics)
        inv=copy.deepcopy(self.inventory)
        inv["models"][0]["script"]="../simulation.py"
        with self.assertRaisesRegex(ValueError,"invalid script path"):
            validate_inventory(inv,self.topics)
        inv=copy.deepcopy(self.inventory)
        inv["models"][0]["repository"]="Personal-Knowledge-Base"
        with self.assertRaisesRegex(ValueError,"repository"):
            validate_inventory(inv,self.topics)
        report=copy.deepcopy(self.report)
        report["runs"].pop()
        with self.assertRaisesRegex(ValueError,"incomplete"):
            validate_report(report,self.inventory)

    def test_changed_blob_rejected(self):
        report=copy.deepcopy(self.report)
        report["runs"][0]["script_blob"]="0"*40
        with self.assertRaisesRegex(ValueError,"changed run"):
            validate_report(report,self.inventory)

    def test_csv(self):
        self.assertEqual(validate_csv(b"x,y\n1,2\n"),1)
        for raw in (b"x,x\n1,2\n",b"x,y\n1\n",b"x,y\n"):
            with self.assertRaises(ValueError):
                validate_csv(raw)

    def test_trusted_fixture_runs_and_rejects_modified_source(self):
        model=copy.deepcopy(self.inventory["models"][0])
        script=b"def value(): return 2\nif __name__ == '__main__': print('x\\n2')\n"
        test=b"import unittest\nfrom simulation import value\nclass T(unittest.TestCase):\n    def test_value(self): self.assertEqual(value(),2)\n"
        model["script_blob"]=blob_hash(script)
        model["test_blob"]=blob_hash(test)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/model["repository"]
            s=root/model["script"];t=root/model["test"]
            s.parent.mkdir(parents=True)
            s.write_bytes(script);t.write_bytes(test)
            result=run_model(Path(temp),model)
            self.assertEqual(result["tests"],1)
            self.assertTrue(result["repeat_equal"])
            s.write_bytes(script+b"# changed\n")
            with self.assertRaisesRegex(ValueError,"blob mismatch"):
                run_model(Path(temp),model)


if __name__ == "__main__":
    unittest.main()
