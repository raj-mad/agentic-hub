from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

from .models import Phase


class RunState(BaseModel):
    run_id: str
    phase: Phase = Phase.intake
    impl_cycles: int = 0
    review_rounds: int = 0
    test_hashes: dict[str, str] = Field(default_factory=dict)
    history: list[str] = Field(default_factory=list)
    escalation_reason: str = ""

    def log(self, msg: str) -> None:
        self.history.append(msg)


class RunStore:
    """Persists run state and artifacts under <root>/<run_id>/."""

    def __init__(self, root: Path, run_id: str):
        self.dir = Path(root) / run_id
        self.dir.mkdir(parents=True, exist_ok=True)

    def save_state(self, state: RunState) -> None:
        (self.dir / "state.json").write_text(state.model_dump_json(indent=2), encoding="utf-8")

    def load_state(self, run_id: str) -> RunState:
        p = self.dir / "state.json"
        if p.exists():
            return RunState.model_validate_json(p.read_text(encoding="utf-8"))
        return RunState(run_id=run_id)

    def write(self, name: str, content: str | BaseModel | dict) -> Path:
        p = self.dir / name
        if isinstance(content, BaseModel):
            content = content.model_dump_json(indent=2)
        elif isinstance(content, dict):
            content = json.dumps(content, indent=2)
        p.write_text(content, encoding="utf-8")
        return p
