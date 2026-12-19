from __future__ import annotations

from pathlib import Path

from ..models import WorkItem


class FileAdapter:
    """Reads a WorkItem from a JSON file. For local runs and tests; comments print to stdout."""

    async def fetch(self, ref: str) -> WorkItem:
        return WorkItem.model_validate_json(Path(ref).read_text(encoding="utf-8"))

    async def comment(self, ref: str, text: str) -> None:
        print(f"[comment on {ref}]\n{text}")
