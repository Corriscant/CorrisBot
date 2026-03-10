#!/usr/bin/env python3
import argparse
import json
import os
import shutil
import subprocess
import sys


def resolve_codex_command() -> str:
    candidates = ["codex"]
    if os.name == "nt":
        candidates = ["codex.cmd", "codex.exe", "codex.bat", "codex"]

    for candidate in candidates:
        resolved = shutil.which(candidate)
        if resolved:
            return resolved

    return "codex"


def build_command(args: argparse.Namespace) -> list[str]:
    cmd = [resolve_codex_command(), "exec"]
    if args.resume_last or args.session_id:
        cmd.append("resume")
        if args.resume_last:
            cmd.append("--last")
        elif args.session_id:
            cmd.append(args.session_id)

    cmd.append("--json")

    if args.ephemeral:
        cmd.append("--ephemeral")
    if args.skip_git_repo_check:
        cmd.append("--skip-git-repo-check")
    if args.model:
        cmd.extend(["--model", args.model])
    if args.cwd:
        cmd.extend(["--cd", args.cwd])

    cmd.append(args.prompt)
    return cmd


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Codex exec JSONL and emit the final usage as one JSON object."
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        default="Reply with exactly: ok",
        help="Prompt to send to Codex.",
    )
    parser.add_argument(
        "--resume-last",
        action="store_true",
        help="Use `codex exec resume --last`.",
    )
    parser.add_argument(
        "--session-id",
        help="Resume a specific session id instead of using --resume-last.",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        help="Optional input token threshold for watcher logic.",
    )
    parser.add_argument(
        "--cwd",
        help="Working directory for `codex --cd`.",
    )
    parser.add_argument(
        "--model",
        help="Optional model override.",
    )
    parser.add_argument(
        "--ephemeral",
        action="store_true",
        help="Pass --ephemeral to Codex exec.",
    )
    parser.add_argument(
        "--skip-git-repo-check",
        action="store_true",
        help="Pass --skip-git-repo-check to Codex exec.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Forward non-JSON lines to stderr for debugging.",
    )
    args = parser.parse_args()

    if args.resume_last and args.session_id:
        parser.error("use either --resume-last or --session-id")

    cmd = build_command(args)
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        cwd=args.cwd or None,
    )

    thread_id = None
    usage = None

    assert proc.stdout is not None
    for raw_line in proc.stdout:
        line = raw_line.strip()
        if not line:
            continue

        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            if args.verbose:
                print(line, file=sys.stderr)
            continue

        event_type = event.get("type")
        if event_type == "thread.started":
            thread_id = event.get("thread_id")
        elif event_type == "turn.completed":
            usage = event.get("usage")

    return_code = proc.wait()

    if return_code != 0:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"codex exited with code {return_code}",
                    "command": cmd,
                }
            )
        )
        return 1

    if not usage:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "no turn.completed event received",
                    "thread_id": thread_id,
                    "command": cmd,
                }
            )
        )
        return 1

    result = {
        "ok": True,
        "thread_id": thread_id,
        "usage": usage,
        "command": cmd,
    }

    crossed = False
    if args.threshold is not None:
        input_tokens = usage.get("input_tokens")
        if isinstance(input_tokens, int):
            crossed = input_tokens >= args.threshold
            result["threshold"] = {
                "value": args.threshold,
                "remaining": args.threshold - input_tokens,
                "crossed": crossed,
            }
        else:
            result["threshold"] = {
                "value": args.threshold,
                "remaining": None,
                "crossed": False,
            }

    print(json.dumps(result))
    return 2 if crossed else 0


if __name__ == "__main__":
    raise SystemExit(main())
