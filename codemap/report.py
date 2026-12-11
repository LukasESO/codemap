from __future__ import annotations

from pathlib import Path
from html import escape

from .model import Graph


def write_outputs(graph: Graph, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    graph.write_json(output_dir / "graph.json")
    (output_dir / "GRAPH_REPORT.md").write_text(
        render_markdown(graph),
        encoding="utf-8",
    )
    (output_dir / "graph.html").write_text(
        render_html(graph),
        encoding="utf-8",
    )


def render_markdown(graph: Graph) -> str:
    kinds: dict[str, list[dict]] = {}
    for node in graph.nodes.values():
        kinds.setdefault(node["kind"], []).append(node)

    lines = [
        "# codemap Report",
        "",
        f"- Root: `{graph.root}`",
        f"- Nodes: {len(graph.nodes)}",
        f"- Relationships: {len(graph.edges)}",
        "",
        "## Main symbols",
        "",
    ]
    for kind in ("class", "function", "symbol"):
        nodes = sorted(kinds.get(kind, []), key=lambda item: (item["path"], item["line"]))
        for node in nodes[:100]:
            lines.append(
                f"- `{node['name']}` ({node['kind']}) — "
                f"`{node['path']}:{node['line']}`"
            )
    lines.extend(["", "## Relationships", ""])
    for edge in graph.edges[:250]:
        source = graph.nodes.get(edge["source"], {}).get("name", edge["source"])
        target = graph.nodes.get(edge["target"], {}).get("name", edge["target"])
        lines.append(f"- `{source}` — {edge['kind']} → `{target}`")
    return "\n".join(lines) + "\n"


def render_html(graph: Graph) -> str:
    data = graph.to_dict()
    import json
    payload = json.dumps(data, ensure_ascii=False)
    return rf"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>codemap</title>
  <style>
    :root {{ --ink:#171916; --paper:#f3f1e8; --green:#1f6b45; --line:#d4d1c4; }}
    * {{ box-sizing:border-box }} body {{ margin:0; display:grid;
      grid-template-columns:320px 1fr; height:100vh; color:var(--ink);
      background:var(--paper); font-family:Inter,system-ui,sans-serif }}
    aside {{ padding:24px; border-right:1px solid var(--line); overflow:auto }}
    h1 {{ font-family:Georgia,serif; margin:0 0 8px }}
    input {{ width:100%; padding:10px; border:1px solid var(--line);
      background:white; margin:16px 0 }}
    #list {{ display:grid; gap:6px }}
    .node {{ border:1px solid var(--line); background:white; padding:9px;
      cursor:pointer; text-align:left; border-radius:3px }}
    .node strong {{ display:block }} .node span {{ color:#777; font-size:12px }}
    main {{ position:relative; overflow:hidden }}
    #detail {{ position:absolute; inset:auto 24px 24px auto; width:340px;
      max-height:60vh; overflow:auto; background:white; border:1px solid var(--line);
      padding:16px; box-shadow:0 16px 40px #17191622 }}
    #graph {{ width:100%; height:100% }}
  </style>
</head>
<body>
  <aside>
    <h1>codemap</h1>
    <small id="stats"></small>
    <input id="search" placeholder="Search nodes">
    <div id="list"></div>
  </aside>
  <main>
    <svg id="graph"></svg>
    <section id="detail" hidden></section>
  </main>
  <script>
    const graph = {payload};
    const byId = Object.fromEntries(graph.nodes.map(n => [n.id,n]));
    const connections = Object.fromEntries(graph.nodes.map(n => [n.id,[]]));
    graph.edges.forEach(e => {{
      connections[e.source]?.push({{id:e.target,kind:e.kind}});
      connections[e.target]?.push({{id:e.source,kind:e.kind}});
    }});
    document.querySelector('#stats').textContent =
      `${{graph.nodes.length}} nodes · ${{graph.edges.length}} relationships`;
    const list = document.querySelector('#list');
    function showDetail(id) {{
      const node = byId[id];
      if (!node) return;
      const detail = document.querySelector('#detail');
      detail.hidden = false;
      detail.innerHTML = `<h2>${{escapeHtml(node.name)}}<\/h2>
        <p><code>${{escapeHtml(node.path)}}:${{node.line}}<\/code><\/p>
        <p>${{connections[id].length}} direct connections<\/p>
        ${{connections[id].slice(0,30).map(c =>
          `<div><b>${{escapeHtml(c.kind)}}<\/b> · ${{escapeHtml(byId[c.id]?.name || c.id)}}<\/div>`
        ).join('')}}`;
    }}
    function escapeHtml(value) {{
      const div = document.createElement('div');
      div.textContent = String(value);
      return div.innerHTML;
    }}
    function renderList(query='') {{
      list.innerHTML = '';
      graph.nodes.filter(n =>
        (n.name + ' ' + n.path).toLowerCase().includes(query.toLowerCase())
      ).slice(0,200).forEach(n => {{
        const button = document.createElement('button');
        button.className = 'node';
        button.innerHTML = `<strong>${{escapeHtml(n.name)}}<\/strong>
          <span>${{escapeHtml(n.kind)}} · ${{escapeHtml(n.path)}}:${{n.line}}<\/span>`;
        button.onclick = () => showDetail(n.id);
        list.appendChild(button);
      }});
    }}
    document.querySelector('#search').addEventListener('input', e =>
      renderList(e.target.value)
    );
    renderList();

    const svg = document.querySelector('#graph');
    const width = svg.clientWidth || 900;
    const height = svg.clientHeight || 700;
    const cx = width / 2, cy = height / 2;
    const angleStep = (Math.PI * 2) / Math.max(graph.nodes.length, 1);
    graph.nodes.forEach((n,i) => {{
      const radius = Math.min(width,height) * (0.18 + (i % 5) * 0.055);
      const angle = i * angleStep;
      n.x = cx + Math.cos(angle) * radius;
      n.y = cy + Math.sin(angle) * radius;
    }});
    for (const edge of graph.edges.slice(0,500)) {{
      const a=byId[edge.source], b=byId[edge.target];
      if (!a || !b) continue;
      const line=document.createElementNS('http://www.w3.org/2000/svg','line');
      line.setAttribute('x1',a.x); line.setAttribute('y1',a.y);
      line.setAttribute('x2',b.x); line.setAttribute('y2',b.y);
      line.setAttribute('stroke','#1f6b4555'); line.setAttribute('stroke-width','1');
      svg.appendChild(line);
    }}
    graph.nodes.slice(0,500).forEach(n => {{
      const circle=document.createElementNS('http://www.w3.org/2000/svg','circle');
      circle.setAttribute('cx',n.x); circle.setAttribute('cy',n.y);
      circle.setAttribute('r',n.kind==='file'?7:5);
      circle.setAttribute('fill',n.kind==='file'?'#171916':'#55aa78');
      circle.style.cursor='pointer';
      circle.onclick=()=>showDetail(n.id);
      svg.appendChild(circle);
    }});
  </script>
</body>
</html>
"""
