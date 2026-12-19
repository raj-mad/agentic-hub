from __future__ import annotations

from pathlib import Path
from typing import Protocol

from ..models import Finding, ReviewReport, Spec, TestReport, WorkItem


class SpecAgent(Protocol):
    async def run(self, item: WorkItem) -> Spec: ...


class TestWriter(Protocol):
    async def run(self, spec: Spec, repo: Path) -> None: ...


class Implementer(Protocol):
    async def run(self, spec: Spec, repo: Path, report: TestReport | None, findings: list[Finding]) -> None: ...


class ReviewLens(Protocol):
    async def run(self, spec: Spec, repo: Path) -> ReviewReport: ...


class Deliverer(Protocol):
    async def run(self, item: WorkItem, spec: Spec, review: ReviewReport, repo: Path) -> str: ...
