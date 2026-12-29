"""MCP server qua stdio. stdout dành cho giao thức, log chỉ ghi ra stderr và file."""
import json
import logging
import os
import sys
from datetime import datetime, timezone

import anyio
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from app.tools import TOOLS, run_tool


async def list_tools(ctx, params) -> types.ListToolsResult:
    return types.ListToolsResult(
        tools=[
            types.Tool(
                name=name,
                description=spec.description,
                input_schema=spec.model.model_json_schema(),
                annotations=types.ToolAnnotations(read_only_hint=spec.read_only),
            )
            for name, spec in TOOLS.items()
        ]
    )


def _record(name: str, arguments: dict | None, payload: dict, is_error: bool) -> None:
    """Ghi mỗi lần gọi thành một dòng JSON nếu đặt ISSUES_CALL_LOG."""
    path = os.environ.get("ISSUES_CALL_LOG")
    if not path:
        return
    entry = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": name,
        "arguments": arguments,
        "isError": is_error,
        "result": payload,
    }
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


async def call_tool(ctx, params: types.CallToolRequestParams) -> types.CallToolResult:
    payload, is_error = run_tool(params.name, params.arguments)
    _record(params.name, params.arguments, payload, is_error)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
        is_error=is_error,
    )


def build_server() -> Server:
    return Server("issue-tracker", version="0.1.0", on_list_tools=list_tools, on_call_tool=call_tool)


async def main() -> None:
    server = build_server()
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    anyio.run(main)
