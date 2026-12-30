import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from build_federated_index import MANIFEST, checked_manifest, build
from federated_search import load_topics
from refresh_federation import index_paths, new_manifest, refresh, source_url


def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.PIPE)


def commit(root,message):
    git(root,"add",".");git(root,"commit","-qm",message)
    sha=git(root,"rev-parse","HEAD").decode().strip()
    git(root,"update-ref","refs/remotes/origin/main",sha)
    return sha


class RefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.base=Path(cls.tmp.name);cls.workspace=cls.base/"clones";cls.workspace.mkdir()
        cls.current=checked_manifest()
        for r in cls.current:
            root=cls.workspace/r["repository"];root.mkdir()
            git(root,"init","-q");git(root,"config","user.name","Fixture");git(root,"config","user.email","fixture@example.invalid")
            git(root,"remote","add","origin",source_url(r["repository"])+".git")
            for i in r["indexes"]:
                path=root/i["path"];path.parent.mkdir(parents=True,exist_ok=True)
                topic_dir=root/"docs" if i["path"]=="docs/kb-index.json" else path.parent/"topics"
                topic_dir.mkdir(parents=True,exist_ok=True)
                topic=topic_dir/"fixture.md";topic.write_text("# Fixture topic\n")
                rel=topic.relative_to(root if i["path"]=="docs/kb-index.json" else path.parent).as_posix()
                if path.suffix==".json":
                    path.write_text(json.dumps([{"path":rel,"title":"Fixture topic","tags":["fixture"],"status":"draft"}]))
                else:
                    path.write_text(f"# Index\n- [Fixture topic]({rel}) — draft\n")
            commit(root,"fixture")
        cls.manifest=cls.base/"source-manifest.json";cls.output=cls.base/"topics"
        cls.manifest.write_text(json.dumps(new_manifest(cls.workspace,cls.current),indent=2)+"\n")
        build(cls.workspace,cls.output,manifest_path=cls.manifest)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_noop_and_refresh_validation(self):
        root=self.workspace/"AI-Knowledge-Base"
        p=root/"INDEX.md"
        old_text=p.read_text()
        old_manifest=self.manifest.read_bytes()
        original=load_topics(self.output,self.manifest)
        # Uncommitted work must never leak into a snapshot.
        p.write_text(old_text.replace("Fixture topic","Uncommitted title"))
        unchanged=refresh(self.workspace,self.manifest,self.output)
        self.assertFalse(unchanged["changed_repositories"])
        p.write_text(old_text.replace("Fixture topic","Committed title"))
        commit(root,"updated source")
        dry=refresh(self.workspace,self.manifest,self.output)
        self.assertEqual(dry["changed_repositories"],["AI-Knowledge-Base"])
        self.assertEqual(self.manifest.read_bytes(),old_manifest)
        self.assertEqual(len(load_topics(self.output,self.manifest)),len(original))
        applied=refresh(self.workspace,self.manifest,self.output,apply=True)
        self.assertTrue(applied["applied"])
        rows=load_topics(self.output,self.manifest)
        self.assertTrue(any(t.repo=="AI-Knowledge-Base" and t.row["title"]=="Committed title" for t in rows))
        # A broken committed index must fail before local publication.
        before=self.manifest.read_bytes()
        p.write_text("# Index\n- [Missing](topics/missing.md) — draft\n")
        commit(root,"broken source")
        with self.assertRaisesRegex(ValueError,"not in pinned tree"):
            refresh(self.workspace,self.manifest,self.output,apply=True)
        self.assertEqual(before,self.manifest.read_bytes())
        self.assertEqual(len(load_topics(self.output,self.manifest)),len(original))

    def test_domain_discovery_is_scoped(self):
        tree = {p: "a"*40 for p in ("physics/INDEX.md", "new-domain/INDEX.md",
                "new-domain/README.md", "new-domain/AGENTS.md", "new-domain/SOURCES.md",
                "incomplete/INDEX.md", "nested/sub/INDEX.md", ".hidden/INDEX.md")}
        self.assertEqual(index_paths("Physical-Sciences-Knowledge-Base", ["physics/INDEX.md"], tree),
                         ["new-domain/INDEX.md", "physics/INDEX.md"])
        self.assertEqual(index_paths("AI-Knowledge-Base", ["physics/INDEX.md"], tree),
                         ["physics/INDEX.md"])
        with self.assertRaisesRegex(ValueError, "missing known index"):
            index_paths("Physical-Sciences-Knowledge-Base", ["gone/INDEX.md"], tree)

    def test_wrong_origin_rejected(self):
        root=self.workspace/"Medical-Knowledge-Base"
        origin=source_url("Medical-Knowledge-Base")+".git"
        try:
            git(root,"remote","set-url","origin","https://example.invalid/not-public")
            with self.assertRaisesRegex(ValueError,"noncanonical origin"):
                new_manifest(self.workspace,self.current)
        finally:
            git(root,"remote","set-url","origin",origin)
