from __future__ import annotations

from pathlib import Path

from ..agent import run_agent
from ..config import Config
from ..guardrails import untrusted
from ..models import Finding, Spec, TestReport, WorkItem
from ..prompts import load


class LlmSpecAgent:
    def __init__(self, cfg: Config):
        self.cfg = cfg

    async def run(self, item: WorkItem) -> Spec:
        ticket = untrusted(item.model_dump_json(indent=2))
        out = await run_agent(
            prompt=f"Write the spec for this work item.\n\n{ticket}",
            system=load("spec"),
            repo=Path(self.cfg.repo.path).resolve(),
            output=Spec,
            max_turns=20,
        )
        assert isinstance(out, Spec)
        return out


class LlmTestWriter:
    def __init__(self, cfg: Config):
        self.cfg = cfg

    async def run(self, spec: Spec, repo: Path) -> None:
        await run_agent(
            prompt=f"Write failing tests for this spec.\n\n{spec.model_dump_json(indent=2)}",
            system=load("test_writer"),
            repo=repo,
            write_dirs=self.cfg.repo.test_dirs,
        )


class LlmImplementer:
    def __init__(self, cfg: Config):
        self.cfg = cfg

    async def run(self, spec: Spec, repo: Path, report: TestReport | None, findings: list[Finding]) -> None:
        parts = [f"Spec:\n{spec.model_dump_json(indent=2)}"]
        if report is not None:
            parts.append(f"Latest test run (passed={report.passed}):\n{report.output}")
        if findings:
            parts.append("Blocking review findings to fix:\n" + "\n".join(f.model_dump_json() for f in findings))
        await run_agent(
            prompt="\n\n".join(parts),
            system=load("implementer"),
            repo=repo,
            write_dirs=self.cfg.repo.src_dirs,
        )
