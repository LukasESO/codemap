from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from .cli import _find_nodes, _load_graph
from .model import scan
from .report import write_outputs


TOOLS = [
    {
        "name": "codemap_scan",
        "description": "Scan a repository and write its knowledge graph.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "root": {"type": "string", "default": "."},
                "out": {"type": "string", "default": "codemap-out"},
            },
        },
    },
    {
        "name": "codemap_query",
        "description": "Find repository nodes matching a query.",
        "inputSchema": {
            "type": "object",
            "required": ["query"],
            "properties": {
                "query": {"type": "string"},
                "graph": {"type": "string", "default": "codemap-out"},
            },
        },
    },
    {
        "name": "codemap_explain",
        "description": "Explain a repository node and its direct relationships.",
        "inputSchema": {
            "type": "object",
            "required": ["name"],
            "properties": {
                "name": {"type": "string"},
                "graph": {"type": "string", "default": "codemap-out"},
            },
        },
    },
    {
        "name": "codemap_path",
        "description": "Find a relationship path between two nodes.",
        "inputSchema": {
            "type": "object",
            "required": ["source", "target"],
            "properties": {
                "source": {"type": "string"},
                "target": {"type": "string"},
                "graph": {"type": "string", "default": "codemap-out"},
            },
        },
    },
]


def _text_result(value: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": value}]}


def _call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "codemap_scan":
        root = Path(arguments.get("root", "."))
        out = Path(arguments.get("out", "codemap-out"))
        graph = scan(root)
        write_outputs(graph, out)
        return _text_result(
            f"Scanned {len(graph.nodes)} nodes and {len(graph.edges)} relationships.\n"
            f"Wrote {out / 'graph.json'}"
        )

    graph = _load_graph(Path(arguments.get("graph", "codemap-out")))
    if name in ("codemap_query", "codemap_explain"):
        query = arguments.get("query") or arguments.get("name") or ""
        matches = _find_nodes(graph, query)
        if not matches:
            return _text_result(f"No nodes matched {query!r}")
        if name == "codemap_query":
            lines = [
                f"- {node['name']} [{node['kind']}] {node['path']}:{node['line']}"
                for node in matches[:30]
            ]
            return _text_result("Matches:\n" + "\n".join(lines))

        node = matches[0]
        lines = [
            f"{node['name']} [{node['kind']}]",
            f"Source: {node['path']}:{node['line']}",
        ]
        for edge in graph.edges:
            if edge["source"] == node["id"] or edge["target"] == node["id"]:
                other_id = (
                    edge["target"]
                    if edge["source"] == node["id"]
                    else edge["source"]
                )
                other = graph.nodes.get(other_id, {})
                lines.append(
                    f"- {edge['kind']} -> {other.get('name', other_id)}"
                )
        return _text_result("\n".join(lines))

    if name == "codemap_path":
        source = _find_nodes(graph, arguments["source"])
        target = _find_nodes(graph, arguments["target"])
        if not source or not target:
            return _text_result("No node matched one of the requested names")
        path = graph.shortest_path(source[0]["id"], target[0]["id"])
        if not path:
            return _text_result("No path found")
        names = [graph.nodes[node_id]["name"] for node_id in path]
        return _text_result(" -> ".join(names))

    raise ValueError(f"Unknown tool: {name}")


def _response(request: dict[str, Any]) -> dict[str, Any]:
    request_id = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "codemap", "version": "0.1.0"},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            result = _call_tool(params["name"], params.get("arguments") or {})
        except Exception as error:
            result = {"isError": True, "content": [{"type": "text", "text": str(error)}]}
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": -32601, "message": "Method not found"},
    }


def main(argv: list[str] | None = None) -> int:
    del argv
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            response = _response(request)
        except Exception as error:
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32603, "message": str(error)},
            }
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0
