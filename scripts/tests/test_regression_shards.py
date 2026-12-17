"""Exhaustive selection and required-check contract for parallel regression CI."""
import importlib.util
import os
import tempfile
from unittest.mock import patch
import textwrap
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "run_regressions", ROOT / "scripts/verification/run_regressions.py"
)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class RegressionShardTests(unittest.TestCase):
    def test_partition_is_exhaustive_disjoint_and_keeps_order(self):
        tests = [unittest.FunctionTestCase(lambda: None, description=str(i)) for i in range(12)]
        # Give deterministic distinct test IDs, as in unittest discovery.
        for i, case in enumerate(tests):
            case.id = lambda i=i: f"test_{i:02}"
        selected = [runner.partition(tests, i, 3) for i in range(3)]
        self.assertEqual(sorted(t.id() for shard in selected for t in shard),
                         sorted(t.id() for t in tests))
        self.assertTrue(all(shard == [t for t in tests if t in shard] for shard in selected))
        self.assertEqual([len(s) for s in selected], [4, 4, 4])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            runner.partition([tests[0], tests[0]], 0, 3)
        with self.assertRaisesRegex(ValueError, "empty"):
            runner.partition(tests[:1], 1, 3)
        with self.assertRaisesRegex(ValueError, "index"):
            runner.partition(tests, 3, 3)

    def test_each_costly_fixture_runs_once_and_all_cases_still_run(self):
        tests = []
        for name in (*runner.SHARED_FIXTURES, "test_other.Cases"):
            for i in range(8):
                case = unittest.FunctionTestCase(lambda: None)
                case.id = lambda n=name, j=i: f"{n}.test_{j}"
                tests.append(case)
        for name in (*runner.PROBE_WEIGHTS, "test_future_probe"):
            case = unittest.FunctionTestCase(lambda: None)
            case.id = lambda n=name: f"{runner.PROBE_CLASS}.{n}"
            tests.append(case)
        groups = [runner.partition(tests, i, 4) for i in range(4)]
        self.assertTrue(all(any(case.id().startswith(runner.PROBE_CLASS + ".") for case in group)
                            for group in groups))
        # Unrelated additions must not move expensive probes to the same worker.
        ids = [case.id() for case in tests]
        self.assertEqual(dict(runner.probe_workers(ids, 4)),
                         dict(runner.probe_workers(["a.b.c", *reversed(ids)], 4)))
        self.assertCountEqual([case.id() for group in groups for case in group],
                              [case.id() for case in tests])
        for name in runner.SHARED_FIXTURES:
            self.assertEqual(sum(any(case.id().startswith(name + ".") for case in group)
                                 for group in groups), 1)
        self.assertTrue(all(any(case.id().startswith("test_other.") for case in group)
                            for group in groups))

    @unittest.skipUnless(os.name == "posix", "Ubuntu workflow")
    def test_two_jobs_cover_every_shard_and_propagate_failures(self):
        from scripts.verification import run_ci_workers as ci

        self.assertEqual(sorted(i for group in ci.SHARDS.values() for i in group), list(range(4)))
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        with patch.object(ci, "regress") as regress:
            with self.assertRaises(ValueError):
                ci.run("core", "true", "wrong")
            regress.assert_not_called()
            for lane, indices in ci.SHARDS.items():
                for failed in indices:
                    def simulate(index, sha):
                        self.assertEqual(sha, head)
                        if index == failed:
                            raise RuntimeError("failed worker")
                    regress.side_effect = simulate
                    with self.assertRaisesRegex(RuntimeError, "failed worker"):
                        ci.run(lane, "true", head)
                regress.side_effect = None
                with self.assertRaises(subprocess.CalledProcessError):
                    ci.run(lane, "false\ntrue", head)

    @unittest.skipUnless(os.name == "posix", "Ubuntu workflow")
    def test_workflow_commands_require_gates_and_preserve_advisory_status(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertNotIn("--inventory", workflow)
        self.assertIn("needs: [verify, verify-national]", workflow)
        script = textwrap.dedent(workflow.split("core <<'CHECKS'\n")[1].split("\n          CHECKS")[0])
        with tempfile.TemporaryDirectory() as temp:
            def run(event, transition, fail=""):
                stub = r"""
                git() { echo base; }
                lake() { return 0; }
                python3() {
                    echo "$@" >> "$RUNNER_TEMP/commands"
                    if [[ -n "$FAIL" && "$*" == *"$FAIL"* ]]; then return 1; fi
                    return 0
                }
                """
                log = Path(temp) / "commands"
                log.write_text("")
                result = subprocess.run(["bash", "-eo", "pipefail", "-c", stub + script],
                    env={**os.environ, "GITHUB_EVENT_NAME": event, "TRANSITION": transition,
                         "FAIL": fail, "RUNNER_TEMP": temp, "GITHUB_STEP_SUMMARY": os.devnull},
                    capture_output=True, text=True)
                return result.returncode, log.read_text()

            for transition, gates in (("true", ["--deferrals-base"]),
                                      ("false", ["--required-base", "--require-complete-base"])):
                status, commands = run("pull_request", transition)
                self.assertEqual(status, 0)
                for flag in ["--stage core-proofs", "--base", *gates]:
                    self.assertIn(flag, commands)
                    self.assertNotEqual(run("pull_request", transition, flag)[0], 0)
                for flag in ("--report", "--check"):
                    self.assertIn(flag, commands)
                    self.assertEqual(run("pull_request", transition, flag)[0], 0)
            self.assertNotEqual(run("pull_request", "")[0], 0)
            self.assertNotEqual(run("workflow_dispatch", "", "--base")[0], 0)
            self.assertEqual(run("push", ""), (0, "scripts/verify_all.py --stage core-proofs\n"))


if __name__ == "__main__":
    unittest.main()
