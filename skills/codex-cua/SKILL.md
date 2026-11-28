---
name: codex-cua
description: Delegate a local browser or desktop UI task to Codex and receive a structured result. Use when another agent needs Codex to observe or operate an interface and verify the outcome.
---

# Codex Computer Use

Call this skill from the agent that owns the user's task. Give Codex one scoped GUI job and collect its result. If you receive the job as the Codex worker, perform it in the current session.

## Submit a job

Run [the client](scripts/delegate.py) with a single JSON object on stdin. Use its absolute path if you are outside the skill directory. Pass the intended local workspace with `--cwd`. The execution host needs Python 3, a signed-in Codex CLI, Cua Driver on PATH (or `--driver /path/to/cua-driver`), and access to the target desktop.

```sh
python3 scripts/delegate.py --cwd "$PWD" --timeout 120 <<'TASK'
{
  "target": "macOS Calculator, already open",
  "goal": "Read the current display value",
  "allowed_actions": ["Find the Calculator window", "Read a fresh window snapshot"],
  "completion_condition": "Return the value visible in the fresh Calculator snapshot",
  "constraints": ["Keep the Calculator window and its contents unchanged"]
}
TASK
```

The first four fields are required. `target`, `goal`, and `completion_condition` are non-empty strings. `allowed_actions` is a non-empty array of strings. `constraints` is an optional array of strings. Include any authorized output location or limits on access in these fields. Keep jobs that operate on the same window or tab sequential.

Each job starts a fresh `codex exec` run with GPT-6.1 Terra (`gpt-6.1-terra`), Medium reasoning effort (`model_reasoning_effort="medium"`), and Full Access (`--sandbox danger-full-access`, `--ask-for-approval never`). The invocation supplies Cua Driver as a local MCP server and sets its default tool approval to `approve`. The worker stays within the job's `allowed_actions` and verifies the outcome.

## Consume the result

Read the single JSON object on stdout. It contains `status`, `summary`, `evidence` (UI observations), `artifacts` (paths or URLs), `required_input` (string or null), `tool_calls` (Cua Driver names and statuses), and `thread_id` (string or null). CLI diagnostics go to stderr.

- Exit 0 and `completed` means the worker reported a verified outcome. Check `evidence` against the job's completion condition.
- Exit 1 and `partial`, `blocked`, or `failed` means the job needs follow-up. Use `summary` and `required_input` to decide what to do.
- Exit 2 and `invalid_request`, `timeout`, `cancelled`, or `error` reports a client or execution problem. After an interrupted GUI action, inspect the current UI state before retrying.
