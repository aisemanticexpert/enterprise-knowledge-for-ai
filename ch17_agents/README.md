# Chapter 17 - Ontology-Aware Agents and MCP

Four read-only knowledge-graph tools, an OpenAI tool-calling agent that uses
them, and the same tools served over the Model Context Protocol.

| File | What it does | API key? |
|---|---|---|
| `kg_tools.py` | describe_concept, run_sparql (guarded), validate_record, dispatcher | No |
| `doc_search.py` | search_documents: BM25 over clause-level chunks of `docs/` | No |
| `tools_demo.py` | Calls every tool directly and shows the guardrails | No |
| `agent.py` | Agent loop with tool calling and a step budget | Yes (or mock) |
| `mcp_server.py` | MCP server (stdio) with the four tools, MCP SDK 2.x `MCPServer` | No |
| `mcp_client_check.py` | Starts the server, lists tools, calls two of them | No |
| `claude_desktop_config.json` | Example Claude Desktop configuration (edit the paths) | No |

Run from the repository root:

```bash
pip install "mcp>=2.2"
python ch17_agents/tools_demo.py
python ch17_agents/mcp_client_check.py
python ch17_agents/agent.py "Which claims are high-value, and why?"
```

The agent also runs against the offline mock: start `python dev/mock_openai_server.py`
and set `OPENAI_API_KEY=sk-test` and `OPENAI_BASE_URL=http://127.0.0.1:8765/v1`.
Claude Code: `claude mcp add kestrelford-kg -- /path/to/python /path/to/ch17_agents/mcp_server.py`.
