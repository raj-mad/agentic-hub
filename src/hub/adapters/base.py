from __future__ import annotations

import re
from typing import Protocol

from ..models import WorkItem


class WorkItemAdapter(Protocol):
    async def fetch(self, ref: str) -> WorkItem: ...
    async def comment(self, ref: str, text: str) -> None: ...


def split_criteria(text: str) -> list[str]:
    """Pull bullet/numbered lines out of an 'Acceptance Criteria' block."""
    out = []
    for line in text.splitlines():
        m = re.match(r"\s*(?:[-*•]|\d+[.)])\s+(.*\S)", line)
        if m:
            out.append(m.group(1))
    return out


def strip_html(html: str) -> str:
    text = re.sub(r"<(br|/p|/li|/div)\s*/?>", "\n", html, flags=re.I)
    text = re.sub(r"<li[^>]*>", "- ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    for a, b in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'")):
        text = text.replace(a, b)
    return text.strip()
