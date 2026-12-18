#!/usr/bin/env python3
"""Compile real Lean fixtures to test the authoritative theorem inventory."""

from __future__ import annotations

import contextlib
import io
import os
import shlex
import shutil
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath, PureWindowsPath
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import verify  # noqa: E402


@unittest.skipUnless(shutil.which("lake") or (Path.home() / ".elan/bin/lake").exists(), "Lean toolchain required")
class NativeTheoremInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build_log = verify.run_cmd(
            verify.lean_cmd("lake build CnLawNormVerify.Inventory"), display_output=False)
        cls.directory = tempfile.TemporaryDirectory()
        cls.root = Path(cls.directory.name)
        (cls.root / "CnLaw").mkdir()
        cls.module = "InventoryFixture"
        cls.source = cls.root / "InventoryFixture.lean"
        cls.source.write_text("""namespace InventoryOuter
section
theorem
  multiline : True := True.intro
@[simp] theorem α : True := True.intro
theorem «中文定理» : True := True.intro
theorem «a.b» : True := True.intro
theorem a.b : True := True.intro
theorem «a b'» : True := True.intro
theorem «plain» : True := True.intro
theorem _root_.InventoryRoot : True := True.intro
private theorem hidden : True := True.intro
structure Evidence where
  proof : True
def count : Nat → Nat
  | 0 => 0
  | n + 1 => count n + 1
end
end InventoryOuter
""", encoding="utf-8", newline="\r\n")
        cls.expected = {
            "InventoryOuter.multiline", "InventoryOuter.α", "InventoryOuter.«中文定理»",
            "InventoryOuter.«a.b»", "InventoryOuter.a.b", "InventoryOuter.«a b'»",
            "InventoryOuter.plain", "InventoryRoot",
        }
        cls.audit = cls.root / "CnLaw" / "AxiomAudit.lean"
        cls.audit.write_text(
            "\n".join(f"#print axioms {name}" for name in sorted(cls.expected)) + "\n",
            encoding="utf-8",
        )
        cls.compile_source(cls.source)
        cls.orphan = cls.root / "CnLaw" / "Orphan.lean"
        cls.orphan.write_text("theorem Orphan.required : True := True.intro\n", encoding="utf-8")
        cls.compile_source(cls.orphan)

    @classmethod
    def compile_source(cls, path: Path) -> None:
        command = (
            f"lean -R {shlex.quote(verify.lean_file_path(cls.root))} "
            f"-o {shlex.quote(verify.lean_file_path(path.with_suffix('.olean')))} "
            f"{shlex.quote(verify.lean_file_path(path))}"
        )
        with contextlib.redirect_stdout(io.StringIO()):
            verify.run_cmd(verify.lean_cmd(command))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def fixture_runner(self):
        # Put the fixture package before the real project's CnLaw package.
        # Both search roots are explicit. Use the pinned Lean directly.
        return verify.lean_cmd(
            "env LEAN_PATH=" + shlex.quote(verify.lean_file_path(self.root) + ":" +
                verify.lean_file_path(ROOT / ".lake/build/lib/lean")) + " lean -Dlinter.deprecated.module=false --stdin"
        )

    def collect(self, modules=None, *, replays=None, output=None):
        search_path = str(self.root) + os.pathsep + os.environ.get("LEAN_PATH", "")
        command = self.fixture_runner()
        run = verify.run_cmd

        def fixture_query(cmd, **kwargs):
            # setUpClass built the helper once. Replacing *both* commands
            # with the fixture runner would start Lean with empty stdin
            # before every real query. Always execute the query itself.
            if cmd == verify.lean_cmd("lake build CnLawNormVerify.Inventory") and "input_text" not in kwargs:
                return self.build_log
            self.assertIn("input_text", kwargs)
            return run(command, **kwargs)

        with (
            patch.object(verify, "ROOT", self.root),
            patch.dict(os.environ, {"LEAN_PATH": search_path, "CNLAW_NATIVE_INVENTORY": "0"}),
            patch.object(verify, "run_cmd", side_effect=fixture_query),
            contextlib.redirect_stdout(io.StringIO() if output is None else output),
        ):
            return verify.collect_native_theorems(modules or [self.module], replays)

    def test_export_outside_designated_compatibility_modules_is_rejected(self) -> None:
        path = self.root / "UnexpectedExport.lean"
        path.write_text("""
namespace Original
theorem visible : True := True.intro
end Original
namespace Alias
export Original (visible)
end Alias
""", encoding="utf-8")
        self.compile_source(path)
        with self.assertRaisesRegex(RuntimeError, "Command failed"):
            self.collect(["UnexpectedExport"])

    def test_builtin_module_deprecation_preserves_theorem_inventory(self) -> None:
        path = self.root / "DeprecatedFixture.lean"
        path.write_text("""
deprecated_module "Use the successor fixture" (since := "2026-12-14")
theorem stillAudited : True := True.intro
""", encoding="utf-8")
        self.compile_source(path)
        public, _, _ = self.collect(["DeprecatedFixture"])
        self.assertEqual(public, ["stillAudited"])

    def test_scoped_recursion_depth_and_other_options_are_allowed(self) -> None:
        path = self.root / "ScopedOptions.lean"
        path.write_text("""module

set_option pp.universes true
/- set_option maxRecDepth 4096 /- nested comment -/ -/
-- set_option maxRecDepth 4096
def optionText := "set_option maxRecDepth 4096"

set_option pp.universes false in
set_option maxRecDepth 4096 in
example : True := True.intro

section Outer.Inner
set_option maxRecDepth 4096
end Inner
set_option maxRecDepth 4096
end Outer

namespace Outer.Inner
set_option maxRecDepth 4096
end Outer.Inner

set_option pp.universes true in
section
set_option maxRecDepth 4096
end

mutual
  set_option maxRecDepth 4096
  def localValue : Nat := 0
end
""", encoding="utf-8")
        self.compile_source(path)
        public, _, _ = self.collect([self.module, path.stem])
        self.assertEqual(set(public), self.expected)

    def test_module_level_recursion_depth_is_rejected_with_its_source_position(self) -> None:
        cases = {
            "FirstOption": ("set_option maxRecDepth 4096\nexample : True := True.intro\n", 1),
            "LateOption": (
                "def validBeforeOption : Nat := 0\n\nset_option /- comment -/ «maxRecDepth» 4096\n",
                3,
            ),
            "AfterDottedEnd": ("namespace Outer.Inner\nend Outer.Inner\nset_option maxRecDepth 4096\n", 3),
            "AfterInEnd": ("section\nset_option pp.universes true in\nend\nset_option maxRecDepth 4096\n", 4),
        }
        for module, (source, line) in cases.items():
            with self.subTest(module=module):
                path = self.root / f"{module}.lean"
                path.write_text(source, encoding="utf-8", newline="\r\n")
                self.compile_source(path)
                output = io.StringIO()
                with self.assertRaises(RuntimeError):
                    self.collect([self.module, module], output=output)
                self.assertIn(f"{path.name}:{line}:1: module-level set_option maxRecDepth", output.getvalue())

    def test_replay_recursion_depth_is_checked_by_native_inventory(self) -> None:
        path = self.root / "ReplayOption.lean"
        path.write_text(
            "def main : IO UInt32 := pure 0\nset_option maxRecDepth 4096\n", encoding="utf-8",
        )
        self.compile_source(path)
        output = io.StringIO()
        with self.assertRaises(RuntimeError):
            self.collect(replays=[path], output=output)
        self.assertIn(f"{path.name}:2:1: module-level set_option maxRecDepth", output.getvalue())

    def test_audit_manifest_recursion_depth_is_checked_by_native_inventory(self) -> None:
        original = self.audit.read_text(encoding="utf-8")
        try:
            source = "set_option maxRecDepth 4096\n" + original
            self.audit.write_text(source, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                verify.run_cmd(self.fixture_runner(), input_text="import InventoryFixture\n" + source)
            output = io.StringIO()
            with self.assertRaises(RuntimeError):
                self.collect(output=output)
            self.assertIn("AxiomAudit.lean:1:1: module-level set_option maxRecDepth", output.getvalue())
        finally:
            self.audit.write_text(original, encoding="utf-8")

    def test_real_compiled_names_match_explicit_public_theorems(self) -> None:
        public, by_file, audited = self.collect()
        self.assertEqual(set(public), self.expected)
        self.assertEqual(by_file, {"InventoryFixture.lean": self.expected})
        self.assertEqual(audited, self.expected)

    def test_omitted_escaped_theorem_is_rejected(self) -> None:
        original = self.audit.read_text(encoding="utf-8")
        try:
            self.audit.write_text(original.replace("#print axioms InventoryOuter.«a.b»\n", ""), encoding="utf-8")
            public, by_file, audited = self.collect()
            with patch("build_skeleton.SEMANTIC_FAULTS", []), self.assertRaisesRegex(RuntimeError, "missing"):
                verify.verify_axiom_audit_and_fault_decls(public, by_file, audited)
        finally:
            self.audit.write_text(original, encoding="utf-8")

    def test_real_audit_output_matches_canonical_names(self) -> None:
        _, _, audited = self.collect()
        source = "import InventoryFixture\n" + self.audit.read_text(encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            output = verify.run_cmd(self.fixture_runner(), input_text=source)
        verify.verify_axiom_output_allowlist(output, audited)

    def test_module_missing_from_root_imports_is_still_enumerated(self) -> None:
        # The temporary root contains no CnLaw.lean importing this module.
        # Source enumeration and explicit inventory imports still find it.
        (self.root / "CnLaw.lean").write_text("", encoding="utf-8")
        (self.root / "Main.lean").write_text("", encoding="utf-8")
        with patch.object(verify, "ROOT", self.root):
            self.assertIn("CnLaw.Orphan", verify.project_lean_modules())
        public, by_file, audited = self.collect([self.module, "CnLaw.Orphan"])
        self.assertEqual(set(public), self.expected | {"Orphan.required"})
        with patch("build_skeleton.SEMANTIC_FAULTS", []), self.assertRaisesRegex(RuntimeError, "Orphan.required"):
            verify.verify_axiom_audit_and_fault_decls(public, by_file, audited)

    def test_unsupported_command_cannot_be_silently_skipped(self) -> None:
        original = self.source.read_text(encoding="utf-8")
        try:
            self.source.write_text(original + "\nrun_cmd pure ()\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                self.collect()
        finally:
            self.source.write_text(original, encoding="utf-8")

    def test_uncompiled_explicit_theorem_is_not_treated_as_auxiliary(self) -> None:
        original = self.source.read_text(encoding="utf-8")
        try:
            self.source.write_text(original + "\ntheorem Uncompiled : True := True.intro\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                self.collect()
        finally:
            self.source.write_text(original, encoding="utf-8")

    def test_same_identifier_does_not_authorize_an_outdated_command_range(self) -> None:
        path = self.root / "StaleRange.lean"
        original = "theorem stable : True := trivial\n"
        path.write_text(original, encoding="utf-8")
        self.compile_source(path)
        # The file still parses and the identifier is at the same position.
        # The old compiled range now ends inside an unclosed parenthesis.
        path.write_text(original.replace("trivial", "(True.intro)"), encoding="utf-8")
        output = io.StringIO()
        with self.assertRaises(RuntimeError):
            self.collect([path.stem], output=output)
        self.assertIn("Could not parse declaration range for stable", output.getvalue())

    def test_wrapped_theorem_and_attributed_theorem_use_their_own_ranges(self) -> None:
        path = self.root / "Wrapped.lean"
        path.write_text(
            "set_option pp.universes true in\n"
            "theorem wrapped : True := True.intro\n"
            "/-- A declaration with a multibyte name. -/\n"
            "@[simp] theorem «范围» : True := by trivial\n",
            encoding="utf-8", newline="\r\n",
        )
        self.compile_source(path)
        public, _, _ = self.collect([path.stem])
        self.assertEqual(set(public), {"wrapped", "«范围»"})


class NativeInventoryPayloadTests(unittest.TestCase):
    def test_ci_builds_the_inventory_helper_before_loading_it(self):
        with patch.object(verify.sys, "platform", "linux"), patch.dict(verify.os.environ, CNLAW_NATIVE_INVENTORY="1"), \
                patch.object(verify, "run_cmd", side_effect=["/a b/Inventory.so\n", "true"]) as run:
            self.assertIs(verify.run_native_inventory_query("run_cmd pure ()", ["Example"]), True)
            query, check = run.call_args_list
            self.assertIn("+CnLawNormVerify.Inventory:dynlib", query.args[0][-1])
            self.assertIn("--load-dynlib='/a b/Inventory.so'", check.args[0][-1])
            self.assertIn("import Example", check.kwargs["input_text"])
        with patch.object(verify.sys, "platform", "linux"), patch.dict(verify.os.environ, CNLAW_NATIVE_INVENTORY="1"), \
                patch.object(verify, "run_cmd", return_value="unexpected output"):
            with self.assertRaisesRegex(RuntimeError, "shared library"):
                verify.run_native_inventory_query("ignored", ["Example"])

    def test_windows_paths_are_translated_for_wsl(self) -> None:
        self.assertEqual(
            verify.lean_file_path(PureWindowsPath(r"C:\Users\Example User\repo\CnLaw\AxiomAudit.lean"), platform="nt"),
            "/mnt/c/Users/Example User/repo/CnLaw/AxiomAudit.lean",
        )
        self.assertEqual(
            verify.lean_file_path(PurePosixPath("/tmp/audit.lean"), platform="posix"),
            "/tmp/audit.lean",
        )
        with self.assertRaises(RuntimeError):
            verify.lean_file_path(PureWindowsPath(r"\\server\share\audit.lean"), platform="nt")

    def test_missing_or_malformed_inventory_is_rejected(self) -> None:
        payloads = (
            {},
            {"theorems": [], "audited": []},
            {"theorems": [{"name": "Example.t", "module": "Other"}], "audited": []},
            {"theorems": [{"name": "Example.t", "module": "CnLaw.Example"}], "audited": [None]},
        )
        for payload in payloads:
            with self.subTest(payload=payload), patch.object(verify, "run_native_inventory_query", return_value=payload):
                with self.assertRaises(RuntimeError):
                    verify.collect_native_theorems(["CnLaw.Example"])


if __name__ == "__main__":
    unittest.main()
