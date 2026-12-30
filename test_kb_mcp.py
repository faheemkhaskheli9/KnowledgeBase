import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from kb_mcp import KnowledgeAccess, create_server, MAX_RESULTS
    HAS_MCP=True
except ModuleNotFoundError as exc:
    if exc.name!="mcp":
        raise
    HAS_MCP=False

ROOT=Path(__file__).resolve().parent


@unittest.skipUnless(HAS_MCP,"optional MCP SDK not installed; run requirements-mcp.txt")
class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.access=KnowledgeAccess()

    def test_public_catalog_and_status(self):
        data=self.access.list_repositories()
        self.assertTrue(all(x["url"].startswith("https://github.com/faheemkhaskheli9/") for x in data["repositories"]))
        self.assertNotIn("Personal-Knowledge-Base",[x["id"] for x in data["repositories"]])
        status=self.access.status()
        self.assertEqual(status["repository_count"],10)
        self.assertGreater(status["topics"],1000)
        self.assertFalse(status["local_topic_read_enabled"])

    def test_search_route_and_pinned_reference(self):
        r=self.access.search("cache eviction strategies",3,"Computer-Science-Knowledge-Base")["results"]
        self.assertTrue(r)
        hit=r[0]
        ref=self.access.reference(hit["repository"],hit["path"])
        self.assertEqual(ref["url"],hit["url"])
        self.assertIn("/blob/"+ref["revision"]+"/",ref["url"])
        self.assertEqual(len(self.access.route("RAG security",1)["results"]),1)

    def test_bounds_and_path_rejection(self):
        for q in (" ","x"*501):
            with self.assertRaises(ValueError):
                self.access.search(q,3)
        for limit in (0,MAX_RESULTS+1,True,1.5):
            with self.assertRaises(ValueError):
                self.access.search("robotics",limit)
        for name,path in (("Personal-Knowledge-Base","README.md"),("AI-Knowledge-Base","../secret.md"),
                          ("AI-Knowledge-Base","/etc/passwd"),("AI-Knowledge-Base","README.md"),
                          ("AI-Knowledge-Base","notes.py"),("AI-Knowledge-Base","x\\y.md")):
            with self.subTest(repo=name,path=path),self.assertRaises(ValueError):
                self.access.reference(name,path)
        with self.assertRaises(ValueError):
            self.access.search("AI",1,"Personal-Knowledge-Base")

    def test_provenance_and_default_read_disabled(self):
        t=next(iter(self.access.topics.values()))
        result=self.access.provenance(t.repo,t.row["path"])
        self.assertTrue(any(n["kind"]=="topic" for n in result["nodes"]))
        with self.assertRaisesRegex(ValueError,"not enabled"):
            self.access.read_topic(t.repo,t.row["path"])
        self.assertLessEqual(len(self.access.overlaps(2)["results"]),2)

    def test_tool_registry_read_only(self):
        tools=asyncio.run(create_server().list_tools())
        names={t.name for t in tools}
        self.assertEqual(names,{"list_knowledge_bases","get_snapshot_status","route_query","search_topics",
                                "get_topic_reference","get_topic_provenance","list_overlap_candidates"})
        self.assertTrue(all(t.annotations.readOnlyHint and not t.annotations.destructiveHint
                            and not t.annotations.openWorldHint for t in tools))

    def test_workspace_enables_only_read_topic(self):
        with tempfile.TemporaryDirectory() as temp:
            tools=asyncio.run(create_server(temp).list_tools())
            names={t.name for t in tools}
            self.assertEqual(len(names),8)
            self.assertIn("read_topic",names)
            self.assertTrue(all(t.annotations.readOnlyHint for t in tools))

    def test_workspace_read_pinned_and_ignores_uncommitted(self):
        from federated_search import Topic
        with tempfile.TemporaryDirectory() as temp:
            ws=Path(temp)
            name="AI-Knowledge-Base";root=ws/name;root.mkdir()
            def git(*args):
                return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.DEVNULL).decode().strip()
            git("init","-q");git("config","user.name","Fixture");git("config","user.email","fixture@example.invalid")
            git("remote","add","origin","https://github.com/faheemkhaskheli9/"+name+".git")
            topic=root/"concepts/example.md";topic.parent.mkdir();topic.write_text("# Pinned\nsecond line\n")
            git("add",".");git("commit","-qm","fixture");rev=git("rev-parse","HEAD")
            topic.write_text("uncommitted secret")
            # A synthetic pinned public-index entry is only injected locally in
            # this test, never through an MCP tool.
            access=KnowledgeAccess(ws)
            key=(name,"concepts/example.md")
            access.topics[key]=Topic(name,rev,{"path":key[1],"title":"Fixture","index":"INDEX.md",
                                             "status_reported":"draft","date_reported":None},
                                     frozenset(),frozenset(),frozenset())
            r=access.read_topic(*key,1,1)
            self.assertEqual(r["markdown"],"# Pinned")
            self.assertEqual(r["next_line"],2)
            self.assertEqual(access.read_topic(*key,2,10)["markdown"],"second line")
            self.assertIsNone(access.read_topic(*key,2,10)["next_line"])
            git("remote","set-url","origin","https://example.invalid/private")
            with self.assertRaisesRegex(ValueError,"origin"):
                access.read_topic(*key)

    def test_workspace_read_rejects_symlink_blob(self):
        from federated_search import Topic
        with tempfile.TemporaryDirectory() as temp:
            ws=Path(temp);name="AI-Knowledge-Base";root=ws/name;root.mkdir()
            def git(*args):
                return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.DEVNULL).decode().strip()
            git("init","-q");git("config","user.name","Fixture");git("config","user.email","fixture@example.invalid")
            git("remote","add","origin","https://github.com/faheemkhaskheli9/"+name)
            path=root/"topic.md";path.symlink_to("/etc/passwd")
            git("add",".");git("commit","-qm","fixture");rev=git("rev-parse","HEAD")
            access=KnowledgeAccess(ws)
            key=(name,"topic.md")
            access.topics[key]=Topic(name,rev,{"path":key[1],"title":"Fixture","index":"INDEX.md",
                                             "status_reported":"draft","date_reported":None},
                                     frozenset(),frozenset(),frozenset())
            with self.assertRaisesRegex(ValueError,"regular Git blob"):
                access.read_topic(*key)


@unittest.skipUnless(HAS_MCP,"optional MCP SDK not installed")
class ProtocolTests(unittest.TestCase):
    def test_stdio_real_client(self):
        async def exercise():
            parameters=StdioServerParameters(command=sys.executable,args=[str(ROOT/"kb_mcp.py")],cwd=str(ROOT))
            async with stdio_client(parameters) as (read,write):
                async with ClientSession(read,write) as session:
                    await session.initialize()
                    result=await session.list_tools()
                    names={t.name for t in result.tools}
                    self.assertIn("search_topics",names)
                    self.assertNotIn("read_topic",names)
                    response=await session.call_tool("search_topics",{"query":"cache eviction strategies","limit":2})
                    self.assertFalse(response.isError)
                    payload=response.structuredContent or json.loads(response.content[0].text)
                    self.assertTrue(payload["results"])
                    self.assertLessEqual(len(payload["results"]),2)
                    error=await session.call_tool("search_topics",{"query":"test","limit":100})
                    self.assertTrue(error.isError)
                    private=await session.call_tool("get_topic_reference",{"repository":"Personal-Knowledge-Base","path":"README.md"})
                    self.assertTrue(private.isError)
        asyncio.run(asyncio.wait_for(exercise(),timeout=30))
