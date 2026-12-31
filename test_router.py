import unittest
from router import catalog,route
class TestRouter(unittest.TestCase):
    def test_catalog(self):
        records=catalog()
        self.assertEqual(len(records),len({r["id"] for r in records}))
        for r in records:
            self.assertEqual(r["visibility"],"public")
            self.assertTrue(r["keywords"])
            self.assertTrue(r["url"].startswith("https://github.com/faheemkhaskheli9/"))
    def test_queries(self):
        for query,expected in [("calculus algebra","Mathematics-Knowledge-Base"),("chemistry astronomy","Physical-Sciences-Knowledge-Base"),("clinical pharmacology","Medical-Knowledge-Base"),("cybersecurity security programming","Computer-Science-Knowledge-Base"),("policy economics","Social-Sciences-Knowledge-Base"),("experimental research reproducibility","Scientific-Research-Knowledge-Base")]:
            with self.subTest(query=query): self.assertEqual(route(query)[0]["id"],expected)
    def test_agriculture(self):
        for query in ("vertical farming", "hydroponics", "controlled environment agriculture",
                      "aeroponics", "plant factory lighting", "greenhouse farming", "crop physiology"):
            with self.subTest(query=query):
                self.assertEqual(route(query)[0]["id"], "Life-Sciences-Knowledge-Base")
    def test_unknown(self):
        self.assertEqual(route("zzzzunmatched"),[])
if __name__=="__main__": unittest.main()
