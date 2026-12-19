from __future__ import annotations

from pathlib import Path
from typing import TypeVar

from claude_agent_sdk import (
    ClaudeAgentOptions,
    PermissionResultAllow,
    PermissionResultDeny,
    ResultMessage,
    query,
)
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

READ_TOOLS = ["Read", "Grep", "Glob"]
WRITE_TOOLS = ["Write", "Edit"]
FORBIDDEN = ["WebFetch", "WebSearch", "Task"]  # spokes get no network and cannot spawn their own agents


class AgentError(RuntimeError):
    pass


def _scoped_permission(repo: Path, write_dirs: list[str]):
    roots = [(repo / d).resolve() for d in write_dirs]

    async def can_use_tool(tool: str, tool_input: dict, _ctx):
        if tool in WRITE_TOOLS:
            target = Path(tool_input.get("file_path", "")).resolve()
            if not any(target.is_relative_to(r) for r in roots):
                return PermissionResultDeny(message=f"{tool} outside allowed dirs {write_dirs}")
        if tool == "Bash":
            return PermissionResultDeny(message="Bash is not available to spokes; the hub runs tests.")
        return PermissionResultAllow()

    return can_use_tool


def build_options(
    *,
    system: str,
    repo: Path,
    write_dirs: list[str],
    output: type[BaseModel] | None,
    max_turns: int,
    max_budget_usd: float | None,
    model: str | None,
) -> ClaudeAgentOptions:
    tools = READ_TOOLS + (WRITE_TOOLS if write_dirs else [])
    return ClaudeAgentOptions(
        system_prompt=system,
        cwd=str(repo),
        tools=tools,
        # Only read tools are pre-approved. Write/Edit must NOT be listed here: an allowed_tools entry
        # auto-approves before can_use_tool runs, which would bypass the write-directory scope.
        allowed_tools=list(READ_TOOLS),
        disallowed_tools=FORBIDDEN + ["Bash"],
        can_use_tool=_scoped_permission(repo, write_dirs),
        max_turns=max_turns,
        max_budget_usd=max_budget_usd,
        model=model,
        setting_sources=[],  # do not inherit user/project settings into spokes
        output_format={"type": "json_schema", "schema": output.model_json_schema()} if output else None,
    )


async def run_agent(
    *,
    prompt: str,
    system: str,
    repo: Path,
    write_dirs: list[str] | None = None,
    output: type[T] | None = None,
    max_turns: int = 40,
    max_budget_usd: float | None = None,
    model: str | None = None,
) -> T | str:
    """Run one spoke session. Read-only unless write_dirs is given. Structured output if `output` set.
    One retry on invalid structured output, then raise."""
    write_dirs = write_dirs or []
    last_err = ""
    for attempt in range(2):
        opts = build_options(
            system=system, repo=repo, write_dirs=write_dirs, output=output,
            max_turns=max_turns, max_budget_usd=max_budget_usd, model=model,
        )
        text, structured = "", None
        async for msg in query(prompt=prompt + (f"\n\nPrevious attempt failed: {last_err}" if last_err else ""), options=opts):
            if isinstance(msg, ResultMessage):
                if msg.is_error:
                    raise AgentError(
                        f"agent failed: {msg.subtype} status={msg.api_error_status} "
                        f"errors={msg.errors} result={msg.result}"
                    )
                text, structured = msg.result or "", msg.structured_output
        if output is None:
            return text
        try:
            return output.model_validate(structured)
        except ValidationError as e:
            last_err = str(e)[:500]
    raise AgentError(f"invalid structured output after retry: {last_err}")
