#!/usr/bin/env python3
"""Run one JSON computer-use job through the local Codex CLI."""

import argparse
from contextlib import suppress
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory


REFERENCES = Path(__file__).resolve().parents[1] / "references"
RESULT_SCHEMA = REFERENCES / "worker-result.schema.json"
WORKER_STATUSES = ("completed", "partial", "blocked", "failed")
TASK_FIELDS = ("target", "goal", "allowed_actions", "completion_condition")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def strings(value):
    return isinstance(value, list) and all(nonempty(item) for item in value)


def read_task():
    task = json.load(sys.stdin)
    if not isinstance(task, dict):
        raise ValueError("The task must be a JSON object")
    missing = set(TASK_FIELDS) - task.keys()
    extra = task.keys() - set(TASK_FIELDS) - {"constraints"}
    if missing:
        raise ValueError(f"Missing task fields: {', '.join(sorted(missing))}")
    if extra:
        raise ValueError(f"Unknown task fields: {', '.join(sorted(extra))}")
    for field in ("target", "goal", "completion_condition"):
        if not nonempty(task[field]):
            raise ValueError(f"{field} must be a non-empty string")
    if not strings(task["allowed_actions"]) or not task["allowed_actions"]:
        raise ValueError("allowed_actions must be a non-empty array of non-empty strings")
    if not strings(task.get("constraints", [])):
        raise ValueError("constraints must be an array of non-empty strings")
    return task


def stop_process(process):
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGINT)
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def read_events(log, output):
    turn_completed = False
    error = None
    for line in log:
        event = json.loads(line)
        kind = event.get("type")
        if kind == "thread.started":
            output["thread_id"] = event["thread_id"]
        elif kind == "turn.completed":
            turn_completed = True
        elif kind == "turn.failed":
            error = event.get("error", {}).get("message") or error
        elif kind == "error":
            error = event.get("message") or error
        elif kind == "item.completed":
            item = event["item"]
            if item.get("type") == "mcp_tool_call" and item.get("server") == "cua-driver":
                output["tool_calls"].append({"tool": item["tool"], "status": item["status"]})
    return turn_completed, error


def read_result(path, tool_calls):
    result = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(result, dict)
        or set(result) != {"status", "summary", "evidence", "artifacts", "required_input"}
        or result["status"] not in WORKER_STATUSES
        or not nonempty(result["summary"])
        or not strings(result["evidence"])
        or not strings(result["artifacts"])
        or (result["required_input"] is not None and not nonempty(result["required_input"]))
    ):
        raise ValueError("Codex's final response does not match the worker result schema")
    if result["status"] in ("completed", "partial"):
        if not result["evidence"]:
            raise ValueError("Codex did not report a UI observation")
        if not any(call["status"] == "completed" for call in tool_calls):
            raise ValueError("The run has no completed Cua Driver call")
    return result


def delegate(task, cwd, driver_name, timeout, output):
    codex = shutil.which("codex")
    driver = shutil.which(driver_name)
    if not codex:
        raise ValueError("Codex CLI was not found on PATH")
    if not driver:
        raise ValueError("Cua Driver was not found. Install it or pass --driver")
    prompt = (REFERENCES / "worker-prompt.md").read_text(encoding="utf-8").rstrip()
    prompt += "\n\n" + json.dumps(task, ensure_ascii=False)
    with TemporaryDirectory(prefix="codex-cua-") as directory:
        result_path = Path(directory) / "result.json"
        command = [
            str(Path(codex).absolute()), "-a", "never", "exec",
            "--model", "gpt-6.1-terra",
            "-c", 'model_reasoning_effort="medium"',
            "--ephemeral", "--json", "--skip-git-repo-check", "--sandbox", "danger-full-access",
            "-C", str(cwd),
            "-c", f"mcp_servers.cua-driver.command={json.dumps(str(Path(driver).absolute()), ensure_ascii=False)}",
            "-c", 'mcp_servers.cua-driver.args=["mcp"]',
            "-c", "mcp_servers.cua-driver.enabled=true",
            "-c", "mcp_servers.cua-driver.required=true",
            "-c", 'mcp_servers.cua-driver.default_tools_approval_mode="approve"',
            "--output-schema", str(RESULT_SCHEMA),
            "--output-last-message", str(result_path),
            "-",
        ]
        with (Path(directory) / "events.jsonl").open("w+", encoding="utf-8") as log:
            with subprocess.Popen(
                command, stdin=subprocess.PIPE, stdout=log, text=True,
                encoding="utf-8", cwd=cwd, start_new_session=True,
            ) as process:
                try:
                    process.communicate(prompt, timeout=timeout)
                except (subprocess.TimeoutExpired, KeyboardInterrupt):
                    stop_process(process)
                    log.seek(0)
                    with suppress(ValueError, KeyError, TypeError, AttributeError):
                        read_events(log, output)
                    raise
            log.seek(0)
            completed, error = read_events(log, output)
        if process.returncode or not completed:
            raise ValueError(error or f"Codex did not complete the turn (exit {process.returncode})")
        if not result_path.is_file():
            raise ValueError("Codex did not write a final response")
        output.update(read_result(result_path, output["tool_calls"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cwd", type=Path, default=Path.cwd(), help="local workspace")
    parser.add_argument("--timeout", type=int, default=180, help="execution deadline in seconds")
    parser.add_argument("--driver", default="cua-driver", help="Cua Driver executable")
    args = parser.parse_args()
    output = {
        "status": "error", "summary": "", "evidence": [], "artifacts": [],
        "required_input": None, "tool_calls": [], "thread_id": None,
    }
    exit_code = 2
    try:
        task = read_task()
        if args.timeout < 1 or not args.cwd.is_dir():
            raise ValueError("Provide an existing --cwd directory and a positive --timeout")
    except ValueError as error:
        output.update(status="invalid_request", summary=str(error))
    else:
        try:
            delegate(task, args.cwd.resolve(), args.driver, args.timeout, output)
            exit_code = 0 if output["status"] == "completed" else 1
        except subprocess.TimeoutExpired:
            output.update(status="timeout", summary="Codex timed out. Check the UI before retrying.")
        except KeyboardInterrupt:
            output.update(status="cancelled", summary="Codex was interrupted. Check the UI before retrying.")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            output.update(summary=str(error))
    print(json.dumps(output, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
