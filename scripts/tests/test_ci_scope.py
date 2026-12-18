"""Exercise the documentation exception on actual merge trees and check workflow routing."""

from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from verification import ci_scope


class ScopeTests(unittest.TestCase):
    def test_documentation_boundary(self):
        for path in ("README.md", "README_EN.md", "CONTRIBUTING.md", "CONTRIBUTING_EN.md",
                     "docs/developer-guide.md", "docs/en/maintainer-playbook.md",
                     "docs/topics/中文 标题.md", "site/docs/contributing.html", "site/en/docs/roadmap.html",
                     ".agents/skills/README.md", ".agents/skills/lean-cn-law-pr-review/SKILL.md",
                     ".agents/skills/lean-cn-law-pr-review/tracks/semantics.md"):
            self.assertTrue(ci_scope.is_document(path), path)
        for path in (
            "CnLaw.lean", "CnLawNational/X.lean", "docs/Model.lean", "scripts/tool.py", "corpus/act.md",
            "results/x.json", "reports/report.md", "data/foo.md", "lakefile.toml", "lean-toolchain",
            ".github/CODEOWNERS", ".github/workflows/ci.yml", "docs/review/proof-scope.jsonl",
            "docs/review/links/event.jsonl", "docs/mapping/tax.md", "docs/en/mapping/administrative/fine-bands.md",
            "docs/en/guiding-case-calibration.md", "docs/legal-mapping.md", "site/assets/defects_ledger.json",
            "site/docs/dashboard.html", "site/assets/review.js", "site/en/research/phase-2.html",
            ".agents/skills/helper.py", ".agents/skills/lean-cn-law-start/run.sh",
            ".agents/skills/lean-cn-law-start/config.json", ".agents/skills/foo/.md",
            ".agents/skills/../AGENTS.md", ".agents/other.md",
            "/docs/x.md", "docs/../a.md", "docs//a.md", "docs/x\n.md", "docs/\\x.md", "README.md ",
        ):
            self.assertFalse(ci_scope.is_document(path), path)

    def test_actual_merge_checks_both_rename_endpoints_and_file_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output([
                    "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", *args,
                ], cwd=root, text=True).strip()

            git("init", "-q")
            (root / "README.md").write_text("base\n")
            (root / "Model.lean").write_text("theorem example1 : True := trivial\n")
            git("add", "--", "README.md", "Model.lean")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            self.assertFalse(ci_scope.docs_only("pull_request", root))

            def merge():
                tree = git("write-tree")
                topic = git("commit-tree", tree, "-p", base, "-m", "topic")
                git("update-ref", "HEAD", git("commit-tree", tree, "-p", base, "-p", topic, "-m", "merge"))

            merge()
            self.assertFalse(ci_scope.docs_only("pull_request", root))
            (root / "README.md").write_text("edited\n")
            git("add", "--", "README.md")
            merge()
            self.assertTrue(ci_scope.docs_only("pull_request", root))
            for event in ("push", "workflow_dispatch", None):
                self.assertFalse(ci_scope.docs_only(event, root))

            git("update-index", "--chmod=+x", "README.md")
            merge()
            self.assertFalse(ci_scope.docs_only("pull_request", root))
            git("update-index", "--chmod=-x", "README.md")
            (root / "docs").mkdir()
            git("mv", "Model.lean", "docs/moved.md")
            merge()
            self.assertFalse(ci_scope.docs_only("pull_request", root))

    def test_skills_markdown_fast_ci_and_fail_closed_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output([
                    "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", *args,
                ], cwd=root, text=True).strip()

            git("init", "-q")
            for rel, content in (
                (".agents/skills/lean-cn-law-pr-review/SKILL.md", "base skill\n"),
                (".agents/skills/lean-cn-law-pr-review/ref.md", "base ref\n"),
                ("scripts/tool.py", "print(1)\n"),
                ("scripts/verification/ci_scope.py", "# classifier\n"),
                ("Model.lean", "theorem t : True := trivial\n"),
                (".github/workflows/ci.yml", "name: ci\n"),
            ):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")
            git("add", "--", ".")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")

            def merge_from_index():
                tree = git("write-tree")
                topic = git("commit-tree", tree, "-p", base, "-m", "topic")
                git("update-ref", "HEAD", git("commit-tree", tree, "-p", base, "-p", topic, "-m", "merge"))

            def reset_to_base():
                git("read-tree", "--reset", "-u", base)
                git("update-ref", "HEAD", base)

            # 1. Modify main SKILL.md -> fast
            (root / ".agents/skills/lean-cn-law-pr-review/SKILL.md").write_text("updated\n", encoding="utf-8")
            git("add", "--", ".agents/skills/lean-cn-law-pr-review/SKILL.md")
            merge_from_index()
            self.assertTrue(ci_scope.docs_only("pull_request", root))
            # 10. Non-PR events -> full
            for event in ("push", "workflow_dispatch", None):
                self.assertFalse(ci_scope.docs_only(event, root))

            # 2. Add tracks/*.md -> fast
            reset_to_base()
            track = root / ".agents/skills/lean-cn-law-pr-review/tracks/semantics.md"
            track.parent.mkdir(parents=True, exist_ok=True)
            track.write_text("# track\n", encoding="utf-8")
            git("add", "--", ".agents/skills/lean-cn-law-pr-review/tracks/semantics.md")
            merge_from_index()
            self.assertTrue(ci_scope.docs_only("pull_request", root))

            # 3. Delete ordinary reference Markdown -> fast
            reset_to_base()
            git("rm", "-q", ".agents/skills/lean-cn-law-pr-review/ref.md")
            merge_from_index()
            self.assertTrue(ci_scope.docs_only("pull_request", root))

            # 4, 5, 6, 9. Mixed with Python, Lean, workflow, or classifier itself -> full
            for extra_path, extra_text in (
                ("scripts/tool.py", "print(2)\n"),
                ("Model.lean", "theorem t2 : True := trivial\n"),
                (".github/workflows/ci.yml", "name: ci2\n"),
                ("scripts/verification/ci_scope.py", "# changed\n"),
            ):
                reset_to_base()
                (root / ".agents/skills/lean-cn-law-pr-review/SKILL.md").write_text("mixed\n", encoding="utf-8")
                (root / extra_path).write_text(extra_text, encoding="utf-8")
                git("add", "--", ".agents/skills/lean-cn-law-pr-review/SKILL.md", extra_path)
                merge_from_index()
                self.assertFalse(ci_scope.docs_only("pull_request", root), extra_path)

            # 7. Non-Markdown renamed to Skill Markdown -> full
            reset_to_base()
            git("mv", "scripts/tool.py", ".agents/skills/lean-cn-law-pr-review/moved.md")
            merge_from_index()
            self.assertFalse(ci_scope.docs_only("pull_request", root))

            # 8a. Executable bit on Skill Markdown -> full
            reset_to_base()
            git("update-index", "--chmod=+x", ".agents/skills/lean-cn-law-pr-review/SKILL.md")
            merge_from_index()
            self.assertFalse(ci_scope.docs_only("pull_request", root))

            # 8b. Symlink under .agents/skills/ -> full
            with patch.object(
                ci_scope.subprocess,
                "check_output",
                side_effect=[b"parent", b":000000 120000 0000000 1234567 A\0.agents/skills/link.md\0"],
            ):
                self.assertFalse(ci_scope.docs_only("pull_request"))

    def test_lightweight_paths_require_ordinary_edits_and_no_other_inputs(self):
        def classified(*changes):
            records = b"".join(f":{mode} 123abcd 456def0 {op}\0{path}\0".encode()
                               for path, mode, op in changes)
            with patch.object(ci_scope.subprocess, "check_output", side_effect=[b"parent", records]):
                return ci_scope.docs_only("pull_request")

        edits = [(path, "100644 100644", "M") for path in (
            "site/assets/wechat-group-qr.png", "site/wechat/uplocal/qrcode.png",
            ".github/CODEOWNERS", "scripts/tests/test_triage_and_rsi.py",
        )]
        self.assertTrue(classified(*edits))
        for path in ci_scope.PRESENTATION_FILES:
            self.assertTrue(classified((path, "100644 100644", "M")))
            for mode, op in (("100644 000000", "D"), ("000000 100644", "A"),
                             ("100644 100755", "M"), ("100644 120000", "T")):
                self.assertFalse(classified((path, mode, op)))
        for path in ("site/assets/review.js", "scripts/verification/ci_scope.py", "Model.lean",
                     "scripts/tests/test_ci_scope.py", "corpus/a.png", ".github/workflows/ci.yml"):
            self.assertFalse(classified(*edits, (path, "100644 100644", "M")), path)

    def test_uncertain_diffs_require_full_verification(self):
        for data in (b"broken", b"\xff\0", b":000000 120000 0000000 1234567 A\0docs/link.md\0"):
            with patch.object(ci_scope.subprocess, "check_output", side_effect=[b"parent", data]):
                self.assertFalse(ci_scope.docs_only("pull_request"))
        with patch.object(ci_scope.subprocess, "check_output", side_effect=OSError):
            self.assertFalse(ci_scope.docs_only("pull_request"))

    def test_browser_probes_skip_only_for_statute_only_merges(self):
        def classified(event, *changes):
            records = b"".join(f":{mode} 123abcd 456def0 {op}\0{path}\0".encode()
                               for path, mode, op in changes)
            with patch.object(ci_scope.subprocess, "check_output", side_effect=[b"parent", records]):
                return ci_scope.needs_browser_tests(event)

        edits = [(path, "100644 100644", "M") for path in (
            "CnLaw/Generated/Audit.lean", "CnLaw/Semantics/Civil/Contract.lean",
            "data/semantic_coverage/civil.json", "docs/en/mapping/civil/contract.md",
            "docs/en/topics/civil/contract.md", "docs/mapping/civil/contract.md",
            "docs/topics/civil/contract.md",
        )]
        self.assertFalse(classified("pull_request", *edits))
        self.assertFalse(classified("pull_request", ("docs/topics/new.md", "000000 100644", "A")))
        self.assertFalse(classified("pull_request", ("CnLaw/Semantics/Old.lean", "100644 000000", "D")))
        for event in ("push", "workflow_dispatch", None):
            self.assertTrue(classified(event, *edits), event)
        # Any file outside the statute allowlist, near-miss prefix, mode change or
        # cross-tree rename keeps the browser probes.
        for path in ("CnLaw/National/A.lean", "CnLaw/SemanticsNew/A.lean", "Model.lean",
                     "docs/mapping", "scripts/tool.py", "site/assets/review.js"):
            self.assertTrue(classified(
                "pull_request", ("docs/topics/civil/contract.md", "100644 100644", "M"),
                (path, "100644 100644", "M")), path)
        self.assertTrue(classified(
            "pull_request", ("CnLaw/Semantics/A.lean", "100644 000000", "D"),
            ("site/assets/review.js", "000000 100644", "A")))
        for mode, op in (("100644 100755", "M"), ("000000 120000", "A"), ("100644 120000", "T")):
            self.assertTrue(classified("pull_request", ("CnLaw/Semantics/A.lean", mode, op)))
        for data in (b"", b"broken", b"\xff\0", b":000000 120000 0000000 1234567 A\0docs/link.md\0"):
            with patch.object(ci_scope.subprocess, "check_output", side_effect=[b"parent", data]):
                self.assertTrue(ci_scope.needs_browser_tests("pull_request"), data)
        for error in (OSError, subprocess.CalledProcessError(1, "git")):
            with patch.object(ci_scope.subprocess, "check_output", side_effect=error):
                self.assertTrue(ci_scope.needs_browser_tests("pull_request"))

    def test_browser_probe_skip_flag_requires_explicit_false(self):
        with patch.dict(ci_scope.os.environ, {}, clear=True):
            self.assertFalse(ci_scope.browser_tests_skipped())
        for value, expected in (("false", True), (" False ", True), ("true", False),
                                ("", False), ("0", False)):
            with patch.dict(ci_scope.os.environ, {ci_scope.BROWSER_TESTS_ENV: value}):
                self.assertEqual(ci_scope.browser_tests_skipped(), expected, value)

    def test_statute_merges_skip_browser_probes_on_a_real_merge_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                return subprocess.check_output([
                    "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", *args,
                ], cwd=root, text=True).strip()

            git("init", "-q")
            for rel, text in (("CnLaw/Semantics/A.lean", "theorem t1 : True := trivial\n"),
                              ("docs/topics/civil/contract.md", "topic\n"),
                              ("site/assets/review.js", "// ui\n")):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, encoding="utf-8")
            git("add", "--", ".")
            git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD")
            self.assertTrue(ci_scope.needs_browser_tests("pull_request", root))

            def merge():
                tree = git("write-tree")
                topic = git("commit-tree", tree, "-p", base, "-m", "topic")
                git("update-ref", "HEAD", git("commit-tree", tree, "-p", base, "-p", topic, "-m", "merge"))

            def reset():
                git("read-tree", "--reset", "-u", base)
                git("update-ref", "HEAD", base)

            (root / "CnLaw/Semantics/A.lean").write_text("theorem t2 : True := trivial\n", encoding="utf-8")
            (root / "docs/topics/civil/contract.md").write_text("topic 2\n", encoding="utf-8")
            git("add", "--", "CnLaw/Semantics/A.lean", "docs/topics/civil/contract.md")
            merge()
            self.assertFalse(ci_scope.needs_browser_tests("pull_request", root))
            self.assertTrue(ci_scope.needs_browser_tests("push", root))

            reset()
            git("rm", "-q", "CnLaw/Semantics/A.lean")
            git("add", "--", "docs/topics/civil/contract.md")
            merge()
            self.assertFalse(ci_scope.needs_browser_tests("pull_request", root))

            reset()
            (root / "CnLaw/Semantics/A.lean").write_text("theorem t3 : True := trivial\n", encoding="utf-8")
            (root / "site/assets/review.js").write_text("// ui 2\n", encoding="utf-8")
            git("add", "--", "CnLaw/Semantics/A.lean", "site/assets/review.js")
            merge()
            self.assertTrue(ci_scope.needs_browser_tests("pull_request", root))

            reset()
            git("mv", "CnLaw/Semantics/A.lean", "site/assets/Model.lean")
            merge()
            self.assertTrue(ci_scope.needs_browser_tests("pull_request", root))


class WorkflowTests(unittest.TestCase):
    def test_only_pr_runs_supersede_each_other_and_wall_batches_are_independent(self):
        workflows = ROOT / ".github/workflows"
        ci = (workflows / "ci.yml").read_text()
        self.assertIn("format('pr-{0}', github.event.pull_request.number)", ci)
        self.assertIn("format('push-{0}', github.ref)", ci)
        self.assertIn("format('run-{0}', github.run_id)", ci)
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", ci)
        wall = (workflows / "contributors.yml").read_text()
        events = wall.split("\non:\n")[1].split("\npermissions:")[0]
        self.assertEqual([s.strip() for s in events.splitlines() if s.startswith("  ") and s.endswith(":")],
                         ["schedule:", "workflow_dispatch:"])
        self.assertIn('cron: "7,37 * * * *"', events)
        self.assertIn("group: contributor-wall", wall)
        self.assertIn("cancel-in-progress: false", wall)
        self.assertIn("ref: main", wall)
        self.assertIn("python3 scripts/sync_contributors.py --check", wall)

    def test_background_work_does_not_replace_checks_or_drop_push_intervals(self):
        workflows = ROOT / ".github/workflows"
        inventory = (workflows / "semantics-inventory.yml").read_text()
        self.assertIn("schedule:", inventory)
        self.assertIn("workflow_dispatch:", inventory)
        self.assertNotIn("pull_request:", inventory)
        self.assertIn("check_semantics_conformance.py --inventory", inventory)
        self.assertIn("GITHUB_STEP_SUMMARY", inventory)
        self.assertNotIn("continue-on-error", inventory)
        followup = (workflows / "review-evidence-followup.yml").read_text()
        self.assertIn("group: review-followup-main", followup)
        self.assertIn("queue: max", followup)
        self.assertNotIn("cancel-in-progress: true", followup)
        self.assertFalse((workflows / "stop-closed-pr.yml").exists())

    def test_inactive_prs_do_not_claim_required_check_names_or_start_label_workers(self):
        workflows = ROOT / ".github/workflows"
        ci = (workflows / "ci.yml").read_text()
        self.assertIn("types: [opened, synchronize, reopened, ready_for_review, converted_to_draft, closed]", ci)
        guard = ("github.event_name == 'pull_request' && "
                 "(github.event.pull_request.draft == true || github.event.action == 'closed')")
        self.assertIn("${{ " + guard + "\n      && format('Inactive PR #{0}', github.event.number)", ci)
        for name in ("verify", "verify-national"):
            header = ci.split("\n  " + name + ":\n")[1].split("    runs-on:")[0]
            self.assertIn("if: ${{ !(" + guard + ") }}", header)
            self.assertIn("name: ${{ " + guard + " && 'inactive-" + name + "' || '" + name + "' }}", header)
        labels = (workflows / "triage-and-label.yml").read_text()
        self.assertIn("!startsWith(github.event.workflow_run.display_title, 'Inactive PR #')", labels)
        self.assertIn("github.event_name != 'workflow_run' ||", labels)

    def test_lake_cache_writes_only_on_main_after_verification(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        saves = [step for step in workflow.split("      - name:") if "actions/cache/save@" in step]
        self.assertEqual(len(saves), 2)
        for step in saves:
            self.assertIn("github.event_name == 'push'", step)
            self.assertIn("github.ref == 'refs/heads/main'", step)
            self.assertIn("outputs.cache-hit != 'true'", step)
            self.assertIn("outputs.cache-primary-key", step)
        for step in workflow.split("      - name:"):
            if "path: .lake/build" in step:
                self.assertNotIn("actions/cache@", step)

    def test_both_required_checks_classify_before_running_pr_code(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertIn("git show HEAD^1:scripts/verification/ci_scope.py", workflow)
        self.assertEqual(workflow.count("git show HEAD^1:scripts/verification/ci_scope.py"), 2)
        self.assertNotIn("needs: scope", workflow)
        core = workflow.split("\n  verify:\n")[1].split("\n  verify-national:\n")[0]
        national = workflow.split("\n  verify-national:\n")[1].split("\n  report-sync-results:\n")[0]
        steps = core.split("      - name:")
        regenerate = next(s for s in steps if "--stage regenerate" in s)
        self.assertNotIn("steps.changes.outputs.docs_only", regenerate)
        # Full PRs start independent checks after verifying generated
        # files. Their results must gate the job and any new main cache.
        for job, stage in ((core, "topic"), (national, "checks")):
            step, = (s for s in job.split("      - name:")
                     if f"--stage {stage} --ci" in s and "docs_only == 'true'" in s)
            self.assertNotIn("continue-on-error", step)
        site = next(s for s in steps if "ci_checks.sh start site " in s)
        departments = next(s for s in steps if "ci_checks.sh start departments " in s)
        join = next(s for s in steps if "ci_checks.sh wait site " in s)
        for step in (site, departments, join):
            self.assertIn("if: steps.changes.outputs.docs_only != 'true'", step)
            self.assertNotIn("continue-on-error", step)
        self.assertLess(core.index("Require generated files to be in sync"), core.index(site))
        self.assertLess(core.index("Install Z3 witness dependencies"), core.index(site))
        self.assertLess(core.index(site), core.index("Cache elan"))
        self.assertLess(core.index("Install elan and pinned Lean toolchain"), core.index(departments))
        self.assertLess(core.index(departments), core.index("Cache Lake build artifacts"))
        self.assertLess(core.index(join), core.index("actions/cache/save@"))
        for label in ("site-checks", "department-checks"):
            self.assertIn("steps." + label + ".outputs.dir", join)
        self.assertIn("ci_checks.sh wait departments", join)
        full = next(s for s in steps if "run_ci_workers.py core " in s)
        self.assertIn("if: steps.changes.outputs.docs_only != 'true'", full)
        self.assertLess(core.index("Require generated files to be in sync"), core.index(full))
        # On a lightweight PR both jobs run regressions. Only the browser
        # job also joins a background process. Keep both failure paths.
        files = []
        for job in (core, national):
            step, = (s for s in job.split("      - name:") if "| xargs" in s)
            self.assertIn("if: steps.changes.outputs.docs_only == 'true'", step)
            self.assertNotIn("continue-on-error", step)
            self.assertLess(job.index("Install Z3"), job.index(step))
            for setup in job.split("      - name:"):
                if setup.lstrip().startswith(("Set up Python", "Install Z3")):
                    self.assertNotIn("if:", setup)
            script = step.split("run: |\n", 1)[1]
            unfolded = re.sub(r"\\\n\s*", " ", script)
            commands = [args for line in unfolded.splitlines() if (args := shlex.split(line, comments=True))]
            if job == national:
                self.assertEqual(commands[:5], [
                    ["{"], ["python3", "scripts/verify_all.py", "--stage", "checks", "--ci"], ["}", "&"],
                    ["checks_pid=$!"], ["status=0"],
                ])
                self.assertEqual(commands[6:], [["wait", "$checks_pid", "||", "status=1"], ["exit", "$status"]])
                self.assertEqual(commands[5][-2:], ["||", "status=1"])
                command = commands[5][:-2]
            else:
                command, = commands
            self.assertEqual(command[:2], ["printf", r"%s\0"])
            self.assertEqual(command[-8:], [
                "|", "xargs", "-0", "-n1", "-P2" if job == national else "-P4", "python3", "-m", "unittest",
            ])
            files.extend(command[2:-8])
        self.assertCountEqual(files, (
            "scripts/tests/test_ci_scope.py",
            "scripts/tests/test_contribution_brief.py",
            "scripts/tests/test_edition_links.py",
            "scripts/tests/test_human_readability.py",
            "scripts/tests/test_judicial_links.py",
            "scripts/tests/test_legislation_coverage.py",
            "scripts/tests/test_publish_community_workflow.py",
            "scripts/tests/test_reader_navigation.py",
            "scripts/tests/test_repo_infra.py",
            "scripts/tests/test_review_ledger.py",
            "scripts/tests/test_review_pages.py",
            "scripts/tests/test_rsi_review_evidence.py",
            "scripts/tests/test_site_build.py",
            "scripts/tests/test_sync_contributors.py",
            "scripts/tests/test_triage_and_rsi.py",
            "scripts/tests/test_triage_coalescing.py",
        ))
        for lane, job in (("core", core), ("national", national)):
            self.assertNotIn("needs:", job)
            self.assertIn("fetch-depth: 2", job)
            self.assertLess(job.index('python3 -I "$RUNNER_TEMP/ci_scope.py"'),
                            job.index("python3 scripts/"))
            self.assertIn(f"run_ci_workers.py {lane} ", job)
            offline = next(s for s in job.split("      - name:") if f"run_ci_workers.py --offline {lane}" in s)
            wait = next(s for s in job.split("      - name:") if f"ci_checks.sh wait {lane} " in s)
            self.assertIn("steps.offline.outputs.dir", wait)
            self.assertLess(job.index("Install Z3"), job.index(offline))
            self.assertLess(job.index(offline), job.index("Cache elan"))
            self.assertLess(job.index(wait), job.index("actions/cache/save@"))
            for step in (offline, wait):
                self.assertIn("if: steps.changes.outputs.docs_only != 'true'", step)
                self.assertNotIn("continue-on-error", step)

        # The audits share the primary Lake tree. Both must pass before a
        # cache save, even when the parallel regression workers all pass.
        audit = "python3 scripts/verify_all.py --stage norm-verify"
        self.assertEqual(workflow.count(audit), 1)
        step = next(s for s in national.split("      - name:") if audit in s)
        self.assertRegex(step, r"(?m)^        if: steps\.changes\.outputs\.docs_only != 'true'\s*$")
        self.assertNotIn("continue-on-error", step)
        self.assertEqual([line.strip() for line in step.split("run: |\n", 1)[1].strip().splitlines()], [
            "python3 scripts/verification/run_ci_workers.py national <<'CHECKS'",
            "python3 scripts/verify_all.py --stage national",
            audit,
            "CHECKS",
        ])
        self.assertLess(national.index(audit), national.index("actions/cache/save@"))
        for step in (core + national).split("      - name:"):
            if any(key in step for key in ("elan", "actions/cache", "lake_cache_key", "--stage core-proofs",
                                           "--stage departments", "--stage national", "check_semantics_conformance")):
                self.assertIn("if: steps.changes.outputs.docs_only != 'true'", step)

    def test_browser_probe_skip_is_wired_into_both_lanes_and_doc_regressions(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertEqual(workflow.count('echo "needs_browser_tests=true" >> "$GITHUB_OUTPUT"'), 2)
        env_line = "NEEDS_BROWSER_TESTS: ${{ steps.changes.outputs.needs_browser_tests }}"
        core = workflow.split("\n  verify:\n")[1].split("\n  verify-national:\n")[0]
        national = workflow.split("\n  verify-national:\n")[1].split("\n  report-sync-results:\n")[0]
        for lane, job in (("core", core), ("national", national)):
            step = next(s for s in job.split("      - name:") if f"run_ci_workers.py {lane} " in s)
            self.assertIn(env_line, step)
            early = next(s for s in job.split("      - name:") if f"run_ci_workers.py --offline {lane}" in s)
            self.assertIn(env_line, early)
            self.assertIn("if: steps.changes.outputs.docs_only != 'true'", step)
            light, = (s for s in job.split("      - name:") if "| xargs" in s)
            self.assertIn(env_line, light)
