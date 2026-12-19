from pathlib import Path

import pytest

from hub.config import Config
from hub.models import Criterion, Finding, Phase, ReviewReport, Severity, Spec, TestReport, WorkItem
from hub.orchestrator import Hub, Spokes
from hub.state import RunStore

ITEM = WorkItem(id="PROJ-1", title="t")
SPEC = Spec(summary="s", requirements=["r"], criteria=[Criterion(id="AC-1", given="g", when="w", then="t")])


class FakeSpec:
    def __init__(self, spec=SPEC):
        self.spec = spec

    async def run(self, item):
        return self.spec


class FakeTests:
    async def run(self, spec, repo):
        (repo / "tests").mkdir(exist_ok=True)
        (repo / "tests" / "test_x.py").write_text("# test")


class FakeImpl:
    def __init__(self):
        self.calls = 0
        self.seen_findings = []

    async def run(self, spec, repo, report, findings):
        self.calls += 1
        self.seen_findings.append(list(findings))


class FakeReview:
    def __init__(self, rounds):
        self.rounds = list(rounds)

    async def run(self, spec, repo):
        return self.rounds.pop(0) if self.rounds else ReviewReport()


class FakeDeliver:
    async def run(self, item, spec, review, repo):
        return "http://pr/1"


def make(tmp_path, impl, review, results, **limits):
    cfg = Config()
    cfg.repo.path = str(tmp_path)
    for k, v in limits.items():
        setattr(cfg.limits, k, v)
    it = iter(results)

    def runner(repo: Path, cmd):
        return next(it)

    spokes = Spokes(FakeSpec(), FakeTests(), impl, review, FakeDeliver())
    return Hub(cfg, spokes, RunStore(tmp_path / ".runs", "PROJ-1"), runner)


RED = TestReport(passed=False, failed=1, output="boom")
GREEN = TestReport(passed=True, total=1)


async def test_happy_path_green_on_second_cycle(tmp_path):
    impl = FakeImpl()
    hub = make(tmp_path, impl, FakeReview([ReviewReport()]), [RED, RED, GREEN])
    out = await hub.run(ITEM)
    assert out.state.phase == Phase.done
    assert impl.calls == 2
    assert out.result == "http://pr/1"


async def test_escalates_after_exactly_three_failed_cycles(tmp_path):
    impl = FakeImpl()
    hub = make(tmp_path, impl, FakeReview([]), [RED, RED, RED, RED])
    out = await hub.run(ITEM)
    assert out.state.phase == Phase.escalated
    assert impl.calls == 3


async def test_escalates_if_tests_pass_before_implementation(tmp_path):
    hub = make(tmp_path, FakeImpl(), FakeReview([]), [GREEN])
    out = await hub.run(ITEM)
    assert out.state.phase == Phase.escalated
    assert "prove nothing" in out.state.escalation_reason


async def test_open_questions_escalate_before_any_work(tmp_path):
    cfg_spec = SPEC.model_copy(update={"open_questions": ["which db?"]})
    hub = make(tmp_path, FakeImpl(), FakeReview([]), [])
    hub.spokes.spec = FakeSpec(cfg_spec)
    out = await hub.run(ITEM)
    assert out.state.phase == Phase.escalated


async def test_blocking_finding_triggers_fix_round_then_passes(tmp_path):
    bad = ReviewReport(findings=[Finding(lens="security", severity=Severity.high, title="sqli")])
    impl = FakeImpl()
    hub = make(tmp_path, impl, FakeReview([bad, ReviewReport()]), [RED, GREEN, GREEN])
    out = await hub.run(ITEM)
    assert out.state.phase == Phase.done
    assert out.state.review_rounds == 1
    assert impl.seen_findings[-1][0].title == "sqli"


async def test_review_rounds_capped(tmp_path):
    bad = ReviewReport(findings=[Finding(lens="security", severity=Severity.critical, title="x")])
    hub = make(tmp_path, FakeImpl(), FakeReview([bad, bad, bad]), [RED, GREEN, GREEN, GREEN])
    out = await hub.run(ITEM)
    assert out.state.phase == Phase.escalated
    assert out.state.review_rounds == 2


async def test_failed_lens_does_not_silently_pass(tmp_path):
    broken = ReviewReport(errors=["chaos"])
    hub = make(tmp_path, FakeImpl(), FakeReview([broken]), [RED, GREEN])
    out = await hub.run(ITEM)
    assert out.state.phase == Phase.escalated


async def test_test_tampering_fails_the_cycle(tmp_path):
    class Tamperer(FakeImpl):
        async def run(self, spec, repo, report, findings):
            await super().run(spec, repo, report, findings)
            (repo / "tests" / "test_x.py").write_text("# weakened")

    impl = Tamperer()
    hub = make(tmp_path, impl, FakeReview([]), [RED, GREEN, GREEN, GREEN])
    out = await hub.run(ITEM)
    assert out.state.phase == Phase.escalated
    assert any("tampering" in h for h in out.state.history)
