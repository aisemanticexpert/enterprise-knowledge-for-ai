# file: ch17_agents/mcp_client_check.py
"""Start mcp_server.py over stdio, list its tools and call two of them,
exactly as Claude Desktop or any other MCP client would."""
import json
import sys
from pathlib import Path

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).with_name("mcp_server.py")


def payload(result) -> dict:
    """A tool returning a plain dict arrives as JSON text content."""
    return json.loads(result.content[0].text)


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            info = await session.initialize()
            print("server:", info.server_info.name)
            listing = await session.list_tools()
            for tool in listing.tools:
                args = ", ".join(tool.input_schema["properties"])
                ro = tool.annotations.read_only_hint if tool.annotations else None
                print(f"  {tool.name}({args})  read_only={ro}")
            concept = payload(await session.call_tool(
                "describe_concept", {"term": "ins:Claim"}))
            print("describe_concept ->", concept["label"], "|",
                  concept["definition"])
            rows = payload(await session.call_tool("run_sparql", {"query": (
                "SELECT (COUNT(?c) AS ?claims) WHERE { ?c a ins:Claim }")}))
            print("run_sparql ->", rows["rows"])


if __name__ == "__main__":
    anyio.run(main)
