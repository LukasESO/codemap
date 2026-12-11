# codemap agent instructions

Use codemap for repository mapping and architecture questions.

1. Run `codemap scan .` before structural analysis.
2. Use `codemap query "<term>"` to locate relevant files and symbols.
3. Use `codemap explain "<symbol>"` to inspect source location and relationships.
4. Use `codemap path "A" "B"` to trace a dependency path.
5. Re-run the scan after substantial source changes.

The graph in `codemap-out/graph.json` is local and deterministic. Do not claim
an inferred relationship is extracted source evidence when it is not present
in the graph.
