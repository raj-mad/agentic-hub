# agentic-hub

Hub-and-spoke agent framework for spec-driven development. Give it a Jira / Azure DevOps story; it produces a reviewed branch and PR. A human merges.

```
Hub (state machine, runs tests itself, enforces caps)
 ├─ Spec Agent     story -> Given/When/Then spec (open questions => escalate)
 ├─ Test Writer    spec -> failing tests (writes only under tests/)
 ├─ Implementer    make tests pass (writes only under src/); max 3 implement->test cycles, else escalate
 ├─ Review Lens    parallel read-only reviewers: security, no_slop, quality, chaos -> deduped findings
 │                 blocking findings => Implementer again (max 2 review rounds)
 └─ Delivery       local branch + commit; push/PR/tracker comment only after approval; never merges
```

## Guarantees enforced in code (not by prompts)
- The hub runs the test command; an agent's claim of "green" is ignored.
- Tests that already pass before implementation => escalate (they prove nothing).
- Test files are hashed after the Implementer runs; any edit fails the cycle.
- Spokes have no Bash or network; writes are restricted to their directories.
- A reviewer lens that crashes is reported and blocks delivery; it never counts as "no findings".
- Ticket text is wrapped as untrusted data.

## Use
```powershell
python -m venv .venv; .venv\Scripts\pip install -e .[dev]
# tracker creds via env: JIRA_BASE_URL/JIRA_EMAIL/JIRA_TOKEN or ADO_ORG_URL/ADO_PROJECT/ADO_PAT
hub run PROJ-123 --dry-run      # commits locally only
hub run PROJ-123                # asks before push, PR, comment
```
Set `repo.path` and `repo.test_command` in `config.yaml` to point at the target repo. Local try-out: `tracker.kind: file` and `hub run examples/sample-story.json`.

Add a review lens: drop `src/hub/lenses/<name>.md` and add `<name>` to `review.lenses`.

## Status
Unit-tested with fake agents (state machine, caps, tampering, parallel fan-out, adapters against mocked HTTP). The live LLM spokes and real Jira/ADO calls are not yet exercised end to end.

Test: `pytest`
