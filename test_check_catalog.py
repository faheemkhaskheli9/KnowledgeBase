import copy
import io
import json
import unittest
from urllib.error import HTTPError
from check_catalog import ROOT, check_remote, validate


class CatalogValidationTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "catalog.json").read_text())

    def test_catalog(self):
        self.assertEqual(len(validate(self.data)), len(self.data["repositories"]))

    def test_reject_invalid_routes(self):
        for key, value in [("visibility", "private"), ("entry", "../secret"),
                           ("url", "https://example.com/repo"), ("id", "a/b")]:
            data = copy.deepcopy(self.data)
            data["repositories"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(data)

    def test_duplicate_case_insensitive(self):
        entry = copy.deepcopy(self.data["repositories"][0])
        self.data["repositories"].append(entry)
        with self.assertRaises(ValueError):
            validate(self.data)

    def test_remote_verified(self):
        record = validate(self.data)[0]
        def opener(request, timeout):
            self.assertTrue(request.full_url.startswith("https://api.github.com/repos/"))
            return io.BytesIO(json.dumps({"type": "file", "path": record["entry"]}).encode())
        self.assertEqual(check_remote([record], opener), ([], []))

    def test_remote_failures_and_unverified(self):
        record = validate(self.data)[0]
        for code in (404, 429, 503):
            def opener(request, timeout):
                raise HTTPError(request.full_url, code, "test", {}, None)
            failures, unknown = check_remote([record], opener)
            self.assertEqual(bool(failures), code == 404)
            self.assertEqual(bool(unknown), code != 404)
