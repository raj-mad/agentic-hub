from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class WorkItem(BaseModel):
    id: str
    title: str
    description: str = ""
    acceptance_criteria: list[str] = Field(default_factory=list)
    url: str = ""
    source: str = ""


class Criterion(BaseModel):
    id: str  # AC-1
    given: str
    when: str
    then: str


class Spec(BaseModel):
    summary: str
    requirements: list[str]
    criteria: list[Criterion]
    non_goals: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)


class TestReport(BaseModel):
    __test__ = False  # not a pytest class

    passed: bool
    total: int = 0
    failed: int = 0
    output: str = ""


class Severity(StrEnum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    info = "info"


SEVERITY_ORDER = [Severity.critical, Severity.high, Severity.medium, Severity.low, Severity.info]


class Finding(BaseModel):
    lens: str
    severity: Severity
    file: str = ""
    line: int = 0
    title: str
    detail: str = ""
    suggestion: str = ""


class ReviewReport(BaseModel):
    findings: list[Finding] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)  # lenses that failed to run

    def blocking(self, block_on: list[str]) -> list[Finding]:
        return [f for f in self.findings if f.severity.value in block_on]


class Phase(StrEnum):
    intake = "intake"
    spec = "spec"
    tests = "tests"
    impl = "impl"
    review = "review"
    deliver = "deliver"
    done = "done"
    escalated = "escalated"
