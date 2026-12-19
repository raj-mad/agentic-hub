from __future__ import annotations

import os

import httpx

from ..models import WorkItem
from .base import split_criteria, strip_html

API = "7.1"


class AdoAdapter:
    def __init__(self, org_url: str, project: str, pat: str, client: httpx.AsyncClient | None = None):
        self.org = org_url.rstrip("/")
        self.project = project
        self.client = client or httpx.AsyncClient(auth=("", pat), timeout=30)

    @classmethod
    def from_env(cls) -> "AdoAdapter":
        try:
            return cls(os.environ["ADO_ORG_URL"], os.environ["ADO_PROJECT"], os.environ["ADO_PAT"])
        except KeyError as e:
            raise SystemExit(f"missing env var {e} for Azure DevOps") from None

    async def fetch(self, ref: str) -> WorkItem:
        r = await self.client.get(f"{self.org}/{self.project}/_apis/wit/workitems/{ref}", params={"api-version": API})
        r.raise_for_status()
        f = r.json()["fields"]
        return WorkItem(
            id=str(ref),
            title=f.get("System.Title", ""),
            description=strip_html(f.get("System.Description", "")),
            acceptance_criteria=split_criteria(strip_html(f.get("Microsoft.VSTS.Common.AcceptanceCriteria", ""))),
            url=f"{self.org}/{self.project}/_workitems/edit/{ref}",
            source="ado",
        )

    async def comment(self, ref: str, text: str) -> None:
        r = await self.client.post(
            f"{self.org}/{self.project}/_apis/wit/workItems/{ref}/comments",
            params={"api-version": "7.1-preview.4"},
            json={"text": text},
        )
        r.raise_for_status()
