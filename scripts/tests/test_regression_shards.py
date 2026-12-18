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

    def test_unrelated_insertions_and_deletions_cannot_shift_other_classes(self):
        def case(tid):
            test = unittest.FunctionTestCase(lambda: None)
            test.id = lambda: tid
            return test

        def owners(tests):
            return {test.id(): i for i in range(4) for test in runner.partition(tests, i, 4)}

        suite = [case(f"test_module.{cls}.test_{i:02}") for cls in ("A", "B") for i in range(14)]
        first = owners(suite)
        deadline = "test_creditor_revocation_deadline.CreditorRevocationDeadlineTests"
        probe = case(f"{deadline}.test_one_year_deadline_and_following_day")
        with_deadline = owners([probe, *suite])
        self.assertIn(with_deadline.pop(probe.id()), (0, 2))
        self.assertEqual(with_deadline, first)
        for fixture, expected in (
            ("test_outdated_reference_scan.RealCorpusOutdatedReferenceTests", 2),
            ("test_review_proof_bindings.IntegrationTests", 1),
            ("test_normverify_fast.NormVerifyFastLeanIntegrationTest", 1),
            ("test_lean_inventory.NativeTheoremInventoryTests", 3),
            ("test_theorem_map.BuildTests", 2),
        ):
            group = [case(f"{fixture}.test_{i}") for i in range(8)]
            assigned = owners(suite + group)
            self.assertEqual({assigned[test.id()] for test in group}, {expected})
            self.assertEqual({k: assigned[k] for k in first}, first)
        inserted = owners([case("test_before.C.test_1"), *reversed(suite)])
        self.assertEqual({key: inserted[key] for key in first}, first)
        removed = owners(suite[1:])
        for key in first:
            if ".B." in key:
                self.assertEqual(removed[key], first[key])
        self.assertEqual(set(first.values()), set(range(4)))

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

    def test_worker_groups_always_cover_every_case_once(self):
        from scripts.verification import run_ci_workers as ci

        for cpus, gb, count in ((4, 16, 3), (16, 3, 3), (8, 16, 4)):
            early = ci.worker_groups(cpus, gb * 1024**3, offline=True)
            self.assertEqual(early, (("corpus",),))
            groups = early + ci.worker_groups(cpus, gb * 1024**3)
            self.assertEqual(len(groups), count)
            self.assertCountEqual([name for group in groups for name in group],
                                  ["probes", "replays", "corpus", "other"])
            for name, identifier in (("probes", runner.PROBE_CLASS), ("probes", "test_repo_infra.T"),
                                     ("probes", "test_legal_model_builders.LegalModelBuildersLeanVerificationTest"),
                                     ("replays", "test_semantic_counterexample_agent.T"),
                                     ("corpus", "test_review_followup.T"),
                                     ("corpus", "test_national_z3_summary.T"),
                                     ("corpus", "test_citation_candidates.CitationCandidatesTest"),
                                     ("other", "test_lean_inventory.NativeTheoremInventoryTests"),
                                     ("other", "test_evaluate_elements.ElementTests"),
                                     ("corpus", "test_sweep_sources.T"), ("other", "test_future_cases.T")):
                case = unittest.FunctionTestCase(lambda: None)
                case.id = lambda: f"{identifier}.test_case"
                self.assertEqual(runner.case_group(case), name)
                self.assertEqual(sum(name in group for group in groups), 1)

    def test_shallow_seed_has_private_objects_and_falls_back_on_loose_commits(self):
        from scripts.verification import run_ci_workers as ci

        def git(root, *args):
            return subprocess.check_output(
                ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.org",
                 "-c", "commit.gpgSign=false", *args], cwd=root, text=True).strip()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            upstream = root / "upstream"
            git(root, "init", "-q", str(upstream))
            for i in range(3):
                (upstream / "file").write_text(str(i), encoding="utf-8")
                git(upstream, "add", "file")
                git(upstream, "commit", "-qm", "fixture")
            source = root / "shallow"
            git(root, "clone", "--quiet", "--no-local", "--depth=2", str(upstream), str(source))
            git(source, "config", "fixture.private", "local-only")
            for mode in ("packed", "loose"):
                if mode == "loose":
                    (source / "file").write_text("new", encoding="utf-8")
                    git(source, "commit", "-qam", "new file")
                target = root / mode
                with patch.object(ci.subprocess, "run", wraps=subprocess.run) as run:
                    ci.checkout(source, target, git(source, "rev-parse", "HEAD"))
                    fetched = any("fetch" in call.args[0] for call in run.call_args_list)
                    self.assertEqual(fetched, mode == "loose")
                for rev in ("HEAD", "HEAD^1"):
                    self.assertEqual(git(target, "rev-parse", rev), git(source, "rev-parse", rev))
                self.assertEqual(git(target, "ls-files", "-s"), git(source, "ls-files", "-s"))
                self.assertFalse(git(target, "remote"))
                self.assertNotIn("local-only", git(target, "config", "--local", "--list"))
                self.assertFalse((target / ".git/objects/info/alternates").exists())
                if mode == "packed":
                    for pack in (source / ".git/objects/pack").glob("*.pack"):
                        self.assertFalse(pack.samefile(target / pack.relative_to(source)))
                    git(target, "fsck", "--connectivity-only", "--no-progress")

    def test_seed_copies_build_inputs_without_enabling_optional_root_tests(self):
        from scripts.verification import run_ci_workers as ci
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            seed = root / "seed"
            module = Path(".lake/build/lib/lean/CnLaw/Kernel/Basic.olean")
            (root / module).parent.mkdir(parents=True)
            (root / module).write_bytes(b"cache")
            (root / module.with_name("Deleted.olean")).write_bytes(b"stale")
            (seed / "CnLaw/Kernel").mkdir(parents=True)
            (seed / "CnLaw/Kernel/Basic.lean").touch()
            national = Path(".lake/build/lib/lean/CnLawNational.olean")
            (root / national).write_bytes(b"national")
            submodule = Path("CnLawNational/N/Constitution/S001/Part001")
            source = (seed / submodule).with_suffix(".lean")
            source.parent.mkdir(parents=True)
            source.touch()
            trace = (Path(".lake/build/ir") / submodule).with_suffix(".c.hash")
            (root / trace).parent.mkdir(parents=True)
            (root / trace).write_bytes(b"trace")
            bridge_dep = Path("CnLaw/Semantics/CivilCommercial/GeneralProvisions/CivilTimeLimits")
            (seed / bridge_dep).parent.mkdir(parents=True)
            (seed / bridge_dep).with_suffix(".lean").touch()
            olean = (Path(".lake/build/lib/lean") / bridge_dep).with_suffix(".olean")
            (root / olean).parent.mkdir(parents=True)
            (root / olean).write_bytes(b"deadline")
            ci.seed_lake(root, seed)
            self.assertEqual((seed / olean).read_bytes(), b"deadline")
            self.assertFalse((seed / national).exists())
            self.assertEqual((seed / trace).read_bytes(), b"trace")
            self.assertFalse((seed / module.with_name("Deleted.olean")).exists())
            self.assertEqual((seed / module).read_bytes(), b"cache")
            (seed / module).write_bytes(b"recompiled")
            self.assertEqual((root / module).read_bytes(), b"cache")

    @unittest.skipUnless(os.name == "posix", "Ubuntu workflow")
    def test_two_jobs_cover_every_shard_and_propagate_failures(self):
        from scripts.verification import run_ci_workers as ci

        self.assertEqual(sorted(i for group in ci.SHARDS.values() for i in group), list(range(4)))
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        groups = ci.worker_groups(8, 16 * 1024**3)
        with patch.object(ci, "worker_groups", return_value=groups), \
                patch.object(ci, "regress") as regress, patch.object(ci, "checkout"), \
                patch.object(ci, "prepare_regressions") as prepare, \
                patch.object(ci, "seed_lake"), patch.object(ci, "parallel_gates", return_value=False):
            with self.assertRaises(ValueError):
                ci.run("core", "true", "wrong")
            regress.assert_not_called()
            with patch.object(ci, "worker_groups", return_value=(("corpus",),)):
                for lane, indices in ci.SHARDS.items():
                    regress.reset_mock()
                    regress.side_effect = RuntimeError("offline failed")
                    with self.assertRaisesRegex(RuntimeError, "offline failed"):
                        ci.run(lane, "", head, offline=True)
                    self.assertCountEqual([c.args[:2] for c in regress.call_args_list],
                                          [(i, ("corpus",)) for i in indices])
                regress.side_effect = None
            prepare.assert_not_called()
            prepare.side_effect = RuntimeError("invalid fixture dependency")
            with self.assertRaisesRegex(RuntimeError, "invalid fixture dependency"):
                ci.run("national", "true", head)
            prepare.side_effect = None
            for lane, indices in ci.SHARDS.items():
                expected = [(i, group) for i in indices for group in groups]
                for failed in expected:
                    regress.reset_mock()
                    def simulate(index, group, seed):
                        if (index, group) == failed:
                            raise RuntimeError("failed worker")
                    regress.side_effect = simulate
                    with self.assertRaisesRegex(RuntimeError, "failed worker"):
                        ci.run(lane, "true", head)
                    self.assertCountEqual([call.args[:2] for call in regress.call_args_list], expected)
                regress.side_effect = None
                with self.assertRaises(subprocess.CalledProcessError):
                    ci.run(lane, "false\ntrue", head)

    def test_only_a_warm_core_pr_can_share_the_build(self):
        from scripts.verification import run_ci_workers as ci

        with tempfile.TemporaryDirectory() as tmp, patch.object(ci, "ROOT", Path(tmp)), \
                patch.dict(os.environ, GITHUB_EVENT_NAME="pull_request"), \
                patch.object(ci.shutil, "which", return_value="/usr/bin/flock") as which, \
                patch.object(ci.subprocess, "run") as run:
            self.assertFalse(ci.parallel_gates("core"))
            run.assert_not_called()
            artifact = Path(tmp) / ".lake/build/lib/lean/CnLaw.olean"
            artifact.parent.mkdir(parents=True)
            artifact.touch()
            run.return_value.returncode = 3
            self.assertFalse(ci.parallel_gates("core"))
            self.assertIn("--no-build", run.call_args.args[0])
            run.return_value.returncode = 0
            self.assertTrue(ci.parallel_gates("core"))
            self.assertFalse(ci.parallel_gates("national"))
            with patch.dict(os.environ, GITHUB_EVENT_NAME="push"):
                self.assertFalse(ci.parallel_gates("core"))
            which.return_value = None
            self.assertFalse(ci.parallel_gates("core"))

    @unittest.skipUnless(sys.platform == "linux", "The shared PR build uses Linux flock")
    def test_shared_lake_checks_before_writing_and_propagates_failures(self):
        import fcntl
        import select
        import shutil
        from scripts.verification import run_ci_workers as ci, verify

        if not shutil.which("flock"):
            self.skipTest("flock is unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            launcher = Path(tmp) / "bin"
            launcher.mkdir()
            lake = Path(tmp) / "lake"
            lake.write_text("""#!/bin/bash
set -eu
echo "$@" >> "$TRACE"
if [[ $1 == --no-build && $4 == build ]]; then
    echo "checking ${*:5}"
    if [[ -p $READY ]]; then echo ready > "$READY"; fi
    exit "$PROBE"
fi
if flock -xn "$LOCK" true; then exit 90; fi
if [[ $1 == env || $1 == --no-build ]]; then
    flock -sn "$LOCK" true || exit 91
elif flock -sn "$LOCK" true; then
    exit 92
fi
echo "$@"
exit "$STATUS"
""")
            lake.chmod(0o700)
            lock, ready, trace = launcher / "lake.lock", Path(tmp) / "ready", Path(tmp) / "trace"
            with patch.dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"]):
                self.assertEqual(ci.primary_env(launcher, False)["PATH"], os.environ["PATH"])
                env = ci.primary_env(launcher, True)
                self.assertEqual(shutil.which("lake"), str(lake))
            env.update(PROBE="0", STATUS="0", LOCK=str(lock), READY=str(ready), TRACE=str(trace))
            with patch.dict(os.environ, env):
                self.assertEqual(shutil.which("lake"), str(launcher / "lake"))
                output = subprocess.check_output(verify.lean_cmd("lake env lean --stdin"), text=True, timeout=15)
                self.assertEqual(output, "env lean --stdin\n")
                with lock.open("r") as reader:
                    fcntl.flock(reader, fcntl.LOCK_SH)
                    cmd = ["lake", "build", "A", "B"]
                    probe = subprocess.check_output(cmd, text=True, timeout=15)
                    self.assertEqual(probe, "checking A B\n")
                    # No duplicate output from the preflight or second execution.
                    for args in (["exe", "tool"], ["-q", "query", "+Mod:dynlib"]):
                        out = subprocess.check_output(["lake", *args], text=True, timeout=15)
                        self.assertEqual(out, "--no-build --no-cache " + " ".join(args) + "\n")
                        self.assertEqual(trace.read_text().count(" ".join(args)), 1)
                    os.environ["PROBE"] = "2"
                    failed = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                    self.assertEqual((failed.returncode, failed.stderr), (2, probe))
                    # Synchronize with the stale preflight before releasing the reader.
                    os.environ.update(PROBE="3", STATUS="7")
                    os.mkfifo(ready)
                    with ready.open("r+b", buffering=0) as signal, \
                            subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as build:
                        try:
                            self.assertTrue(select.select([signal], [], [], 15)[0])
                        finally:
                            fcntl.flock(reader, fcntl.LOCK_UN)
                        self.assertEqual(build.communicate(timeout=15)[0], "build A B\n")
                        self.assertEqual(build.returncode, 7)
                # A locking error must never be treated as a warm cache.
                before = trace.read_text()
                broken_lock = launcher / "flock"
                broken_lock.write_text('#!/bin/sh\nif [ "$1" = -n ]; then exit 71; fi\nexit 0\n')
                broken_lock.chmod(0o700)
                self.assertEqual(subprocess.run(cmd, timeout=15).returncode, 71)
                self.assertEqual(trace.read_text(), before)

    def test_regression_workers_copy_only_their_inputs(self):
        from scripts.verification import run_ci_workers as ci

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed = root / "seed"
            seed.mkdir()
            record = "CnLawNational/S/CivilCommercial/S001/Part001"
            source = seed / (record + ".lean")
            source.parent.mkdir(parents=True)
            source.touch()
            cache = Path(".lake/build/lib/lean")
            olean = cache / (record + ".olean")
            trace = Path(".lake/build/ir") / (record + ".c.hash")
            omitted = (cache / "CnLawNational/S/CivilCommercial/S110.olean", Path(".lake/build/bin/cnlaw-audit"))
            for artifact in (olean, trace, *omitted):
                (root / artifact).parent.mkdir(parents=True, exist_ok=True)
                (root / artifact).write_bytes(b"original")
            response = record.replace("/", ".") + "\nCnLawNational\nCnLawNational...escape\n"
            with patch.object(ci.subprocess, "check_output", return_value=response) as query:
                ci.seed_lake(root, seed)
                query.assert_not_called()
                ci.seed_lake(root, seed, "national")
                self.assertIn("--no-build", query.call_args.args[0])
                self.assertEqual(ci.lake_inputs(root, ()), {record})
            for artifact in (olean, trace):
                self.assertEqual((seed / artifact).read_bytes(), b"original")
                (seed / artifact).write_bytes(b"rebuilt")
                self.assertEqual((root / artifact).read_bytes(), b"original")
            self.assertFalse(any((seed / f).exists() for f in omitted))
            with patch.object(ci.subprocess, "check_output", side_effect=OSError("query unavailable")):
                self.assertFalse(ci.lake_inputs(root, ci.FAST_TARGETS))

    def test_full_core_runs_topic_checks_and_department_builds(self):
        steps = (ROOT / ".github/workflows/ci.yml").read_text().split("      - name:")
        for group, stages in (("site", ["topic --ci", "checks --ci"]), ("departments", ["departments"])):
            step, = (s for s in steps if f"ci_checks.sh start {group} " in s)
            commands = textwrap.dedent(step.split("<<'CHECKS'\n")[1]).splitlines()
            self.assertEqual(commands[:len(stages) + 1],
                             [f"python3 scripts/verify_all.py --stage {stage}" for stage in stages] + ["CHECKS"])

    @unittest.skipUnless(sys.platform == "linux", "Actions uses flock on Linux")
    def test_workflow_joins_early_checks_and_rejects_missing_or_failed_results(self):
        steps = (ROOT / ".github/workflows/ci.yml").read_text().split("      - name:")
        join = next(s for s in steps if "ci_checks.sh wait site " in s)
        command = textwrap.dedent(join.split("run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "outputs"
            env = dict(os.environ, RUNNER_TEMP=temp, GITHUB_OUTPUT=str(output), GITHUB_SHA="a" * 40)

            def start(group, script):
                output.write_text("")
                subprocess.run(["bash", "scripts/verification/ci_checks.sh", "start", group],
                               cwd=ROOT, check=True, env=env, input=script, text=True, timeout=10)
                return output.read_text().strip().removeprefix("dir=")

            # While the worker is blocked reading a FIFO, its lock must
            # already be held, even if Actions immediately runs the next step.
            import fcntl

            fifo = Path(temp) / "release"
            os.mkfifo(fifo)
            with fifo.open("r+b", buffering=0) as signal:
                group = start("national", 'read -r _ < "$RUNNER_TEMP/release"')
                with (Path(group) / "lock").open("r") as lock:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                signal.write(b"finish\n")
                subprocess.run(["bash", "scripts/verification/ci_checks.sh", "wait", "national", group],
                               cwd=ROOT, env=env, capture_output=True, check=True, timeout=10)
            corpus = start("core", "echo corpus")

            def collect(site, departments, sha=env["GITHUB_SHA"], offline=corpus):
                return subprocess.run(["bash", "-eo", "pipefail", "-c", command], cwd=ROOT,
                                      env=dict(env, SITE=site, DEPARTMENTS=departments, GITHUB_SHA=sha,
                                               OFFLINE=offline),
                                      text=True, capture_output=True, timeout=10)

            good = start("site", "echo site")
            builds = start("departments", "echo builds")
            result = collect(good, builds)
            self.assertEqual(result.returncode, 0)
            self.assertIn("Check group site passed", result.stdout)
            self.assertIn("Check group departments passed", result.stdout)
            self.assertNotEqual(collect(good, builds, offline=start("core", "false")).returncode, 0)
            self.assertNotEqual(collect(builds, good).returncode, 0)
            self.assertNotEqual(collect(good, builds, "b" * 40).returncode, 0)
            self.assertNotEqual(collect("", builds).returncode, 0)
            for failure in ("false\necho unreachable", "false | true", "kill -KILL $$"):
                failed = start("site", failure)
                result = collect(failed, builds)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("unreachable", result.stdout)
                self.assertIn("builds", result.stdout)
            self.assertNotEqual(collect(good, start("departments", "false")).returncode, 0)

    @unittest.skipUnless(os.name == "posix", "Ubuntu workflow")
    def test_lightweight_pr_requires_both_parallel_stages(self):
        steps = (ROOT / ".github/workflows/ci.yml").read_text().split("      - name:")
        step, = (s for s in steps if "--stage checks --ci" in s and "docs_only == 'true'" in s)
        command = textwrap.dedent(step.split("run: |\n", 1)[1])
        stub = """
        python3() { echo "$3"; test "$3" != "$FAIL"; }
        xargs() { cat >/dev/null; echo browser; test browser != "$FAIL"; }
        """
        for failed in ("", "browser", "checks"):
            result = subprocess.run(["bash", "-eo", "pipefail", "-c", stub + command],
                                    env=dict(os.environ, FAIL=failed), capture_output=True,
                                    text=True, timeout=10)
            self.assertEqual(bool(result.returncode), bool(failed))
            self.assertCountEqual(result.stdout.splitlines(), ["browser", "checks"])

    @unittest.skipUnless(os.name == "posix", "Ubuntu workflow")
    def test_workflow_commands_require_gates_and_preserve_advisory_status(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertNotIn("--inventory", workflow)
        self.assertIn("needs: [verify, verify-national]", workflow)
        script = textwrap.dedent(workflow.split("run_ci_workers.py core <<'CHECKS'\n")[1].split("\n          CHECKS")[0])
        with tempfile.TemporaryDirectory() as temp:
            summary = Path(temp) / "summary"
            fixture = Path(temp) / "report"
            fixture.write_text("")
            def run(event, transition, fail="", warm=False):
                summary.write_text("")
                stub = r"""
                git() { echo base; }
                lake() {
                    echo "lake $* in $PWD" >> "$RUNNER_TEMP/commands"
                    test "$FAIL" != lake
                }
                python3() {
                    echo "$@" >> "$RUNNER_TEMP/commands"
                    if [[ "$*" == *"--report"* ]]; then cat "$RUNNER_TEMP/report"; fi
                    if [[ -n "$FAIL" && "$*" == *"$FAIL"* ]]; then return 1; fi
                    return 0
                }
                """
                log = Path(temp) / "commands"
                log.write_text("")
                result = subprocess.run(["bash", "-eo", "pipefail", "-c", stub + script],
                    env={**os.environ, "GITHUB_EVENT_NAME": event, "TRANSITION": transition,
                         "CNLAW_CI_LAKE": "lake" if warm else "", "GITHUB_SHA": "base",
                         "FAIL": fail, "RUNNER_TEMP": temp, "GITHUB_STEP_SUMMARY": str(summary)},
                    capture_output=True, text=True)
                return result.returncode, log.read_text()

            for transition, gates in (("true", ["--deferrals-base"]),
                                      ("false", ["--required-base", "--require-complete-base"])):
                for warm in (True, False):
                    status, commands = run("pull_request", transition, warm=warm)
                    self.assertEqual(status, 0)
                    for flag in ["--stage core-proofs", "--base", *gates]:
                        self.assertIn(flag, commands)
                        self.assertNotEqual(run("pull_request", transition, flag, warm=warm)[0], 0)
                    self.assertIn(f"lake build CnLaw.Generated.NormVerify CnLawNormVerify in {Path.cwd()}", commands)
                    self.assertEqual(run("pull_request", transition, "lake", warm=warm)[0], 0)
                    self.assertIn("independent Lean build: 1", summary.read_text())
                    for flag in ("--report", "--check"):
                        self.assertIn(flag, commands)
                        self.assertEqual(run("pull_request", transition, flag, warm=warm)[0], 0)
            self.assertNotEqual(run("pull_request", "")[0], 0)
            self.assertNotEqual(run("workflow_dispatch", "", "--base")[0], 0)
            self.assertEqual(run("push", ""), (0, "scripts/verify_all.py --stage core-proofs\n"))

            report = "PENDING [source] fixture\n" * 50000 + "REVIEW x\nMATCHED x\nTEXT COVERAGE x\n"
            fixture.write_text(report)
            self.assertEqual(run("pull_request", "false")[0], 0)
            self.assertEqual((Path(temp) / "law-binding-report.txt").read_text(), report)
            self.assertLess(summary.stat().st_size, 32 * 1024)
            for row in ("| PENDING | 50000 |", "| REVIEW | 1 |", "| MATCHED | 1 |", "| TEXT COVERAGE | 1 |"):
                self.assertIn(row, summary.read_text())


if __name__ == "__main__":
    unittest.main()
