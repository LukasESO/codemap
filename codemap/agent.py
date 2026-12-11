from __future__ import annotations

import json
from pathlib import Path


SKILL = """---
name: codemap
description: Map, explain, and query a repository without an external API.
---

# codemap

Use codemap for repository structure and dependency questions.

## Workflow

1. Run `codemap scan .` once after cloning or when source files change.
2. Use `codemap query "<question or symbol>"` to find relevant nodes.
3. Use `codemap explain "<symbol>"` to inspect its location and connections.
4. Use `codemap path "A" "B"` to trace a relationship between two symbols.
5. Read `codemap-out/GRAPH_REPORT.md` or `codemap-out/graph.json` for deeper context.

Do not guess from filenames alone. Prefer measured graph relationships and
report both extracted relationships and unresolved areas.
"""

GENERIC = """# Agent instructions

For repository navigation and architecture work, use `codemap`.

- Run `codemap scan .` before answering structural questions.
- Prefer `codemap query`, `codemap explain`, and `codemap path` over broad greps.
- Treat `codemap-out/graph.json` as the persisted source graph.
- Re-run `codemap scan .` after substantial source changes.

""" + SKILL


def install(root: Path, platform: str) -> list[Path]:
    root = root.resolve()
    targets: list[tuple[Path, str]] = []

    if platform in ("generic", "claude", "codex"):
        targets.append((root / "AGENTS.md", GENERIC))

    if platform == "claude":
        targets.append((root / ".claude" / "skills" / "codemap" / "SKILL.md", SKILL))
    elif platform == "codex":
        targets.append((root / ".codex" / "skills" / "codemap" / "SKILL.md", SKILL))
    elif platform == "cursor":
        targets.append((root / ".cursor" / "rules" / "codemap.mdc", SKILL))
    elif platform == "copilot":
        targets.append((root / ".github" / "copilot-instructions.md", GENERIC))
    elif platform == "gemini":
        targets.append((root / "GEMINI.md", GENERIC))
    elif platform == "mcp":
        config = {
            "mcpServers": {
                "codemap": {
                    "command": "codemap-mcp",
                }
            }
        }
        targets.append((root / ".mcp.json", json.dumps(config, indent=2) + "\n"))

    installed: list[Path] = []
    for path, content in targets:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            existing = path.read_text(encoding="utf-8")
            if "codemap" not in existing:
                content = existing.rstrip() + "\n\n" + content
        path.write_text(content, encoding="utf-8")
        installed.append(path)
    return installed
