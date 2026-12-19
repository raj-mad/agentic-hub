from pathlib import Path

from hub.agent import build_options


def _opts(write_dirs):
    return build_options(
        system="s", repo=Path("."), write_dirs=write_dirs, output=None,
        max_turns=1, max_budget_usd=None, model=None,
    )


def test_write_tools_never_preapproved_so_path_scope_always_runs():
    o = _opts(["src"])
    assert "Write" in o.tools and "Edit" in o.tools
    assert "Write" not in o.allowed_tools and "Edit" not in o.allowed_tools


def test_read_only_spoke_gets_no_write_tools_and_no_bash():
    o = _opts([])
    assert "Write" not in o.tools and "Edit" not in o.tools
    assert "Bash" in o.disallowed_tools
