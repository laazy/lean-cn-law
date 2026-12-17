"""Regression tests for the shared local and CI verification commands."""

import contextlib
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import verify_all  # noqa: E402


class VerifyAllTests(unittest.TestCase):
    def setUp(self) -> None:
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.run = stack.enter_context(patch.object(verify_all.subprocess, "run"))
        self.run.return_value.returncode = 0
        self.git = stack.enter_context(patch.object(verify_all.subprocess, "check_output"))

    def commands(self) -> list[tuple[str, ...]]:
        for invocation in self.run.call_args_list:
            self.assertEqual(invocation.args[0][0], sys.executable)
            self.assertEqual(invocation.kwargs["cwd"], verify_all.ROOT)
        return [tuple(invocation.args[0][1:]) for invocation in self.run.call_args_list]

    def test_local_matches_ci_verification_stages(self) -> None:
        self.assertEqual(verify_all.main(["--no-base"]), 0)
        local = self.commands()
        self.assertEqual(local, [
            ("scripts/sync_registry.py", "--check-topic"),
            ("scripts/build_defect_ledger.py", "--check-topic"),
            ("scripts/build_site.py", "--check-topic", "--check-links"),
            ("scripts/check_time_period_hygiene.py", "--check-topic"),
            ("scripts/search_boundaries.py", "--check"),
            ("scripts/sync_contributors.py", "--check"),
            ("scripts/check_department_builds.py",),
            ("scripts/verify.py",),
            ("scripts/verify_national.py",),
            ("scripts/verify_norm_verify_audit.py",),
        ])
        self.run.reset_mock()
        workflow = (verify_all.ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        from verification import run_ci_workers
        # Record the actual commands delegated to the core worker. They
        # must expand to the same checks as their local counterparts.
        run_ci_workers.check_repository()
        delegated = self.commands()
        for light in (True, False):
            self.run.reset_mock()
            with patch.dict(os.environ, GITHUB_EVENT_NAME="push"):
                for step in workflow.split("      - name:"):
                    if "steps.changes.outputs.docs_only == 'true'" in step and not light:
                        continue
                    if "steps.changes.outputs.docs_only != 'true'" in step and light:
                        continue
                    if "run_ci_workers.py core " in step:
                        for script, *args in delegated:
                            self.assertEqual(script, "scripts/verify_all.py")
                            self.assertEqual(verify_all.main(args), 0)
                    for line in step.splitlines():
                        _, found, args = line.partition("python3 scripts/verify_all.py ")
                        if found:
                            self.assertEqual(verify_all.main(args.split()), 0)
            generated = [
                ("scripts/build_skeleton.py",),
                ("scripts/build_site.py", "--exclude-phase3"),
            ]
            observed = self.commands()
            if light:
                self.assertCountEqual(observed[:2], local[:2])
                self.assertEqual(observed[2:4], generated)
                self.assertCountEqual(observed[4:], local[2:6])
            else:
                self.assertEqual(observed[:2], generated)
                self.assertCountEqual(observed[2:4], local[:2])
                self.assertCountEqual(observed[4:8], local[2:6])
                self.assertEqual(observed[8:], local[6:-3] + [
                    ("scripts/verify.py", "--external-regressions"),
                    ("scripts/verify_national.py",),
                    ("scripts/verify_norm_verify_audit.py",),
                ])
        self.git.assert_not_called()

    def test_local_base_is_explicit_and_forwarded_only_to_topic_checks(self) -> None:
        self.git.return_value = "a" * 40 + "\n"
        self.assertEqual(verify_all.main(["--base", "origin/main"]), 0)
        self.git.assert_called_once_with(
            ["git", "rev-parse", "--verify", "--end-of-options", "origin/main^{commit}"],
            cwd=verify_all.ROOT, text=True,
        )
        self.assertEqual([cmd[0] for cmd in self.commands() if "--base" in cmd],
                         ["scripts/sync_registry.py", "scripts/build_defect_ledger.py",
                          "scripts/build_site.py", "scripts/check_time_period_hygiene.py"])
        for cmd in self.commands():
            if "--check-topic" in cmd:
                self.assertEqual(cmd[-2:], ("--base", "a" * 40))
        self.run.reset_mock()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as missing:
            verify_all.main([])
        self.assertEqual(missing.exception.code, 2)
        self.run.assert_not_called()

    def test_pr_stages_use_the_actual_merge_first_parent(self) -> None:
        self.git.side_effect = ["b" * 40 + "\n", "a" * 40 + "\n"] * 2
        with patch.dict(os.environ, GITHUB_EVENT_NAME="pull_request"):
            for stage in ("topic", "checks"):
                self.assertEqual(verify_all.main(["--stage", stage, "--ci"]), 0)
        self.assertEqual(self.git.call_args_list, [
            call(["git", "rev-parse", "--verify", "--end-of-options", f"HEAD^{n}^{{commit}}"],
                 cwd=verify_all.ROOT, text=True)
            for n in (2, 1, 2, 1)
        ])
        self.assertCountEqual(self.commands()[:2], [
            ("scripts/sync_registry.py", "--check-topic", "--base", "a" * 40),
            ("scripts/build_defect_ledger.py", "--check-topic", "--base", "a" * 40),
        ])
        self.assertCountEqual(self.commands()[2:], [
            ("scripts/build_site.py", "--check-topic", "--check-links", "--base", "a" * 40),
            ("scripts/check_time_period_hygiene.py", "--check-topic", "--base", "a" * 40),
            ("scripts/search_boundaries.py", "--check"),
            ("scripts/sync_contributors.py", "--check"),
        ])

    def test_parallel_ci_checks_require_every_result(self):
        with patch.dict(os.environ, GITHUB_EVENT_NAME="push"):
            for stage in ("topic", "checks"):
                commands = verify_all.STAGES[stage]
                for failed, *_ in commands:
                    self.run.reset_mock()
                    def run(cmd, cwd):
                        return subprocess.CompletedProcess(cmd, 7 if cmd[1] == f"scripts/{failed}" else 0)
                    self.run.side_effect = run
                    self.assertEqual(verify_all.main(["--ci", "--stage", stage]), 7)
                    self.assertEqual(self.run.call_count, len(commands))

    def test_dispatched_wall_check_uses_single_parent(self) -> None:
        self.git.return_value = "c" * 40 + "\n"
        with patch.dict(os.environ, GITHUB_EVENT_NAME="workflow_dispatch"):
            self.assertEqual(verify_all.main(["--stage", "topic", "--ci"]), 0)
        self.git.assert_called_once_with(
            ["git", "rev-parse", "--verify", "--end-of-options", "HEAD^1^{commit}"],
            cwd=verify_all.ROOT, text=True,
        )
        for cmd in self.commands():
            self.assertEqual(cmd[2:], ("--base", "c" * 40))

    def test_pr_without_merge_checkout_fails_before_checks(self) -> None:
        self.git.side_effect = subprocess.CalledProcessError(128, "git")
        with patch.dict(os.environ, GITHUB_EVENT_NAME="pull_request"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as invalid:
                verify_all.main(["--stage", "topic", "--ci"])
        self.assertEqual(invalid.exception.code, 2)
        self.run.assert_not_called()

    def test_child_failure_is_returned_and_stops_later_commands(self) -> None:
        self.run.side_effect = [subprocess.CompletedProcess([], 0), subprocess.CompletedProcess([], 7)]
        self.assertEqual(verify_all.main(["--no-base"]), 7)
        self.assertEqual(self.commands(), [
            ("scripts/sync_registry.py", "--check-topic"),
            ("scripts/build_defect_ledger.py", "--check-topic"),
        ])
