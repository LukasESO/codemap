# codemap

**A local, deterministic repository graph for developers.**

codemap scans source files and documentation, resolves local relationships,
and writes a portable knowledge graph you can inspect, query, and export.
No API key, embedding service, or hosted database is required.

## Features

- Python AST support with classes, functions, imports, and calls
- Lightweight structural support for JavaScript, TypeScript, Go, Rust, Ruby,
  Java, C, C++, and Markdown
- Deterministic `graph.json`, `GRAPH_REPORT.md`, and interactive `graph.html`
- CLI queries for explanation and dependency paths
- Zero third-party runtime dependencies
- Symlinks and common generated/vendor directories ignored
- Installable instructions for Claude, Codex, Cursor, Copilot, Gemini, and generic agents
- MCP stdio server for AI clients

## Agent integration

```bash
codemap install claude
codemap install codex
codemap install cursor
codemap install copilot
codemap install gemini
codemap install generic
```

For MCP-compatible assistants:

```bash
codemap install mcp
# or run directly:
codemap-mcp
```

## Install

```bash
python3 -m pip install -e .
```

## Quick start

```bash
codemap scan .
codemap explain "User"
codemap path "User" "Database"
codemap query "authentication"
```

The scan is written to `codemap-out/` by default.

## Output

```text
codemap-out/
├── graph.json
├── GRAPH_REPORT.md
└── graph.html
```

## License

MIT
