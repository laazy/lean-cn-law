"""Exhaustive selection and required-check contract for parallel regression CI."""
import importlib.util
import os
import shutil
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

    def test_required_aggregate_never_accepts_non_success(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        aggregate = workflow.split("\n  verify:\n", 1)[1].split("\n  verify-national:\n", 1)[0]
        self.assertIn("needs: [scope, verify-core, verify-regressions, verify-advisory]", aggregate)
        self.assertIn("if: always()", aggregate)
        self.assertIn("SCOPE: ${{ needs.scope.result }}", aggregate)
        self.assertIn("DOCS_ONLY: ${{ needs.scope.outputs.docs_only }}", aggregate)
        self.assertIn("CORE: ${{ needs.verify-core.result }}", aggregate)
        self.assertIn("REGRESSIONS: ${{ needs.verify-regressions.result }}", aggregate)
        self.assertIn("ADVISORY: ${{ needs.verify-advisory.result }}", aggregate)
        self.assertIn("EVENT: ${{ github.event_name }}", aggregate)
        gate = "\n".join(line.strip() for line in aggregate.split("run: |", 1)[1].splitlines())
        self.assertIn('pull_request) test "$ADVISORY" = success ;;', gate)
        self.assertIn('push|workflow_dispatch) test "$ADVISORY" = skipped ;;', gate)
        self.assertIn("needs: [verify, verify-national]", workflow)
        self.assertIn("SHARD: ${{ strategy.job-index }}", workflow)
        self.assertIn("SHARD_COUNT: ${{ strategy.job-total }}", workflow)
        self.assertIn('--index "$SHARD" --count "$SHARD_COUNT"', workflow)
        advisory = workflow.split("\n  verify-advisory:\n", 1)[1].split("\n  verify:\n", 1)[0]
        self.assertIn("if: github.event_name == 'pull_request'", advisory)
        self.assertEqual(advisory.count("continue-on-error: true"), 1)
        self.assertNotIn("--inventory", workflow)
        self.assertIn("check_semantics_conformance.py --base", workflow)
        for flag in ("--required-base", "--require-complete-base", "--deferrals-base"):
            self.assertIn("build_norm_verify.py " + flag, advisory)
        self.assertIn("build_norm_verify.py --check", advisory)
        self.assertIn("lake build CnLaw.Generated.NormVerify CnLawNormVerify", advisory)
        shell = shutil.which("sh")
        if not shell:
            return  # CI is POSIX; retain the structural assertions on native Windows.
        def passes(event, core, regressions, advisory_result, *, docs="false", scope="success"):
            result = subprocess.run([shell, "-ec", gate], stdout=subprocess.DEVNULL,
                env={**os.environ, "SCOPE": scope, "DOCS_ONLY": docs, "CORE": core, "REGRESSIONS": regressions,
                     "ADVISORY": advisory_result, "EVENT": event}, check=False)
            return result.returncode == 0

        statuses = ("success", "failure", "cancelled", "skipped")
        for event in ("pull_request", "push", "workflow_dispatch"):
            for core in statuses:
                for regressions in statuses:
                    for advisory_result in statuses:
                        expected_advisory = "success" if event == "pull_request" else "skipped"
                        self.assertEqual(passes(event, core, regressions, advisory_result),
                            core == regressions == "success" and advisory_result == expected_advisory)
                        self.assertEqual(passes(event, core, regressions, advisory_result, docs="true"),
                            event == "pull_request" and core == "success" and regressions == advisory_result == "skipped")
        for scope in ("failure", "cancelled", "skipped"):
            self.assertFalse(passes("pull_request", "success", "success", "success", scope=scope))
            self.assertFalse(passes("pull_request", "success", "skipped", "skipped", docs="true", scope=scope))


if __name__ == "__main__":
    unittest.main()
