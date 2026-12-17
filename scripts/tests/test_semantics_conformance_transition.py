"""Unit tests for the bounded pre-#1864 Semantics conformance transition window."""
from datetime import date
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_semantics_conformance as conformance


class SemanticsConformanceTransitionTests(unittest.TestCase):
    def test_large_catalog_uses_flat_input_in_order(self):
        names = [f"CnLaw.Semantics.Law.M{i}" for i in range(1600)]
        argument = conformance.module_argument(names)
        self.assertEqual(argument, '("' + " ".join(names) + '".splitOn " ")')
        self.assertEqual(conformance.module_argument(["A", "B"]), '["A", "B"]')

    def test_inventory_does_not_revisit_the_full_import_graph(self):
        modules = ["CnLaw.Semantics.Law.Owner", "CnLaw.Semantics.Law.Consumer"]
        with patch.object(conformance, "edition_reverse_dependents", side_effect=AssertionError):
            self.assertEqual(
                conformance.audit_imports(modules, ["CnLaw.Kernel.Source"], None, inventory=True),
                sorted(modules + ["CnLaw.Kernel.Source"]),
            )

    def test_edition_graph_matches_recursive_imports_and_preserves_siblings(self):
        import semantic_mutation_check as mutation
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "CnLaw/Semantics"
            (base / "Law").mkdir(parents=True)
            files = {
                "Law/Editions": "",
                "Law/Sibling": "",
                "Direct": "import CnLaw.Semantics.Law.Editions CnLaw.Semantics.Cycle",
                "Transitive": "import CnLaw.Semantics.Direct",
                "Cycle": "import CnLaw.Semantics.Transitive",
                "Decoy": "/- import CnLaw.Semantics.Direct -/",
                "Unrelated": "import CnLaw.Semantics.Law.Sibling",
            }
            for name, text in files.items():
                (base / (name + ".lean")).write_text(text + "\n", encoding="utf-8")
            with patch.object(mutation, "direct_imports", wraps=mutation.direct_imports) as parse:
                self.assertEqual(conformance.edition_reverse_dependents(set(), root), set())
                parse.assert_not_called()
                got = conformance.edition_reverse_dependents({"CnLaw.Semantics.Law.Editions"}, root)
                self.assertEqual(parse.call_count, len(files))
            self.assertEqual(got, {"CnLaw.Semantics." + name for name in (
                "Law.Editions", "Law.Sibling", "Direct", "Transitive", "Cycle")})

    def test_changed_edition_keeps_unchanged_consumers_and_organization_owners(self):
        with patch.object(conformance, "edition_owner_candidates", return_value={"Law.Edition"}), \
             patch.object(conformance, "organization_owner_candidates", return_value={"Law.Organization"}), \
             patch.object(conformance, "edition_reverse_dependents", return_value={"Law.Consumer"}) as find:
            got = conformance.audit_imports(["Law.Edition"], ["Kernel.Source"], "main", inventory=False)
            find.assert_called_once_with({"Law.Edition"})
            self.assertEqual(got, ["Kernel.Source", "Law.Consumer", "Law.Edition", "Law.Organization"])

    def test_module_build_batches_preserve_all_imports_and_platform_budget(self):
        modules = [f"CnLaw.Semantics.Economic.Fixture{i}" for i in range(900)]
        self.assertEqual(conformance.module_build_batches(modules, platform="posix"), [modules])
        windows = conformance.module_build_batches(modules, platform="nt")
        self.assertEqual([m for batch in windows for m in batch], modules)
        self.assertTrue(all(len(batch) <= 140 for batch in windows))
        long_modules = [f"CnLaw.Semantics.{('X' * 300)}{i}" for i in range(500)]
        posix = conformance.module_build_batches(long_modules, platform="posix")
        self.assertGreater(len(posix), 1)
        self.assertEqual([m for batch in posix for m in batch], long_modules)
        self.assertTrue(all(sum(len(m.encode()) + 1 for m in batch) <= 60_000 for batch in posix))

    def _write_manifest(self, root: Path, payload: dict) -> Path:
        path = root / "transition.json"
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return path

    def test_committed_manifest_is_valid_and_excludes_negative_control(self) -> None:
        config = conformance.load_transition_config()
        self.assertIsNotNone(config)
        assert config is not None
        self.assertIn(1856, config["excluded_negative_controls"])
        self.assertNotIn(1856, config["grandfathered_prs"])
        self.assertIn(1806, config["grandfathered_prs"])
        self.assertIn(1868, config["grandfathered_prs"])
        self.assertTrue(all(pr < 1920 for pr in config["grandfathered_prs"]))
        self.assertGreaterEqual(date.fromisoformat(config["expires_on"]), date(2026, 12, 14))

    def test_is_grandfathered_pr_bounds_and_auto_expiry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self._write_manifest(
                Path(tmp),
                {
                    "expires_on": "2026-12-20",
                    "excluded_negative_controls": [1856],
                    "grandfathered_prs": [1806, 1868],
                },
            )
            self.assertEqual(
                conformance.is_grandfathered_pr(1868, today=date(2026, 12, 14), manifest_path=manifest),
                (True, "2026-12-20"),
            )
            self.assertEqual(
                conformance.is_grandfathered_pr(1868, today=date(2026, 12, 20), manifest_path=manifest),
                (True, "2026-12-20"),
            )
            # Auto-restores strict enforcement the day after expires_on.
            self.assertEqual(
                conformance.is_grandfathered_pr(1868, today=date(2026, 12, 21), manifest_path=manifest),
                (False, None),
            )
            # Post-#1864 PRs, negative controls, and local runs stay strict.
            self.assertEqual(
                conformance.is_grandfathered_pr(1927, today=date(2026, 12, 14), manifest_path=manifest),
                (False, None),
            )
            self.assertEqual(
                conformance.is_grandfathered_pr(1856, today=date(2026, 12, 14), manifest_path=manifest),
                (False, None),
            )
            self.assertEqual(
                conformance.is_grandfathered_pr(None, today=date(2026, 12, 14), manifest_path=manifest),
                (False, None),
            )
            # Removing the manifest immediately restores full strictness.
            manifest.unlink()
            self.assertEqual(
                conformance.is_grandfathered_pr(1868, today=date(2026, 12, 14), manifest_path=manifest),
                (False, None),
            )

    def test_new_normverify_transition_only_allows_frozen_topic_scope(self) -> None:
        file = "CnLaw/Semantics/Demo.lean"
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self._write_manifest(Path(tmp), {
                "expires_on": "2026-12-28",
                "excluded_negative_controls": [1856, 2074],
                "grandfathered_prs": [123],
                "semantics_paths": {"123": [file]},
            })
            def decision(number, paths, today=date(2026, 12, 14)):
                return conformance.new_gate_transition(number, set(paths), today=today, manifest_path=manifest)
            self.assertEqual(decision(123, [file, "CnLaw/Generated/Demo.lean"]), (True, "2026-12-28"))
            for number, paths in (
                (124, [file]), (None, [file]), (2074, [file]), (1856, [file]),
                (123, ["README.md"]), (123, [file, "CnLaw/Semantics/New.lean"]),
                (123, [file, "scripts/check_semantics_conformance.py"]),
                (123, [file, "CnLaw/Kernel/Organization.lean"]),
                (123, [file, ".github/workflows/ci.yml"]),
            ):
                self.assertEqual(decision(number, paths), (False, None))
            self.assertEqual(decision(123, [file], date(2026, 12, 29)), (False, None))

    def test_excluded_pr_does_not_probe_git_diff(self) -> None:
        # The actual #2074 Actions event is present even while unit tests run.
        # Neither this PR nor an unlisted PR should run a transitional scope probe.
        with patch.object(conformance.subprocess, "check_output", side_effect=AssertionError("unexpected diff")):
            self.assertEqual(conformance.new_gate_transition_for_base("HEAD~1", 2074), (False, None))
            self.assertEqual(conformance.new_gate_transition_for_base("HEAD~1", 999999), (False, None))

    def test_new_normverify_transition_cli_emits_checked_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "output"
            summary = Path(tmp) / "summary"
            with patch.dict(conformance.os.environ, {"GITHUB_OUTPUT": str(out), "GITHUB_STEP_SUMMARY": str(summary)}), \
                 patch.object(conformance, "detect_pr_number", return_value=123), \
                 patch.object(conformance, "new_gate_transition_for_base", return_value=(True, "2026-12-28")):
                self.assertEqual(conformance.main(["--new-gate-transition-base", "base"]), 0)
            self.assertEqual(out.read_text(), "advisory=true\n")
            self.assertIn("旧门禁仍严格执行", summary.read_text())
            out.unlink()
            with patch.dict(conformance.os.environ, {"GITHUB_OUTPUT": str(out)}), \
                 patch.object(conformance, "detect_pr_number", return_value=None), \
                 patch.object(conformance, "new_gate_transition_for_base", return_value=(False, None)):
                self.assertEqual(conformance.main(["--new-gate-transition-base", "base"]), 0)
            self.assertEqual(out.read_text(), "advisory=false\n")

    def test_overlap_between_grandfathered_and_excluded_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self._write_manifest(
                Path(tmp),
                {
                    "expires_on": "2026-12-20",
                    "excluded_negative_controls": [1856],
                    "grandfathered_prs": [1856, 1868],
                },
            )
            with self.assertRaises(ValueError):
                conformance.load_transition_config(manifest)

    def test_detect_pr_number_from_cli_and_github_event(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            event_file = Path(tmp) / "event.json"
            event_file.write_text(json.dumps({"pull_request": {"number": 1806}}), encoding="utf-8")
            self.assertEqual(
                conformance.detect_pr_number(
                    None,
                    {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(event_file)},
                ),
                1806,
            )
            # Explicit CLI flag overrides environment.
            self.assertEqual(
                conformance.detect_pr_number(
                    1868,
                    {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(event_file)},
                ),
                1868,
            )
            # Non-PR events fail closed to strict mode (None).
            self.assertIsNone(
                conformance.detect_pr_number(
                    None,
                    {"GITHUB_EVENT_NAME": "push", "GITHUB_EVENT_PATH": str(event_file)},
                )
            )
            self.assertIsNone(
                conformance.detect_pr_number(
                    None,
                    {"GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_EVENT_PATH": str(event_file)},
                )
            )
            # Malformed event JSON fails closed.
            bad_file = Path(tmp) / "bad.json"
            bad_file.write_text("{not-json", encoding="utf-8")
            self.assertIsNone(
                conformance.detect_pr_number(
                    None,
                    {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(bad_file)},
                )
            )
            # Boolean PR number fails closed.
            bool_file = Path(tmp) / "bool.json"
            bool_file.write_text(json.dumps({"pull_request": {"number": True}}), encoding="utf-8")
            self.assertIsNone(
                conformance.detect_pr_number(
                    None,
                    {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(bool_file)},
                )
            )

    def test_main_enforces_scripts_lean_strictly_even_for_grandfathered_pr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self._write_manifest(
                Path(tmp),
                {
                    "expires_on": "2026-12-20",
                    "excluded_negative_controls": [1856],
                    "grandfathered_prs": [1868],
                },
            )
            with (
                patch.object(conformance, "scripts_lean_violations", return_value=["scripts/bad.lean"]),
                self.assertRaises(SystemExit) as ctx,
            ):
                conformance.main([
                    "--base", "HEAD~1",
                    "--pr-number", "1868",
                    "--transition-manifest", str(manifest),
                ])
            self.assertIn("scripts/bad.lean", str(ctx.exception))

    def test_main_uses_advisory_mode_only_for_grandfathered_pr_and_strict_otherwise(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = self._write_manifest(
                root,
                {
                    "expires_on": "2099-12-31",
                    "excluded_negative_controls": [1856],
                    "grandfathered_prs": [1868],
                },
            )
            summary_file = root / "summary.md"
            captured_drivers: list[str] = []

            def fake_run(cmd, **kwargs):
                if cmd[:2] == ["git", "show"]:
                    # Demo is a new module absent from the baseline.
                    return subprocess.CompletedProcess(cmd, 128, stdout=b"")
                if cmd[:3] == ["lake", "env", "lean"]:
                    captured_drivers.append(Path(cmd[3]).read_text(encoding="utf-8"))
                    if kwargs.get("stdout") == subprocess.PIPE:
                        return subprocess.CompletedProcess(
                            cmd,
                            0,
                            stdout=(
                                "ARCHITECTURE REVIEW CnLaw.Semantics.Demo: 2 issue(s)\n"
                                "ERROR Demo.a: unclassified authored declaration\n"
                                "ERROR Demo.b: theorem statement has no bound legal model\n"
                                "Semantics architecture: 1 module(s), 2 structural issue(s) (not a legal verdict)\n"
                            ),
                        )
                return subprocess.CompletedProcess(cmd, 0)

            buf = io.StringIO()
            with (
                patch.object(conformance, "scripts_lean_violations", return_value=[]),
                patch.object(conformance, "changed_modules", return_value=["CnLaw.Semantics.Demo"]),
                patch.object(conformance.subprocess, "run", side_effect=fake_run),
                patch.dict("os.environ", {"GITHUB_STEP_SUMMARY": str(summary_file), "GITHUB_EVENT_NAME": ""}, clear=False),
                patch.object(sys, "stdout", buf),
            ):
                rc_grandfathered = conformance.main([
                    "--base", "HEAD~1",
                    "--pr-number", "1868",
                    "--transition-manifest", str(manifest),
                ])
                rc_strict = conformance.main([
                    "--base", "HEAD~1",
                    "--pr-number", "1927",
                    "--transition-manifest", str(manifest),
                ])

            self.assertEqual(rc_grandfathered, 0)
            self.assertEqual(rc_strict, 0)
            self.assertEqual(len(captured_drivers), 2)
            self.assertIn('#eval auditSemantics ["CnLaw.Semantics.Demo"] "." true true', captured_drivers[0])
            self.assertNotIn('"." true', captured_drivers[1])
            for driver in captured_drivers:
                self.assertNotIn("maxHeartbeats", driver)
                self.assertIn(f"(registeredCatalog := {conformance.registered_law_catalog_inputs()})", driver)
            self.assertIn("::warning::Pre-#1864 grandfathered PR #1868: 2 Semantics conformance", buf.getvalue())
            self.assertIn("PR #1868", summary_file.read_text(encoding="utf-8"))

    def test_main_still_fails_when_lean_compile_fails_for_grandfathered_pr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self._write_manifest(
                Path(tmp),
                {
                    "expires_on": "2099-12-31",
                    "excluded_negative_controls": [1856],
                    "grandfathered_prs": [1868],
                },
            )

            def fake_run(cmd, **kwargs):
                if cmd[:2] == ["git", "show"]:
                    # Demo is a new module absent from the baseline.
                    return subprocess.CompletedProcess(cmd, 128, stdout=b"")
                if cmd[:3] == ["lake", "env", "lean"]:
                    return subprocess.CompletedProcess(cmd, 1, stdout="fatal type error\n")
                return subprocess.CompletedProcess(cmd, 0)

            buf = io.StringIO()
            with (
                patch.object(conformance, "scripts_lean_violations", return_value=[]),
                patch.object(conformance, "changed_modules", return_value=["CnLaw.Semantics.Demo"]),
                patch.object(conformance.subprocess, "run", side_effect=fake_run),
                patch.dict("os.environ", {"GITHUB_EVENT_NAME": ""}, clear=False),
                patch.object(sys, "stdout", buf),
                self.assertRaises(subprocess.CalledProcessError),
            ):
                conformance.main([
                    "--base", "HEAD~1",
                    "--pr-number", "1868",
                    "--transition-manifest", str(manifest),
                ])
            self.assertIn("fatal type error", buf.getvalue())

    def test_registered_law_catalog_rejects_missing_or_partial_sources(self) -> None:
        current = {"id": "demo", "title_zh": "示例"}
        national = {"law_id": "cn_demo", "title_zh": "示例"}
        manifest = {"corpora": [current]}
        index = {"statutes": [national]}

        def render(corpus=manifest, report=index):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for name, data in (("corpus/manifest.json", corpus),
                                   ("reports/national_300_skeleton_index.json", report)):
                    if data is not None:
                        path = root / name
                        path.parent.mkdir()
                        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
                return conformance.registered_law_catalog_inputs(root)

        for source, key, filename in (("corpus", "corpora", "manifest.json"),
                                      ("report", "statutes", "national_300_skeleton_index.json")):
            for bad in (None, "{", [], {}, {key: []}, {key: {}}):
                with self.subTest(source=source, bad=bad), self.assertRaisesRegex(ValueError, filename):
                    render(**{source: bad})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            render('{"corpora": [], "corpora": [{"id": "demo", "title_zh": "示例"}]}')
        with self.assertRaisesRegex(ValueError, "historical_editions"):
            render({**manifest, "historical_editions": {}})

        for key, row in (("corpora", current), ("historical_editions", current), ("statutes", national)):
            for bad in (None, {"title_zh": "缺编号"}, {**row, "title_zh": " "}, {**row, "title_zh": 5}):
                with self.subTest(bucket=key, bad=bad), self.assertRaisesRegex(ValueError, rf"{key}\[1\]"):
                    if key == "statutes":
                        render(report={key: [row, bad]})
                    else:
                        render({**manifest, key: [row, bad]})

        # An empty archive is valid. Collapse only identical pairs, keeping both IDs for one title.
        self.assertEqual(render({"corpora": [current, current], "historical_editions": []}),
                         '(List.flatten [[("demo", "示例"),\n("cn_demo", "示例")]])')

    def test_registered_law_catalog_inputs_loads_manifest_historical_and_national(self) -> None:
        rendered = conformance.registered_law_catalog_inputs()
        self.assertTrue(rendered.startswith("(List.flatten ["))
        self.assertIn('("network_data_security_regulation", "网络数据安全管理条例")', rendered)
        self.assertIn('("legislation_law_2015", "中华人民共和国立法法（2015年修正）")', rendered)
        self.assertIn('("cn_05_064", "中华人民共和国个人信息保护法")', rendered)
        self.assertIn('("company_law", "中华人民共和国公司法")', rendered)
        self.assertIn('("cn_03_007", "中华人民共和国公司法")', rendered)

    def test_committed_anti_bypass_manifest_is_valid_and_covers_audited_in_flight_prs(self) -> None:
        config = conformance.load_transition_config(conformance.ANTI_BYPASS_TRANSITION_MANIFEST)
        self.assertIsNotNone(config)
        assert config is not None
        for excluded in (1856, 2074, 2348):
            self.assertIn(excluded, config["excluded_negative_controls"])
            self.assertNotIn(excluded, config["grandfathered_prs"])
        self.assertEqual(config["expires_on"], "2026-12-28")
        raw = json.loads(conformance.ANTI_BYPASS_TRANSITION_MANIFEST.read_text(encoding="utf-8"))
        paths_map = raw["semantics_paths"]
        self.assertEqual(set(int(k) for k in paths_map), set(config["grandfathered_prs"]))
        for pr_num in (2171, 2172, 2198, 2212, 2213, 2354):
            self.assertIn(pr_num, config["grandfathered_prs"])
            self.assertTrue(paths_map[str(pr_num)])
        for pr_str, paths in paths_map.items():
            self.assertTrue(paths, f"PR #{pr_str} must have non-empty semantics_paths")
            for p in paths:
                self.assertTrue(p.startswith("CnLaw/Semantics/") and p.endswith(".lean"), p)

    def test_anti_bypass_transition_bounds_scope_infra_and_auto_expiry(self) -> None:
        file = "CnLaw/Semantics/Demo.lean"
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self._write_manifest(Path(tmp), {
                "expires_on": "2026-12-28",
                "excluded_negative_controls": [1856, 2074, 2348],
                "grandfathered_prs": [2198],
                "semantics_paths": {"2198": [file]},
            })
            def decision(number, paths, today=date(2026, 12, 17)):
                return conformance.anti_bypass_transition(number, set(paths), today=today, manifest_path=manifest)

            # Frozen topical scope passes, including non-gate topical tests under scripts/tests/.
            self.assertEqual(decision(2198, [file, "scripts/tests/test_topic_demo.py"]), (True, "2026-12-28"))
            self.assertEqual(decision(2198, [file], date(2026, 12, 28)), (True, "2026-12-28"))
            # Auto-expires the day after expires_on.
            self.assertEqual(decision(2198, [file], date(2026, 12, 29)), (False, None))
            # Unlisted PRs, excluded controls, scope expansion, and guarded-infra self-edits fail closed.
            for number, paths in (
                (2199, [file]),
                (None, [file]),
                (1856, [file]),
                (2074, [file]),
                (2348, [file]),
                (2198, ["README.md"]),
                (2198, [file, "CnLaw/Semantics/Extra.lean"]),
                (2198, [file, "scripts/verification/anti_bypass_transition.json"]),
                (2198, [file, "scripts/verification/check_semantics_conformance.py"]),
                (2198, [file, "scripts/check_semantics_conformance.py"]),
                (2198, [file, "scripts/verify_all.py"]),
                (2198, [file, "CnLawNormVerify/Conformance.lean"]),
                (2198, [file, "CnLaw/Kernel/LegalModel.lean"]),
                (2198, [file, ".github/workflows/ci.yml"]),
                (2198, [file, ".agents/skills/lean-cn-law-formalize/SKILL.md"]),
            ):
                with self.subTest(number=number, paths=paths):
                    self.assertEqual(decision(number, paths), (False, None))

    def test_anti_bypass_excluded_pr_does_not_probe_git_diff(self) -> None:
        with patch.object(conformance.subprocess, "check_output", side_effect=AssertionError("unexpected diff")):
            self.assertEqual(conformance.anti_bypass_transition_for_base("HEAD~1", 2348), (False, None))
            self.assertEqual(conformance.anti_bypass_transition_for_base("HEAD~1", 1856), (False, None))
            self.assertEqual(conformance.anti_bypass_transition_for_base("HEAD~1", 999999), (False, None))

    def test_main_passes_anti_bypass_advisory_only_when_active(self) -> None:
        captured_drivers: list[str] = []

        def fake_run(cmd, **kwargs):
            if cmd[:2] == ["git", "show"]:
                return subprocess.CompletedProcess(cmd, 128, stdout=b"")
            if cmd[:3] == ["lake", "env", "lean"]:
                captured_drivers.append(Path(cmd[3]).read_text(encoding="utf-8"))
            return subprocess.CompletedProcess(cmd, 0)

        with (
            patch.object(conformance, "scripts_lean_violations", return_value=[]),
            patch.object(conformance, "changed_modules", return_value=["CnLaw.Semantics.Demo"]),
            patch.object(conformance, "is_grandfathered_pr", return_value=(False, None)),
            patch.object(conformance, "new_gate_transition_for_base", return_value=(False, None)),
            patch.object(conformance, "detect_pr_number", return_value=2198),
            patch.object(conformance.subprocess, "run", side_effect=fake_run),
        ):
            with patch.object(conformance, "anti_bypass_transition_for_base", return_value=(True, "2026-12-28")):
                self.assertEqual(conformance.main(["--base", "HEAD~1"]), 0)
            with patch.object(conformance, "anti_bypass_transition_for_base", return_value=(False, None)):
                self.assertEqual(conformance.main(["--base", "HEAD~1"]), 0)

        self.assertEqual(len(captured_drivers), 2)
        self.assertIn("(antiBypassAdvisory := true)", captured_drivers[0])
        self.assertNotIn("(antiBypassAdvisory := true)", captured_drivers[1])


if __name__ == "__main__":
    unittest.main()
