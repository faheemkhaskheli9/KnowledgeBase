import tempfile, unittest
from pathlib import Path
import subprocess,json
from topics import normalize, search, build, PILOT
from router import catalog
REPO=next(r for r in catalog() if r["id"]=="Mathematics-Knowledge-Base")
def item(id="linear-model",path="math/model.md",title="Linear model",tags=None):
    return dict(id=id,path=path,title=title,domain="math",status="draft",tags=tags or ["linear","regression"],sources=["https://example.org/source"])
def git(root,*args): return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.DEVNULL)
class TopicTests(unittest.TestCase):
    def test_normalize(self):
        rows=normalize([item()],REPO,"a"*40,lambda p:True)
        self.assertIn("/blob/"+"a"*40+"/",rows[0]["url"])
        self.assertEqual(rows[0]["status"],"draft")
    def test_invalid_paths(self):
        for p in ("../private.md","/absolute.md","a/../b.md","a\\b.md","x.py","a//b.md"):
            with self.subTest(p=p),self.assertRaises(ValueError):
                normalize([item(path=p)],REPO,"a"*40,lambda p:True)
    def test_missing_and_duplicate(self):
        with self.assertRaises(ValueError):normalize([item()],REPO,"a"*40,lambda p:False)
        with self.assertRaises(ValueError):normalize([item(),item()],REPO,"a"*40,lambda p:True)
    def test_private_and_bad_url(self):
        with self.assertRaises(ValueError):normalize([item()],dict(REPO,visibility="private"),"a"*40,lambda p:True)
        row=item();row["sources"]=["https://user:pass@example.org"]
        with self.assertRaises(ValueError):normalize([row],REPO,"a"*40,lambda p:True)
    def test_search_abstention(self):
        rows=normalize([item(),item("power","math/power.md","Statistical power",["power","sample"])],REPO,"a"*40,lambda p:True)
        self.assertEqual(search({"topics":rows},"what is the power")[0]["id"],"power")
        self.assertEqual(search({"topics":rows},"the what"),[])
        self.assertEqual(search({"topics":rows},"unrelatedxyz"),[])
    def test_committed_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent=Path(tmp); root=parent/REPO["id"];root.mkdir()
            git(root,"init","-q");git(root,"config","user.name","Test");git(root,"config","user.email","test@example.invalid")
            (root/"math").mkdir();(root/"math/model.md").write_text("draft")
            (root/"index.json").write_text(json.dumps([item()]))
            git(root,"add",".");git(root,"commit","-qm","fixture")
            git(root,"remote","add","origin",REPO["url"]+".git")
            git(root,"update-ref","refs/remotes/origin/main",git(root,"rev-parse","HEAD").decode().strip())
            (root/"index.json").write_text(json.dumps([item(title="uncommitted")]))
            snapshot=build(parent)
            self.assertEqual(snapshot["topics"][0]["title"],"Linear model")
            self.assertEqual(len(snapshot["diagnostics"]),len(PILOT)-1)
if __name__=="__main__":unittest.main()
