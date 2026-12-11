from pathlib import Path

from codemap.agent import install
from codemap.mcp import _response


def test_install_generic_writes_agent_instructions(tmp_path: Path):
    installed = install(tmp_path, "generic")

    assert len(installed) == 1
    assert "codemap" in installed[0].read_text(encoding="utf-8")


def test_install_mcp_writes_server_config(tmp_path: Path):
    installed = install(tmp_path, "mcp")

    config = installed[0].read_text(encoding="utf-8")
    assert "codemap-mcp" in config


def test_mcp_initialize_and_tools_list():
    initialized = _response({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {},
    })
    assert initialized["result"]["serverInfo"]["name"] == "codemap"

    listed = _response({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {},
    })
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert "codemap_scan" in names
    assert "codemap_query" in names
