import subprocess
from pathlib import Path

import pytest

from hub.config import Config
from hub.delivery import GitDeliverer
from hub.models import Criterion, ReviewReport, Spec, WorkItem

ITEM = WorkItem(id="DEMO-1", title="Add thing")
SPEC = Spec(summary="s", requirements=["r"], criteria=[Criterion(id="AC-1", given="g", when="w", then="t")])


def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       cwd=repo, capture_output=True, text=True, check=True)
    return r.stdout.strip()


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "README.md").write_text("x")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "init")
    return tmp_path


def _deliver(repo):
    d = GitDeliverer(Config(), adapter=None, dry_run=True)
    return d.run(ITEM, SPEC, ReviewReport(), repo)


@pytest.fixture(autouse=True)
def _git_identity(monkeypatch):
    for k, v in {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                 "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}.items():
        monkeypatch.setenv(k, v)


async def test_commits_work_on_branch_and_never_ships_runs_when_gitignored(repo):
    (repo / ".gitignore").write_text(".runs/\n")
    (repo / "src").mkdir()
    (repo / "src" / "a.py").write_text("x = 1")
    (repo / ".runs").mkdir()
    (repo / ".runs" / "state.json").write_text("{}")
    out = await _deliver(repo)
    assert "dry-run" in out
    assert git(repo, "branch", "--show-current") == "hub/DEMO-1-add-thing"
    files = git(repo, "show", "--name-only", "--format=", "HEAD").split()
    assert "src/a.py" in files
    assert not any(f.startswith(".runs") for f in files)


async def test_runs_dir_excluded_even_when_not_gitignored(repo):
    (repo / "src").mkdir()
    (repo / "src" / "a.py").write_text("x = 1")
    (repo / ".runs").mkdir()
    (repo / ".runs" / "state.json").write_text("{}")
    await _deliver(repo)
    files = git(repo, "show", "--name-only", "--format=", "HEAD").split()
    assert "src/a.py" in files
    assert not any(f.startswith(".runs") for f in files)


async def test_rerun_reuses_existing_branch(repo):
    (repo / "a.txt").write_text("1")
    await _deliver(repo)
    git(repo, "switch", "main")
    (repo / "b.txt").write_text("2")
    await _deliver(repo)
    assert git(repo, "branch", "--show-current") == "hub/DEMO-1-add-thing"
