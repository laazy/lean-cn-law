#!/usr/bin/env python3
"""Cross-platform tests for the Windows Lean build command budget."""

from __future__ import annotations

import subprocess
import sys
import unittest
from contextlib import ExitStack
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import verify  # noqa: E402


def command_units(cmd: list[str]) -> int:
    return len(subprocess.list2cmdline(cmd).encode("utf-16-le")) // 2 + 1


class BuildBatchTests(unittest.TestCase):
    def setUp(self) -> None:
        # Do not change the process-wide os.name (pathlib depends on it).
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.platform = SimpleNamespace(name="nt", environ={})
        stack.enter_context(patch.object(verify, "os", self.platform))
        stack.enter_context(patch.object(verify, "ROOT", PureWindowsPath("C:/Example User/\U0001f600/repo")))
        self.run = stack.enter_context(patch.object(verify, "run_cmd"))

    def assert_batches(self, modules: list[str]) -> list[list[str]]:
        batches = []
        for call in self.run.call_args_list:
            cmd = call.args[0]
            self.assertLessEqual(command_units(cmd), 32767)
            targets = cmd[-1].split(" && lake build ", 1)[1].split()
            self.assertTrue(targets)
            self.assertEqual(cmd, verify.lean_cmd("lake build " + " ".join(targets)))
            batches.append(targets)
        self.assertEqual([target for batch in batches for target in batch], ["cnlaw-audit", *modules])
        return batches

    def test_long_inventory_preserves_every_explicit_target(self) -> None:
        modules = [f"CnLaw.Semantics.CivilCommercial.Contracts.Fixture_{i:04d}" for i in range(844)]
        modules.append("CnLaw.Orphan")
        original = modules.copy()
        self.assertGreater(command_units(verify.lean_cmd("lake build cnlaw-audit " + " ".join(modules))), 32767)
        verify.build_project_modules(modules)
        self.assertGreater(len(self.assert_batches(original)), 1)
        self.assertEqual(modules, original)

    def test_exact_limit_includes_wrapper_utf16_and_nul(self) -> None:
        prefix = verify.lean_cmd("lake build cnlaw-audit")
        serialized = subprocess.list2cmdline(prefix)
        self.assertIn('\\"/mnt/c/Example User/\U0001f600/repo\\"', serialized)
        self.assertEqual(command_units(prefix), len(serialized) + 2)
        target = "M" * (32767 - command_units(prefix) - 1)
        for module, expected in ((target, 1), (target + "M", 2)):
            with self.subTest(extra=len(module) - len(target)):
                self.run.reset_mock()
                verify.build_project_modules([module])
                self.assertEqual(len(self.assert_batches([module])), expected)
                if expected == 1:
                    self.assertEqual(command_units(self.run.call_args.args[0]), 32767)

    def test_single_target_limit_and_overflow(self) -> None:
        target = "M" * (32767 - command_units(verify.lean_cmd("lake build")) - 1)
        verify.build_project_modules([target])
        self.assertEqual(self.assert_batches([target]), [["cnlaw-audit"], [target]])
        self.assertEqual(command_units(self.run.call_args.args[0]), 32767)
        self.run.reset_mock()
        with self.assertRaisesRegex(RuntimeError, "Windows command-line limit"):
            verify.build_project_modules([target + "M"])
        self.run.assert_not_called()

    def test_empty_inventory(self) -> None:
        verify.build_project_modules([])
        self.assertEqual(self.assert_batches([]), [["cnlaw-audit"]])

    def test_failed_batch_stops_later_builds(self) -> None:
        modules = [letter * 17000 for letter in "ABC"]
        self.run.side_effect = ["", RuntimeError("batch failed")]
        with self.assertRaisesRegex(RuntimeError, "batch failed"):
            verify.build_project_modules(modules)
        self.assertEqual(self.run.call_count, 2)
        self.assertEqual(self.run.call_args_list[0].args[0], verify.lean_cmd("lake build cnlaw-audit " + modules[0]))
        self.assertEqual(self.run.call_args_list[1].args[0], verify.lean_cmd("lake build " + modules[1]))

    def test_non_windows_keeps_original_single_command(self) -> None:
        self.platform.name = "posix"
        for modules in ([], ["M" * 40000, "CnLaw.Orphan"]):
            with self.subTest(count=len(modules)):
                self.run.reset_mock()
                verify.build_project_modules(modules)
                self.run.assert_called_once_with(verify.lean_cmd("lake build cnlaw-audit " + " ".join(modules)))

    def test_only_shared_ci_builds_keep_the_worker_path(self) -> None:
        self.platform.name = "posix"
        command = "lake env lean --stdin"
        self.assertEqual(verify.lean_cmd(command)[:2], ["bash", "-lc"])
        self.platform.environ["CNLAW_CI_LAKE"] = "/opt/elan/bin/lake"
        self.assertEqual(verify.lean_cmd(command), ["bash", "-c", command])


class NormVerifyAxiomAuditAndCorpusShardsTests(unittest.TestCase):
    def test_live_normverify_lean_files_include_pairing_comparison_and_generated_leaves(self) -> None:
        rels = {p.relative_to(ROOT).as_posix() for p in verify.normverify_lean_files(ROOT)}
        self.assertIn("CnLawNormVerify.lean", rels)
        self.assertIn("CnLawNormVerify/Pairing.lean", rels)
        self.assertIn("CnLawNormVerify/Comparison.lean", rels)
        self.assertIn("CnLaw/Generated/CivilCommercial/NormVerify.lean", rels)
        root_entry = (ROOT / "CnLawNormVerify.lean").read_text(encoding="utf-8")
        self.assertIn("import CnLawNormVerify.Pairing", root_entry)

    def test_verify_normverify_axiom_audit_isolates_root_main_and_rejects_disallowed_axioms(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "CnLawNormVerify").mkdir(parents=True)
            (root / "CnLaw/Generated/Demo").mkdir(parents=True)
            (root / "CnLaw").mkdir(exist_ok=True)
            (root / "CnLaw/AxiomAudit.lean").write_text("", encoding="utf-8")
            (root / "CnLawNormVerify.lean").write_text("import CnLawNormVerify.Pairing\n", encoding="utf-8")
            (root / "CnLawNormVerify/Pairing.lean").write_text(
                "namespace NormSemanticsPilot\ntheorem t1 : True := True.intro\nend NormSemanticsPilot\n",
                encoding="utf-8",
            )
            (root / "CnLawNormVerify/ToolA.lean").write_text("def main : IO Unit := pure ()\n", encoding="utf-8")
            (root / "CnLawNormVerify/ToolB.lean").write_text("def main : IO Unit := pure ()\n", encoding="utf-8")
            (root / "CnLaw/Generated/Demo/NormVerify.lean").write_text(
                "-- @norm-verify-advisory\ntheorem leaf_ok : True := True.intro\n",
                encoding="utf-8",
            )

            seen_batches: list[list[str]] = []

            def fake_inventory(cmd: str, modules: list[str] | None = None):
                batch = list(modules or [])
                seen_batches.append(batch)
                # Ensure ToolA and ToolB never share a single Lean import batch
                self.assertFalse({"CnLawNormVerify.ToolA", "CnLawNormVerify.ToolB"} <= set(batch))
                thms = []
                if "CnLawNormVerify.Pairing" in batch:
                    thms.append({"name": "NormSemanticsPilot.t1", "module": "CnLawNormVerify.Pairing"})
                if "CnLaw.Generated.Demo.NormVerify" in batch:
                    thms.append({"name": "leaf_ok", "module": "CnLaw.Generated.Demo.NormVerify"})
                return {"theorems": thms, "audited": []}

            good_out = (
                "'NormSemanticsPilot.t1' does not depend on any axioms\n"
                "'leaf_ok' depends on axioms: [propext]\n"
            )
            with (
                patch.object(verify, "build_explicit_targets"),
                patch.object(verify, "run_native_inventory_query", side_effect=fake_inventory),
                patch.object(verify, "lean_file_path", side_effect=lambda p: str(p)),
                patch.object(verify, "run_cmd", return_value=good_out),
            ):
                verify.verify_normverify_axiom_audit(root)
            self.assertEqual(len(seen_batches), 2)

            bad_out = (
                "'NormSemanticsPilot.t1' depends on axioms: [CustomBadAxiom]\n"
                "'leaf_ok' depends on axioms: [propext]\n"
            )
            with (
                patch.object(verify, "build_explicit_targets"),
                patch.object(verify, "run_native_inventory_query", side_effect=fake_inventory),
                patch.object(verify, "lean_file_path", side_effect=lambda p: str(p)),
                patch.object(verify, "run_cmd", return_value=bad_out),
                self.assertRaisesRegex(RuntimeError, "Disallowed axioms"),
            ):
                verify.verify_normverify_axiom_audit(root)


    def test_normverify_audit_keeps_theorems_with_separate_entry_points_isolated(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "CnLawNormVerify"
            folder.mkdir()
            for name in ("ToolA", "ToolB"):
                (folder / f"{name}.lean").write_text(
                    f"def main : IO Unit := pure ()\ntheorem ok{name} : True := True.intro\n",
                    encoding="utf-8",
                )

            def inventory(cmd, modules):
                return {"theorems": [
                    {"module": m, "name": "ok" + m.rsplit(".", 1)[1]} for m in modules
                    if m.startswith("CnLawNormVerify.Tool")
                ]}

            def audit(cmd, *, input_text, display_output):
                tools = [t for t in ("ToolA", "ToolB") if f"import CnLawNormVerify.{t}" in input_text]
                self.assertEqual(len(tools), 1)
                name = "ok" + tools[0]
                self.assertEqual([s for s in input_text.splitlines() if s.startswith("#print")],
                                 [f"#print axioms {name}"])
                if bad and name == "okToolB":
                    return "'okToolB' depends on axioms: [CustomBadAxiom]\n"
                return f"'{name}' does not depend on any axioms\n"

            with (patch.object(verify, "build_explicit_targets"),
                  patch.object(verify, "run_native_inventory_query", side_effect=inventory),
                  patch.object(verify, "run_cmd", side_effect=audit) as runner):
                bad = False
                verify.verify_normverify_axiom_audit(root)
                self.assertEqual(runner.call_count, 2)
                bad = True
                with self.assertRaisesRegex(RuntimeError, "Disallowed axioms"):
                    verify.verify_normverify_axiom_audit(root)


if __name__ == "__main__":
    unittest.main()
