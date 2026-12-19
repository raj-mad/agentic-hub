from __future__ import annotations

import os

import httpx

from ..models import WorkItem
from .base import split_criteria


def adf_to_text(node) -> str:
    """Flatten Atlassian Document Format (Jira Cloud v3 descriptions) to plain text."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    t = node.get("type")
    if t == "text":
        return node.get("text", "")
    if t == "hardBreak":
        return "\n"
    inner = "".join(adf_to_text(c) for c in node.get("content", []))
    if t == "listItem":
        return f"- {inner.strip()}\n"
    if t in ("paragraph", "heading"):
        return inner + "\n"
    return inner


class JiraAdapter:
    def __init__(self, base_url: str, email: str, token: str, client: httpx.AsyncClient | None = None):
        self.base = base_url.rstrip("/")
        self.client = client or httpx.AsyncClient(auth=(email, token), timeout=30)

    @classmethod
    def from_env(cls) -> "JiraAdapter":
        try:
            return cls(os.environ["JIRA_BASE_URL"], os.environ["JIRA_EMAIL"], os.environ["JIRA_TOKEN"])
        except KeyError as e:
            raise SystemExit(f"missing env var {e} for Jira") from None

    async def fetch(self, ref: str) -> WorkItem:
        r = await self.client.get(f"{self.base}/rest/api/3/issue/{ref}", params={"fields": "summary,description"})
        r.raise_for_status()
        f = r.json()["fields"]
        desc = adf_to_text(f.get("description"))
        head, _, ac = desc.partition("Acceptance Criteria")
        return WorkItem(
            id=ref,
            title=f.get("summary", ""),
            description=head.strip(),
            acceptance_criteria=split_criteria(ac),
            url=f"{self.base}/browse/{ref}",
            source="jira",
        )

    async def comment(self, ref: str, text: str) -> None:
        body = {"body": {"type": "doc", "version": 1, "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": text}]}]}}
        r = await self.client.post(f"{self.base}/rest/api/3/issue/{ref}/comment", json=body)
        r.raise_for_status()
