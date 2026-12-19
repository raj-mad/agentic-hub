from __future__ import annotations

import asyncio
from pathlib import Path

from pydantic import BaseModel

from ..agent import run_agent
from ..config import Config
from ..models import SEVERITY_ORDER, Finding, ReviewReport, Spec

_LENS_DIR = Path(__file__).parent.parent / "lenses"


class _LensOutput(BaseModel):
    findings: list[Finding]


def _load_lens(name: str) -> str:
    return (_LENS_DIR / f"{name}.md").read_text(encoding="utf-8")


async def _review_one(name: str, spec: Spec, repo: Path) -> list[Finding]:
    system = (
        _load_lens(name)
        + "\n\nYou are read-only. Inspect the repository (source and tests) and return structured findings."
        + f" Set lens='{name}' on every finding."
    )
    out = await run_agent(
        prompt=f"Review the implementation against this spec.\n\n{spec.model_dump_json(indent=2)}",
        system=system,
        repo=repo,
        output=_LensOutput,
        max_turns=30,
    )
    assert isinstance(out, _LensOutput)
    for f in out.findings:
        f.lens = name
    return out.findings


def dedupe(findings: list[Finding]) -> list[Finding]:
    """Same file+line+title from several lenses collapses to one, keeping the highest severity."""
    best: dict[tuple, Finding] = {}
    for f in findings:
        key = (f.file, f.line, f.title.strip().lower())
        cur = best.get(key)
        if cur is None or SEVERITY_ORDER.index(f.severity) < SEVERITY_ORDER.index(cur.severity):
            best[key] = f
    return sorted(best.values(), key=lambda f: SEVERITY_ORDER.index(f.severity))


class LlmReviewLens:
    """Review Lens spoke: fans out one read-only reviewer per lens, in parallel, and aggregates."""

    def __init__(self, cfg: Config, reviewer=_review_one):
        self.cfg = cfg
        self.reviewer = reviewer

    async def run(self, spec: Spec, repo: Path) -> ReviewReport:
        names = self.cfg.review.lenses
        results = await asyncio.gather(*(self.reviewer(n, spec, repo) for n in names), return_exceptions=True)
        findings: list[Finding] = []
        errors: list[str] = []
        for name, res in zip(names, results):
            if isinstance(res, BaseException):
                errors.append(f"{name}: {res}")  # a crashed lens is reported, never treated as 'no findings'
            else:
                findings.extend(res)
        return ReviewReport(findings=dedupe(findings), errors=errors)
