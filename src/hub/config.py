from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class TrackerCfg(BaseModel):
    kind: str = "file"


class RepoCfg(BaseModel):
    path: str = "."
    test_command: list[str] = Field(default_factory=lambda: ["python", "-m", "pytest", "-q"])
    src_dirs: list[str] = Field(default_factory=lambda: ["src"])
    test_dirs: list[str] = Field(default_factory=lambda: ["tests"])


class LimitsCfg(BaseModel):
    impl_loops: int = 3
    review_rounds: int = 2
    max_budget_usd: float = 10.0


class ReviewCfg(BaseModel):
    lenses: list[str] = Field(default_factory=lambda: ["security", "no_slop", "quality", "chaos"])
    block_on: list[str] = Field(default_factory=lambda: ["critical", "high"])


class DeliveryCfg(BaseModel):
    require_approval: bool = True
    base_branch: str = "main"


class Config(BaseModel):
    tracker: TrackerCfg = Field(default_factory=TrackerCfg)
    repo: RepoCfg = Field(default_factory=RepoCfg)
    limits: LimitsCfg = Field(default_factory=LimitsCfg)
    review: ReviewCfg = Field(default_factory=ReviewCfg)
    delivery: DeliveryCfg = Field(default_factory=DeliveryCfg)


def load_config(path: str | Path = "config.yaml") -> Config:
    p = Path(path)
    if not p.exists():
        return Config()
    return Config.model_validate(yaml.safe_load(p.read_text(encoding="utf-8")) or {})
