from __future__ import annotations

import ast
import json
import re
from collections import deque
from pathlib import Path
from typing import Iterable


SOURCE_SUFFIXES = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".rb",
    ".java", ".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".md",
}
IGNORES = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "dist", "build",
    "__pycache__", ".venv", "venv", "target", "codemap-out",
}


def _node(
    node_id: str,
    name: str,
    kind: str,
    path: str,
    line: int = 1,
):
    return {
        "id": node_id,
        "name": name,
        "kind": kind,
        "path": path,
        "line": line,
    }


class Graph:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.nodes: dict[str, dict] = {}
        self.edges: list[dict] = []
        self._edge_keys: set[tuple[str, str, str]] = set()

    def add_node(self, node: dict) -> None:
        self.nodes.setdefault(node["id"], node)

    def add_edge(self, source: str, target: str, kind: str) -> None:
        key = (source, target, kind)
        if key in self._edge_keys:
            return
        self._edge_keys.add(key)
        self.edges.append({"source": source, "target": target, "kind": kind})

    def to_dict(self) -> dict:
        return {
            "schema_version": "1",
            "tool": "codemap",
            "root": str(self.root),
            "nodes": sorted(self.nodes.values(), key=lambda node: node["id"]),
            "edges": sorted(
                self.edges,
                key=lambda edge: (edge["source"], edge["target"], edge["kind"]),
            ),
        }

    def write_json(self, path: Path) -> None:
        path.write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def neighbors(self, node_id: str) -> Iterable[str]:
        seen: set[str] = set()
        for edge in self.edges:
            if edge["source"] == node_id:
                seen.add(edge["target"])
            elif edge["target"] == node_id:
                seen.add(edge["source"])
        yield from seen

    def shortest_path(self, source: str, target: str) -> list[str] | None:
        if source not in self.nodes or target not in self.nodes:
            return None
        queue = deque([[source]])
        visited = {source}
        while queue:
            path = queue.popleft()
            current = path[-1]
            if current == target:
                return path
            for neighbor in sorted(self.neighbors(current)):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(path + [neighbor])
        return None


def scan(root: Path) -> Graph:
    root = root.resolve()
    graph = Graph(root)
    files = [
        path for path in root.rglob("*")
        if path.is_file()
        and not path.is_symlink()
        and path.suffix.lower() in SOURCE_SUFFIXES
        and not any(part in IGNORES for part in path.relative_to(root).parts)
    ]

    python_modules: dict[str, str] = {}
    for path in sorted(files):
        relative = path.relative_to(root).as_posix()
        file_id = f"file:{relative}"
        graph.add_node(_node(file_id, relative, "file", relative))

        if path.suffix == ".py":
            module = relative[:-3].replace("/", ".")
            if module.endswith(".__init__"):
                module = module[:-9]
            python_modules[module] = file_id
            _extract_python(graph, path, relative, file_id)
        elif path.suffix == ".md":
            _extract_markdown(graph, path, relative, file_id)
        else:
            _extract_lightweight(graph, path, relative, file_id)

    for node in graph.nodes.values():
        if node["kind"] != "import":
            continue
        name = node["name"]
        for module, file_id in python_modules.items():
            if name == module or name.startswith(module + "."):
                graph.add_edge(node["id"], file_id, "resolves_to")
                break

    return graph


def _extract_python(
    graph: Graph,
    path: Path,
    relative: str,
    file_id: str,
) -> None:
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=relative)
    except (UnicodeDecodeError, SyntaxError):
        return

    for statement in ast.iter_child_nodes(tree):
        if isinstance(statement, ast.Import):
            for alias in statement.names:
                import_id = f"import:{relative}:{statement.lineno}:{alias.name}"
                graph.add_node(_node(import_id, alias.name, "import", relative, statement.lineno))
                graph.add_edge(file_id, import_id, "imports")
        elif isinstance(statement, ast.ImportFrom) and statement.module:
            import_id = f"import:{relative}:{statement.lineno}:{statement.module}"
            graph.add_node(_node(import_id, statement.module, "import", relative, statement.lineno))
            graph.add_edge(file_id, import_id, "imports")

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            symbol_id = f"symbol:{relative}:{node.lineno}:{node.name}"
            graph.add_node(_node(symbol_id, node.name, "function", relative, node.lineno))
            graph.add_edge(file_id, symbol_id, "contains")
        elif isinstance(node, ast.ClassDef):
            symbol_id = f"symbol:{relative}:{node.lineno}:{node.name}"
            graph.add_node(_node(symbol_id, node.name, "class", relative, node.lineno))
            graph.add_edge(file_id, symbol_id, "contains")
            for base in node.bases:
                if isinstance(base, ast.Name):
                    base_id = f"reference:{relative}:{node.lineno}:{base.id}"
                    graph.add_node(_node(base_id, base.id, "reference", relative, node.lineno))
                    graph.add_edge(symbol_id, base_id, "inherits")


def _extract_markdown(
    graph: Graph,
    path: Path,
    relative: str,
    file_id: str,
) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    for match in re.finditer(r"(?m)^#{1,3}\s+(.+)$", text):
        line = text.count("\n", 0, match.start()) + 1
        title = match.group(1).strip()
        heading_id = f"heading:{relative}:{line}:{title}"
        graph.add_node(_node(heading_id, title, "heading", relative, line))
        graph.add_edge(file_id, heading_id, "contains")


def _extract_lightweight(
    graph: Graph,
    path: Path,
    relative: str,
    file_id: str,
) -> None:
    patterns = {
        ".js": r"(?:export\s+(?:default\s+)?)?(?:function|class)\s+([A-Za-z_$][\w$]*)",
        ".jsx": r"(?:export\s+(?:default\s+)?)?(?:function|class)\s+([A-Za-z_$][\w$]*)",
        ".ts": r"(?:export\s+(?:default\s+)?)?(?:function|class|interface|type)\s+([A-Za-z_$][\w$]*)",
        ".tsx": r"(?:export\s+(?:default\s+)?)?(?:function|class|interface|type)\s+([A-Za-z_$][\w$]*)",
        ".go": r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_][\w]*)",
        ".rs": r"(?:pub\s+)?(?:fn|struct|enum|trait)\s+([A-Za-z_][\w]*)",
        ".rb": r"^\s*(?:class|module)\s+([A-Za-z_:][\w:]*)",
        ".java": r"(?:public\s+|private\s+|protected\s+)?(?:class|interface|enum)\s+([A-Za-z_][\w]*)",
        ".c": r"^[A-Za-z_][\w\s\*]*\s+([A-Za-z_][\w]*)\s*\([^;]*\)\s*\{",
        ".h": r"^[A-Za-z_][\w\s\*]*\s+([A-Za-z_][\w]*)\s*\([^;]*\)\s*;",
        ".cpp": r"(?:class|struct)\s+([A-Za-z_][\w]*)",
        ".cc": r"(?:class|struct)\s+([A-Za-z_][\w]*)",
        ".cxx": r"(?:class|struct)\s+([A-Za-z_][\w]*)",
        ".hpp": r"(?:class|struct)\s+([A-Za-z_][\w]*)",
    }
    pattern = patterns.get(path.suffix)
    if not pattern:
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    kind = "symbol"
    for match in re.finditer(pattern, text, re.MULTILINE):
        name = match.group(1)
        line = text.count("\n", 0, match.start()) + 1
        symbol_id = f"symbol:{relative}:{line}:{name}"
        graph.add_node(_node(symbol_id, name, kind, relative, line))
        graph.add_edge(file_id, symbol_id, "contains")
