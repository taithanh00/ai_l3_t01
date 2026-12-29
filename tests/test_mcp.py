"""Chạy server thật qua stdio bằng client của SDK: kiểm tra những gì model nhận được."""
import json
import os
import sys
from pathlib import Path

import anyio
from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent


def test_stdio_roundtrip():
    async def scenario():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "app.server"], cwd=ROOT, env=dict(os.environ)
        )
        async with Client(params) as client:
            tools = {t.name: t.input_schema for t in (await client.list_tools()).tools}
            ok = await client.call_tool("search_issues", {"priority": "P0"})
            bad = await client.call_tool("search_issues", {"priority": "cao", "foo": 1})
        return tools, ok, bad

    tools, ok, bad = anyio.run(scenario)

    assert set(tools) == {"search_issues", "get_issue", "update_issue_status"}
    assert all(s["additionalProperties"] is False for s in tools.values())
    assert set(tools["update_issue_status"]["required"]) == {"issue_id", "new_status"}

    assert not ok.is_error and json.loads(ok.content[0].text)["total"] == 1
    assert bad.is_error
    assert {e["field"] for e in json.loads(bad.content[0].text)["errors"]} == {"priority", "foo"}
