from __future__ import annotations

import re
import subprocess
from pathlib import Path

from ..models import TestReport

_TAIL = 6000


def run_tests(repo: Path, command: list[str], timeout: int = 600) -> TestReport:
    """Run the project's test command ourselves; never trust an agent's claim of green."""
    try:
        r = subprocess.run(command, cwd=repo, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return TestReport(passed=False, output=f"timeout after {timeout}s")
    except FileNotFoundError as e:
        return TestReport(passed=False, output=f"cannot run test command: {e}")
    out = (r.stdout + "\n" + r.stderr).strip()
    failed = _count(r"(\d+) failed", out)
    passed_n = _count(r"(\d+) passed", out)
    # exit code 5 = pytest collected nothing: not a pass
    return TestReport(
        passed=r.returncode == 0,
        total=failed + passed_n,
        failed=failed,
        output=out[-_TAIL:],
    )


def _count(pattern: str, text: str) -> int:
    m = re.search(pattern, text)
    return int(m.group(1)) if m else 0
