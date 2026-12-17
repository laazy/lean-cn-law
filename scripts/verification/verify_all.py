#!/usr/bin/env python3
"""Run the full local verification suite or one stage of CI."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
STAGES = {
    "topic": (
        ("sync_registry.py", "--check-topic"),
        ("build_defect_ledger.py", "--check-topic"),
    ),
    "regenerate": (
        ("build_skeleton.py",),
        ("build_site.py", "--exclude-phase3"),
    ),
    "checks": (
        ("build_site.py", "--check-topic", "--check-links"),
        ("check_time_period_hygiene.py", "--check-topic"),
        ("search_boundaries.py", "--check"),
        ("sync_contributors.py", "--check"),
    ),
    "departments": (("check_department_builds.py",),),
    "core": (("verify.py",),),
    "core-proofs": (("verify.py", "--external-regressions"),),
    "national": (("verify_national.py",),),
    "norm-verify": (("verify_norm_verify_audit.py",),),
}
# Locally, the topic site check and verify.py check generated files on disk.
LOCAL_STAGES = ("topic", "checks", "departments", "core", "national", "norm-verify")


def resolve_commit(ref: str) -> str:
    return subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
        cwd=ROOT, text=True,
    ).strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, help="run only this stage")
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument("--base", help="compare against this local Git commit or ref")
    baseline.add_argument("--no-base", action="store_true", help="check main without a comparison base")
    baseline.add_argument("--ci", action="store_true", help="use the GitHub Actions checkout and event")
    args = parser.parse_args(argv)

    stages = (args.stage,) if args.stage else LOCAL_STAGES
    commands = [command for stage in stages for command in STAGES[stage]]
    base = None
    if any("--check-topic" in command for command in commands):
        ref = args.base
        try:
            if args.ci:
                event = os.environ.get("GITHUB_EVENT_NAME")
                if event == "pull_request":
                    # The event base can differ from the checked-out merge commit's first parent.
                    resolve_commit("HEAD^2")
                    ref = "HEAD^1"
                elif event == "workflow_dispatch":
                    # The wall bot dispatches CI on its single commit on top of main.
                    ref = "HEAD^1"
                elif event != "push":
                    parser.error("--ci requires a pull_request, workflow_dispatch or push event")
            elif ref is None and not args.no_base:
                parser.error("specify --base for a topic branch or --no-base for main")
            if ref is not None:
                base = resolve_commit(ref)
        except (OSError, subprocess.CalledProcessError):
            parser.error("cannot resolve the comparison base or the PR merge parents")

    def execute(spec):
        script, *options = spec
        if base and "--check-topic" in options:
            options.extend(("--base", base))
        command = [sys.executable, f"scripts/{script}", *options]
        print("+", *command, flush=True)
        status = subprocess.run(command, cwd=ROOT).returncode
        return status if status >= 0 else 128 - status

    # These two stages only read the checkout and generate in private
    # directories. Preserve the barriers around regeneration and builds.
    if args.ci and args.stage in ("topic", "checks"):
        with ThreadPoolExecutor(max_workers=len(commands)) as pool:
            statuses = list(pool.map(execute, commands))
        return next((code for code in statuses if code), 0)
    for spec in commands:
        status = execute(spec)
        if status:
            return status
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
