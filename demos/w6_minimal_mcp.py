"""Week 6 demo D1: a minimal MCP server with one read-only tool, called from a client.

    python -m demos.w6_minimal_mcp

Not the finance server and not the contractor's server: a separate, one-tool example.
"""
import asyncio
import json

from mcp import Client
from mcp.server.mcpserver import MCPServer

from bw import db

mcp = MCPServer("demo-donor-directory", instructions="Read-only counts from the Brightwater donor CRM.")


@mcp.tool()
def count_donors(city: str) -> dict:
    """How many individual donors live in a city. Returns counts only, never names."""
    row = db.one("select count(*) n from donors where donor_type='individual' and city=%s", (city,))
    return {"city": city, "donors": row["n"]}


async def main():
    async with Client(mcp) as c:                       # in-memory; over HTTP it is the same calls
        tools = (await c.list_tools()).tools
        print("tools:", [t.name for t in tools])
        city = db.one("select city from donors where donor_type='individual' group by city order by count(*) desc "
                      "limit 1")["city"]
        r = await c.call_tool("count_donors", {"city": city})
        result = r.structured_content or json.loads(r.content[0].text)
        print("result:", result)
        return result


if __name__ == "__main__":
    asyncio.run(main())
