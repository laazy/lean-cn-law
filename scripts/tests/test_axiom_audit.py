#!/usr/bin/env python3
"""Regression tests for complete, fail-closed Lean axiom auditing."""

from __future__ import annotations

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import verify  # noqa: E402


@unittest.skipUnless(shutil.which("lake") or (Path.home() / ".elan/bin/lake").exists(), "Lean toolchain required")
class AxiomAuditSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # The parser now lives in a compiled Lean library module: cold CI has
        # not built the inventory yet when the Python tests are first run.
        subprocess.run(verify.lean_cmd("lake build CnLawNormVerify.Inventory"),
                       cwd=ROOT, check=True)

    def check_source(self, source: str, public: list[str]) -> set[str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "CnLaw").mkdir()
            (root / "CnLaw" / "AxiomAudit.lean").write_text(source, encoding="utf-8")
            command = verify.lean_cmd("lake env lean --stdin")
            with (
                patch.object(verify, "ROOT", root),
                patch.object(verify, "lean_cmd", return_value=command),
                patch("build_skeleton.SEMANTIC_FAULTS", []),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                return verify.verify_axiom_audit_and_fault_decls(public, {})

    def test_commented_commands_do_not_satisfy_coverage(self) -> None:
        sources = (
            "-- #print axioms Example.required\n",
            "/-\n#print axioms Example.required\n-/\n",
            "/- outer\n/- nested -/\n#print axioms Example.required\n-/\n",
        )
        for source in sources:
            with self.subTest(source=source), self.assertRaisesRegex(RuntimeError, "missing"):
                self.check_source(source, ["Example.required"])

    def test_string_contents_do_not_satisfy_coverage(self) -> None:
        source = 'def hint : String := "\n#print axioms Example.required\n"\n'
        # The audit file is deliberately a command manifest, so definitions
        # (and their embedded strings) are rejected rather than interpreted.
        with self.assertRaises(RuntimeError):
            self.check_source(source, ["Example.required"])

    def test_returns_all_active_commands_for_runtime_check(self) -> None:
        source = """import CnLaw
/-
#print axioms Example.commented
-/
#print axioms Example.required -- trailing comment
#print /- explanation -/ axioms Example.extra
"""
        self.assertEqual(
            self.check_source(source, ["Example.required"]),
            {"Example.required", "Example.extra"},
        )

    def test_native_parser_preserves_canonical_identifiers(self) -> None:
        source = """#print axioms Example.α
#print axioms Example.«中文定理»
#print axioms Example.«a.b»
#print axioms Example.a.b
#print axioms _root_.Example.«plain»
"""
        names = {"Example.α", "Example.«中文定理»", "Example.«a.b»", "Example.a.b", "Example.plain"}
        self.assertEqual(self.check_source(source, list(names)), names)


class AxiomAuditOutputTests(unittest.TestCase):
    def test_accepts_canonical_unicode_and_escaped_names(self) -> None:
        names = {"Example.α", "Example.«中文定理»", "Example.«a.b»", "Example.a.b", "Example.«a b'»"}
        output = "\n".join(f"'{name}' does not depend on any axioms" for name in names)
        verify.verify_axiom_output_allowlist(output, names)

    def test_escaped_name_containing_record_separator_requires_exact_inventory_match(self):
        name = "Example.«a' does not depend on any axioms b»"
        record = f"'{name}' depends on axioms: [propext]"
        verify.verify_axiom_output_allowlist(record, {name})
        with self.assertRaises(RuntimeError):
            verify.verify_axiom_output_allowlist(record, {"Example.«a"})
        with self.assertRaisesRegex(RuntimeError, "Disallowed"):
            verify.verify_axiom_output_allowlist(record.replace("propext", "bad"), {name})

    def test_accepts_complete_mixed_records_and_multiline_axioms(self) -> None:
        output = """
'Example.empty' does not depend on any axioms
'Example.logical' depends on axioms: [propext,
 Classical.choice, Quot.sound]
'Example.primed'' depends on axioms: []
"""
        verify.verify_axiom_output_allowlist(
            output, {"Example.empty", "Example.logical", "Example.primed'"}
        )

    def test_accepts_wrapped_list_after_header(self) -> None:
        verify.verify_axiom_output_allowlist(
            "'Example.t' depends on axioms:\n [propext,\n Quot.sound]\n", {"Example.t"}
        )

    def test_empty_or_whitespace_output_is_rejected(self) -> None:
        for output in ("", " \n\t"):
            with self.subTest(output=output), self.assertRaisesRegex(RuntimeError, "missing"):
                verify.verify_axiom_output_allowlist(output, {"Example.required"})

    def test_empty_expected_set_is_rejected(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "no expected declarations"):
            verify.verify_axiom_output_allowlist("", set())

    def test_partial_output_cannot_satisfy_coverage(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "Example.missing"):
            verify.verify_axiom_output_allowlist(
                "'Example.present' does not depend on any axioms\n",
                {"Example.present", "Example.missing"},
            )

    def test_duplicating_one_record_cannot_replace_another(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "Duplicate declaration"):
            verify.verify_axiom_output_allowlist(
                "'Example.present' depends on axioms: [propext]\n" * 2,
                {"Example.present", "Example.missing"},
            )

    def test_wrong_declaration_cannot_replace_expected_one(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "Unexpected declaration"):
            verify.verify_axiom_output_allowlist(
                "'Example.wrong' depends on axioms: [propext]\n", {"Example.required"}
            )

    def test_truncated_and_malformed_records_are_rejected(self) -> None:
        outputs = (
            "'Example.t' depends on axioms: [propext",
            "'Example.t' depends on axioms:",
            "'Example.t' depends on axioms: propext",
            "'Example.t' does not depend on any axiom",
            "'Example.t' depends on axioms: [propext]garbage",
            "'Example.t' depends on axioms: [propext,]",
            "'Example.t' depends on axioms: [,propext]",
            "'Example.t' depends on axioms: [propext,,Quot.sound]",
        )
        for output in outputs:
            with self.subTest(output=output), self.assertRaisesRegex(RuntimeError, "Malformed"):
                verify.verify_axiom_output_allowlist(output, {"Example.t"})

    def test_malformed_tail_cannot_hide_after_complete_coverage(self) -> None:
        output = "'Example.t' does not depend on any axioms\nunrecognized audit record\n"
        with self.assertRaisesRegex(RuntimeError, "Malformed"):
            verify.verify_axiom_output_allowlist(output, {"Example.t"})

    def test_forbidden_axioms_are_rejected_even_in_wrapped_lists(self) -> None:
        for axiom in ("sorryAx", "Lean.ofReduceBool", "Example.customAxiom"):
            with self.subTest(axiom=axiom), self.assertRaisesRegex(RuntimeError, "Disallowed axioms"):
                verify.verify_axiom_output_allowlist(
                    f"'Example.t' depends on axioms: [propext,\n {axiom}, Quot.sound]\n",
                    {"Example.t"},
                )

    def test_active_extra_command_requires_its_own_output(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "Example.extra"):
            verify.verify_axiom_output_allowlist(
                "'Example.public' does not depend on any axioms\n",
                {"Example.public", "Example.extra"},
            )


if __name__ == "__main__":
    unittest.main()
