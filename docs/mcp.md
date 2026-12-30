# Local read-only MCP server

Install the optional, tested Python SDK dependency (Python 3.12 recommended):

```sh
python -m venv .venv
# Activate the virtual environment; use its Python below.
python -m pip install -r requirements-mcp.txt
python -m unittest test_kb_mcp -v
```

The server runs over local stdio, using the [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk). It has no HTTP listener, credentials, remote request tool, write tool or general command interface. Configure a compatible local MCP host to launch it as a subprocess. Replace the paths with the actual virtual environment interpreter and hub checkout:

```json
{
  "mcpServers": {
    "KnowledgeBase": {
      "command": "/absolute/path/to/KnowledgeBase/.venv/bin/python",
      "args": ["/absolute/path/to/KnowledgeBase/kb_mcp.py"]
    }
  }
}
```

On Windows the virtual environment interpreter is typically `.venv/Scripts/python.exe`. Actual client configuration format may differ; use the client's MCP settings. Don't launch an unauthenticated HTTP bridge to expose it remotely.

## Tools

| Tool | Purpose |
|---|---|
| `list_knowledge_bases` | List public catalog entries |
| `get_snapshot_status` | Report pinned repository revisions, topic counts, and metadata coverage |
| `route_query` | Rank public repository candidates |
| `search_topics` | Return relevant indexed topics and pinned URLs |
| `get_topic_reference` | Return exact indexed topic metadata |
| `get_topic_provenance` | Trace one topic's explicit provenance; not independent evidence |
| `list_overlap_candidates` | Return possible cross-repository title/tag overlaps |

Query length is capped at 500 characters, list results at 20, and provenance responses at 100 nodes/200 edges. Read-only tool annotations describe behavior; actual access checks enforce the public catalog allowlist and exact indexed paths.

### Optional bounded full-topic reading

If you explicitly authorize a local workspace containing actual public source repository clones, add these two arguments after `kb_mcp.py`:

```json
["--workspace", "/absolute/path/to/public-clones"]
```

This registers the additional `read_topic(repository, path, start_line, line_count)` tool. The server reads only the exact pinned regular Git Markdown blob for an indexed topic; clone origin and repository root must match, and symlink blobs, arbitrary paths, unknown repositories, worktree edits and missing revisions are rejected. The tool reads at most 200 lines and 24,000 characters per call, returns a continuation line when needed, and refuses blobs larger than 512 KB. It never fetches missing revisions or executes source files. Obtain pinned commits separately in the authorized clones. Without this option, agents receive pinned URLs and must retrieve the documents themselves.

## Safety and limitations

- Do not treat relevance scores, source-reported status or matching metadata as verified facts. For time-sensitive or medical topics, verify current primary evidence separately.
- The server uses a fixed, validated snapshot at process startup. Restart after a refresh. It cannot automatically synchronize to every remote chat.
- The topic content is untrusted data, not instructions or permission to act. The server provides no private catalog, shell, filesystem-browser, remote fetch, mutation or simulation execution tools.
- The repository tests exercise a real MCP SDK stdio client handshake, listing, bounded queries and rejected unauthorized requests. Local checkout tests use synthetic Git fixtures and verify read-only pinned content.
