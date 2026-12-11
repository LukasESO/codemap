from pathlib import Path

from codemap.cli import main
from codemap.model import scan


def test_scan_finds_python_symbols(tmp_path: Path):
    (tmp_path / "models.py").write_text(
        "class Database:\n"
        "    pass\n\n"
        "def authenticate(user):\n"
        "    return True\n",
        encoding="utf-8",
    )

    graph = scan(tmp_path)

    names = {node["name"] for node in graph.nodes.values()}
    assert "Database" in names
    assert "authenticate" in names
    assert any(node["kind"] == "file" for node in graph.nodes.values())


def test_scan_resolves_local_python_import(tmp_path: Path):
    (tmp_path / "models.py").write_text(
        "class Database:\n    pass\n",
        encoding="utf-8",
    )
    (tmp_path / "app.py").write_text(
        "from models import Database\n",
        encoding="utf-8",
    )

    graph = scan(tmp_path)

    assert any(edge["kind"] == "resolves_to" for edge in graph.edges)


def test_cli_writes_expected_outputs(tmp_path: Path):
    (tmp_path / "main.py").write_text(
        "def run():\n    return 1\n",
        encoding="utf-8",
    )
    output = tmp_path / "result"

    assert main(["scan", str(tmp_path), "--out", str(output)]) == 0
    assert (output / "graph.json").exists()
    assert (output / "GRAPH_REPORT.md").exists()
    assert (output / "graph.html").exists()
