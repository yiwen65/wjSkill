---
name: codex-cua
description: Default skill for real browser and desktop GUI tasks (Computer Use, CUA), even if the user does not name a skill. Route webpages and browser tabs to Codex @Chrome by default and desktop apps to built-in Computer Use. Covers opening links or apps, clicking, typing, filling forms, taking screenshots, and checking visible UI state. 适用于电脑操作、打开网页、操作浏览器、点击、填表、截图和操作桌面应用。
---

# Codex Computer Use

When a request requires observing or operating a real browser tab or desktop app, use this skill by default. Choose the GUI surface before submitting a job. Requests for instructions or work that can be completed entirely through files, commands, or APIs stay with the calling agent.

If you are already the Codex worker receiving a delegated job, carry out the GUI work in the current session with `cua_repl`.

## Choose the GUI surface

- For websites and browser tabs, use Codex's [@Chrome](plugin://browser@openai-bundled?browserFamily=chrome) by default. If the current Codex session has browser access, use it there and verify the visible result. Other callers submit a job with the URL or tab identity in `target` and need a Codex worker with access to the selected browser. When the user names a different supported browser, use that browser.
- For native desktop apps and system dialogs, delegate the GUI portion to Codex's built-in Computer Use. Treat a browser's webpage as a browser target and an OS permission or file picker dialog as a desktop target.

## Submit a job

Run [the client](scripts/delegate.py) with a single JSON object on stdin. Use its absolute path if you are outside the skill directory. Pass the intended local workspace with `--cwd`. The host needs Python 3 and a signed-in Codex CLI session with `cua_repl` available. Browser jobs require a connected [Chrome integration](https://learn.chatgpt.com/docs/chrome-extension) by default. Desktop jobs require [Computer Use](https://learn.chatgpt.com/docs/computer-use) and target app access.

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

Each job starts a fresh `codex exec` run with GPT-6.1 Terra (`gpt-6.1-terra`), Medium reasoning effort (`model_reasoning_effort="medium"`), and Full Access (`--sandbox danger-full-access`, `--ask-for-approval never`). GUI actions use `cua_repl` and follow its app access controls. The worker stays within the job's `allowed_actions` and verifies the outcome.

## Consume the result

Read the single JSON object on stdout. It contains `status`, `summary`, `evidence` (UI observations), `artifacts` (paths or URLs), `required_input` (string or null), `tool_calls` (records with `server: "cua_repl"`, `tool`, and `status`), and `thread_id` (string or null). CLI diagnostics go to stderr.

- Exit 0 and `completed` means the worker reported a verified outcome. Check `evidence` against the job's completion condition.
- Exit 1 and `partial`, `blocked`, or `failed` means the job needs follow-up. Use `summary` and `required_input` to decide what to do.
- Exit 2 and `invalid_request`, `timeout`, `cancelled`, or `error` reports a client or execution problem. After an interrupted GUI action, inspect the current UI state before retrying.

## End the Codex worker

After collecting the result and confirming that no follow-up needs the worker, shut down the Codex process you started for the job and verify that it exited. `delegate.py` waits for its one-shot worker to exit and handles timeout or interruption cleanup. If you started a persistent worker yourself, request a graceful exit through its session or process handle. Limit cleanup to the worker you started.
