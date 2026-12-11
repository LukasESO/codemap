from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .model import scan
from .report import write_outputs


def _load_graph(path: Path):
    graph_path = path / "graph.json" if path.is_dir() else path
    if not graph_path.exists():
        raise FileNotFoundError(
            f"No graph found at {graph_path}. Run `codemap scan` first."
        )
    import json
    data = json.loads(graph_path.read_text(encoding="utf-8"))
    from .model import Graph
    graph = Graph(Path(data["root"]))
    graph.nodes = {node["id"]: node for node in data["nodes"]}
    graph.edges = data["edges"]
    graph._edge_keys = {
        (edge["source"], edge["target"], edge["kind"])
        for edge in graph.edges
    }
    return graph


def _find_nodes(graph, query: str) -> list[dict]:
    words = [word.lower() for word in query.replace(".", " ").split() if word]
    ranked: list[tuple[int, dict]] = []
    for node in graph.nodes.values():
        haystack = f"{node['name']} {node['path']} {node['kind']}".lower()
        score = sum(1 for word in words if word in haystack)
        if score:
            ranked.append((score, node))
    return [node for _, node in sorted(ranked, key=lambda item: item[1]["id"], reverse=True)]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codemap",
        description="Build and query deterministic repository knowledge graphs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scan_parser = sub.add_parser("scan", help="scan a repository")
    scan_parser.add_argument("root", nargs="?", default=".")
    scan_parser.add_argument("-o", "--out", default="codemap-out")

    for name in ("query", "explain"):
        item = sub.add_parser(name, help=f"{name} the current graph")
        item.add_argument("text", nargs="+")
        item.add_argument("-g", "--graph", default="codemap-out")

    path = sub.add_parser("path", help="find a path between two nodes")
    path.add_argument("source")
    path.add_argument("target")
    path.add_argument("-g", "--graph", default="codemap-out")

    install = sub.add_parser("install", help="install codemap instructions for an AI assistant")
    install.add_argument(
        "platform",
        nargs="?",
        choices=("generic", "claude", "codex", "cursor", "copilot", "gemini", "mcp"),
        default="generic",
    )
    install.add_argument("--root", default=".")
    sub.add_parser("mcp", help="run the codemap MCP stdio server")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "mcp":
            from .mcp import main as mcp_main
            return mcp_main([])

        if args.command == "install":
            from .agent import install
            installed = install(Path(args.root), args.platform)
            for path in installed:
                print(f"Installed {path}")
            return 0

        if args.command == "scan":
            root = Path(args.root)
            graph = scan(root)
            output = Path(args.out)
            from .report import write_outputs
            write_outputs(graph, output)
            print(f"Scanned {len(graph.nodes)} nodes and {len(graph.edges)} relationships")
            print(f"Wrote {output / 'graph.json'}")
            print(f"Wrote {output / 'GRAPH_REPORT.md'}")
            print(f"Wrote {output / 'graph.html'}")
            return 0

        graph = _load_graph(Path(args.graph))
        if args.command == "path":
            source_matches = _find_nodes(graph, args.source)
            target_matches = _find_nodes(graph, args.target)
            if not source_matches:
                print(f"No node matched {args.source!r}", file=sys.stderr)
                return 1
            if not target_matches:
                print(f"No node matched {args.target!r}", file=sys.stderr)
                return 1
            path_nodes = graph.shortest_path(
                source_matches[0]["id"],
                target_matches[0]["id"],
            )
            if not path_nodes:
                print("No path found", file=sys.stderr)
                return 1
            for index, node_id in enumerate(path_nodes):
                node = graph.nodes[node_id]
                prefix = "  " if index else ""
                print(f"{prefix}{node['name']} [{node['kind']}]")
                if index < len(path_nodes) - 1:
                    print("  ->")
            return 0

        query = " ".join(args.text)
        matches = _find_nodes(graph, query)
        if not matches:
            print(f"No nodes matched {query!r}", file=sys.stderr)
            return 1

        if args.command == "explain":
            node = matches[0]
            print(f"{node['name']} [{node['kind']}]")
            print(f"Source: {node['path']}:{node['line']}")
            direct = [
                edge for edge in graph.edges
                if edge["source"] == node["id"] or edge["target"] == node["id"]
            ]
            print(f"Connections ({len(direct)}):")
            for edge in direct[:30]:
                other_id = edge["target"] if edge["source"] == node["id"] else edge["source"]
                other = graph.nodes.get(other_id, {})
                print(f"  {edge['kind']} -> {other.get('name', other_id)}")
            return 0

        print(f"Matches ({len(matches)}):")
        for node in matches[:30]:
            print(f"- {node['name']} [{node['kind']}] {node['path']}:{node['line']}")
        return 0
    except (FileNotFoundError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
