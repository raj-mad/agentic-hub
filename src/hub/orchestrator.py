from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .config import Config
from .guardrails import hash_dirs, tampered
from .models import Phase, ReviewReport, Spec, TestReport, WorkItem
from .runners.tests import run_tests
from .spokes.base import Deliverer, Implementer, ReviewLens, SpecAgent, TestWriter
from .state import RunState, RunStore

TestRunner = Callable[[Path, list[str]], TestReport]


@dataclass
class Spokes:
    spec: SpecAgent
    test_writer: TestWriter
    implementer: Implementer
    review: ReviewLens
    deliver: Deliverer


@dataclass
class Outcome:
    state: RunState
    result: str = ""


class Hub:
    """Owns the state machine. Never writes code; delegates, runs gates, persists state."""

    def __init__(
        self,
        cfg: Config,
        spokes: Spokes,
        store: RunStore,
        test_runner: TestRunner = run_tests,
    ):
        self.cfg = cfg
        self.spokes = spokes
        self.store = store
        self.run_tests = test_runner
        self.repo = Path(cfg.repo.path).resolve()

    def _set(self, state: RunState, phase: Phase) -> None:
        state.phase = phase
        state.log(f"-> {phase.value}")
        self.store.save_state(state)

    def _escalate(self, state: RunState, reason: str) -> Outcome:
        state.escalation_reason = reason
        self._set(state, Phase.escalated)
        return Outcome(state, f"ESCALATED: {reason}")

    async def run(self, item: WorkItem) -> Outcome:
        state = self.store.load_state(item.id)
        self.store.write("workitem.json", item)

        self._set(state, Phase.spec)
        spec: Spec = await self.spokes.spec.run(item)
        self.store.write("spec.json", spec)
        if spec.open_questions:
            return self._escalate(state, f"spec has open questions: {spec.open_questions}")

        self._set(state, Phase.tests)
        await self.spokes.test_writer.run(spec, self.repo)
        baseline = self.run_tests(self.repo, self.cfg.repo.test_command)
        if baseline.passed:
            return self._escalate(state, "tests passed before any implementation (tests prove nothing)")
        state.test_hashes = hash_dirs(self.repo, self.cfg.repo.test_dirs)

        report: TestReport | None = baseline
        findings = []
        review = ReviewReport()
        self._set(state, Phase.impl)

        while True:
            green = await self._impl_loop(state, spec, report, findings)
            if not green:
                return self._escalate(
                    state, f"tests still failing after {self.cfg.limits.impl_loops} implement cycles"
                )

            self._set(state, Phase.review)
            review = await self.spokes.review.run(spec, self.repo)
            self.store.write(f"findings_round{state.review_rounds}.json", review)
            if review.errors:
                state.log(f"review lenses failed: {review.errors}")
            blocking = review.blocking(self.cfg.review.block_on)
            if not blocking and not review.errors:
                break
            if not blocking and review.errors:
                return self._escalate(state, f"review lenses failed to run: {review.errors}")
            if state.review_rounds >= self.cfg.limits.review_rounds:
                return self._escalate(
                    state, f"{len(blocking)} blocking findings after {state.review_rounds} fix rounds"
                )
            state.review_rounds += 1
            state.impl_cycles = 0  # fresh implement budget for each review fix round
            findings = blocking
            report = None
            self._set(state, Phase.impl)

        self._set(state, Phase.deliver)
        url = await self.spokes.deliver.run(item, spec, review, self.repo)
        self.store.write("review_report.json", review)
        self._set(state, Phase.done)
        return Outcome(state, url)

    async def _impl_loop(self, state: RunState, spec: Spec, report: TestReport | None, findings) -> bool:
        """Implement -> run tests, at most `impl_loops` cycles. Returns True when green."""
        while state.impl_cycles < self.cfg.limits.impl_loops:
            state.impl_cycles += 1
            state.log(f"impl cycle {state.impl_cycles}")
            await self.spokes.implementer.run(spec, self.repo, report, findings)

            changed = tampered(state.test_hashes, hash_dirs(self.repo, self.cfg.repo.test_dirs))
            if changed:
                # implementer touched tests: revert is the spoke's job; hub just fails the cycle
                state.log(f"test tampering detected: {changed}")
                report = TestReport(passed=False, output=f"You modified protected test files: {changed}. Do not.")
                self.store.save_state(state)
                continue

            report = self.run_tests(self.repo, self.cfg.repo.test_command)
            self.store.write(f"tests_cycle{state.impl_cycles}.json", report)
            self.store.save_state(state)
            if report.passed:
                return True
        return False
