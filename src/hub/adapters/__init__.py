from __future__ import annotations

from ..config import Config
from .base import WorkItemAdapter


def make_adapter(cfg: Config) -> WorkItemAdapter:
    kind = cfg.tracker.kind
    if kind == "jira":
        from .jira import JiraAdapter

        return JiraAdapter.from_env()
    if kind == "ado":
        from .ado import AdoAdapter

        return AdoAdapter.from_env()
    if kind == "file":
        from .file import FileAdapter

        return FileAdapter()
    raise ValueError(f"unknown tracker kind: {kind}")
