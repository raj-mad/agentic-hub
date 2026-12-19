from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from .adapters import make_adapter
from .config import load_config
from .delivery import GitDeliverer
from .orchestrator import Hub, Spokes
from .spokes.llm import LlmImplementer, LlmSpecAgent, LlmTestWriter
from .spokes.review_lens import LlmReviewLens
from .state import RunStore


async def _run(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    adapter = make_adapter(cfg)
    item = await adapter.fetch(args.ref)
    spokes = Spokes(
        spec=LlmSpecAgent(cfg),
        test_writer=LlmTestWriter(cfg),
        implementer=LlmImplementer(cfg),
        review=LlmReviewLens(cfg),
        deliver=GitDeliverer(cfg, adapter, dry_run=args.dry_run),
    )
    store = RunStore(Path(cfg.repo.path) / ".runs", item.id)
    outcome = await Hub(cfg, spokes, store).run(item)
    print(f"[{outcome.state.phase.value}] {outcome.result}")
    if outcome.state.phase.value == "escalated":
        if not args.dry_run:
            await adapter.comment(item.id, f"agentic-hub escalated: {outcome.state.escalation_reason}")
        return 2
    return 0


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
    p = argparse.ArgumentParser(prog="hub")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a story end to end")
    r.add_argument("ref", help="ticket key/id (Jira/ADO) or path to a JSON file for tracker=file")
    r.add_argument("--config", default="config.yaml")
    r.add_argument("--dry-run", action="store_true", help="commit locally only; no push, PR or comments")
    args = p.parse_args()
    raise SystemExit(asyncio.run(_run(args)))


if __name__ == "__main__":
    main()
