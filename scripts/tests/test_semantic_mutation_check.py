"""Offline unit tests for scripts/semantic_mutation_check.py.

Covers:
1. Comment/string masking and strict def-vs-theorem scope isolation
2. All 4 structured legal-domain mutation operator families & stratified selection
3. Honest KILLED / SURVIVED / INVALID classification (local & downstream)
4. Report schema validation, deterministic rendering, and offline `--check` sync mode
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import semantic_mutation_check as smc  # noqa: E402


SAMPLE_LEAN = """\
/-! Module doc with fake code: if x < 3 then 10 else 20 && true -/

namespace Demo

inductive Kind where
  | a | b | c | other
  deriving DecidableEq

/-- Docstring with fake operators: m < 3, 100, some 1, && -/
def classify : Kind → Bool
  | .a | .b => true
  | _ => false

def ratePenalty (days fine : Nat) (ok : Bool) : Option Nat :=
  -- Line comment: if days < 99 then some 0 else none
  let label := "days < 3 && fine <= 100"
  let x' := days
  if ok && x' < 34 then
    some ((3 * x' * fine) / 100)
  else
    none

def zeroRule (gain : Nat) : Nat :=
  if gain = 0 then 5_000_000 else 5 * gain

def helperDisplay : IO Unit := do
  IO.println "100 < 200"

theorem rate_anchor :
    ratePenalty 10 1000 true = some 300 ∧ 10 < 34 := by
  decide

lemma classify_a : classify .a = true := by
  decide

example : zeroRule 0 = 5_000_000 ∧ zeroRule 1 = 5 := by
  decide

end Demo
"""


def _make_synthetic_payload() -> dict:
    """Build a valid minimal 8-department benchmark payload for offline schema & sync tests."""
    modules = []
    all_mutants = []
    ops = smc.OPERATOR_ORDER
    for idx, spec in enumerate(smc.BENCHMARK_MODULES):
        op = ops[idx % len(ops)]
        status = "SURVIVED" if idx == 4 else "KILLED"
        kill_stage = "none" if status == "SURVIVED" else ("downstream" if idx == 1 else "local")
        mut = {
            "mutant_id": f"{spec.dept_slug}-01",
            "fingerprint": f"{idx:012x}",
            "decl_name": f"sampleRule{idx}",
            "line": 10 + idx,
            "operator": op,
            "sub_operator": "lt_to_le" if op == "comparison_flip" else (
                "threshold_inc" if op == "threshold_perturb" else (
                    "and_to_or" if op == "guard_branch_swap" else "some_to_none"
                )
            ),
            "original": "<" if op == "comparison_flip" else "10",
            "replacement": "≤" if op == "comparison_flip" else "11",
            "status": status,
            "kill_stage": kill_stage,
            "reason_category": (
                "all_theorems_passed" if status == "SURVIVED" else (
                    "downstream_proof_rejected" if kill_stage == "downstream" else "proof_rejected"
                )
            ),
            "killed_by_declarations": [f"thm_{idx}"] if kill_stage == "local" else [],
            "killed_by_module": "CnLaw/Semantics/Downstream.lean" if kill_stage == "downstream" else None,
            "downstream_checked": ["CnLaw/Semantics/Downstream.lean"] if idx in (1, 4) else [],
            "diagnostic_excerpt": "" if status == "SURVIVED" else "tactic 'decide' proved false",
            "compile_ms": 1200,
        }
        all_mutants.append(mut)
        modules.append(
            {
                "dept_code": spec.dept_code,
                "dept_slug": spec.dept_slug,
                "dept_zh": spec.dept_zh,
                "dept_en": spec.dept_en,
                "statute_zh": spec.statute_zh,
                "statute_en": spec.statute_en,
                "module_rel": spec.module_rel,
                "module_sha256": f"{idx:064x}",
                "baseline_ok": True,
                "baseline_compile_ms": 1000,
                "mutable_defs_count": 3,
                "proof_decls_count": 5,
                "candidates_generated": 4,
                "downstream_importers": ["CnLaw/Semantics/Downstream.lean"] if idx in (1, 4) else [],
                "summary": smc._summarize_records([mut]),
                "mutants": [mut],
            }
        )

    by_op = {
        op: smc._summarize_records([m for m in all_mutants if m["operator"] == op])
        for op in smc.OPERATOR_ORDER
    }
    return {
        "schema_version": smc.SCHEMA_VERSION,
        "lean_version": "Lean (version 4.36.0, test)",
        "git_head": "deadbeef1234",
        "selection_policy": {
            "strategy": "stratified_deterministic",
            "max_mutants_per_module": 24,
            "check_downstream": True,
        },
        "summary": {
            "departments_covered": 8,
            "modules_benchmarked": 8,
            "candidates_generated": 32,
            **smc._summarize_records(all_mutants),
            "by_operator": by_op,
        },
        "modules": modules,
    }


class ScopeIsolationAndMaskingTests(unittest.TestCase):
    def test_mask_preserves_length_newlines_and_prime_identifiers(self) -> None:
        src = 'def f (x\' : Nat) : Nat := -- a < b\n  /- outer /- nested -/ still comment -/\n  let s := "100 < 200"\n  let c := \'<\'\n  x\' + 1\n'
        masked = smc.mask_lean_source(src)
        self.assertEqual(len(masked), len(src))
        self.assertEqual(
            [i for i, ch in enumerate(masked) if ch == "\n"],
            [i for i, ch in enumerate(src) if ch == "\n"],
        )
        self.assertNotIn("nested", masked)
        self.assertNotIn("200", masked)
        self.assertNotIn("<", masked)
        self.assertIn("x'", masked)

    def test_raw_string_decoys_do_not_replace_real_mutation_targets(self) -> None:
        src = (
            'def eligible (n : Nat) : Bool :=\n'
            '  let _note := r##"示例 "#\n'
            'import CnLaw.Decoy\n'
            'def phantom (m : Nat) := m < 99\n'
            '"##\n'
            '  decide (n < 3)\n'
            'theorem boundary : eligible 3 = false := by decide\n'
        )
        decls, mutants = smc.generate_mutants_for_source(src, 'CnLaw/Raw.lean')
        self.assertEqual([d.name for d in decls], ['eligible', 'boundary'])
        self.assertFalse(smc._directly_imports(src, 'CnLaw.Decoy'))
        self.assertEqual({(m.decl_name, m.line) for m in mutants}, {('eligible', 6)})
        self.assertEqual({m.original for m in mutants}, {'<', '3'})
        for m in mutants:
            self.assertEqual(src[m.start_offset:m.end_offset], m.original)

    def test_raw_string_delimiters_and_identifier_boundary(self) -> None:
        for literal in ('r"end\\"', 'r#"" /- -- < 5"#', 'r###"a"##\nb"###'):
            with self.subTest(literal=literal):
                expected = ''.join('\n' if c == '\n' else ' ' for c in literal)
                self.assertEqual(smc.mask_lean_source(literal + ' n < 3'), expected + ' n < 3')
        self.assertEqual(smc.mask_lean_source('bar"a\\"b"'), 'bar' + ' ' * 6)
        self.assertEqual(smc.mask_lean_source('r#"unfinished < 3'), ' ' * 17)

    def test_never_mutates_theorems_lemmas_examples_comments_strings_or_io_helpers(self) -> None:
        decls, mutants = smc.generate_mutants_for_source(SAMPLE_LEAN, "CnLaw/Demo.lean")
        decl_by_name = {d.name: d for d in decls}
        self.assertIn("rate_anchor", decl_by_name)
        self.assertIn("classify_a", decl_by_name)
        self.assertEqual(decl_by_name["rate_anchor"].kind, "theorem")
        self.assertEqual(decl_by_name["classify_a"].kind, "lemma")
        self.assertIsNone(decl_by_name["helperDisplay"].body_start_offset)

        forbidden_ranges = [
            (d.start_offset, d.end_offset)
            for d in decls
            if d.kind not in smc.MUTABLE_DECL_KINDS or d.name == "helperDisplay"
        ]
        self.assertGreater(len(mutants), 0)
        for m in mutants:
            self.assertIn(m.decl_name, {"classify", "ratePenalty", "zeroRule"})
            for lo, hi in forbidden_ranges:
                self.assertFalse(
                    lo <= m.start_offset < hi,
                    f"Mutant {m} illegally touched non-model declaration [{lo}, {hi})",
                )
            # Ensure comments and string literals are never mutated.
            self.assertNotIn("99", m.original)
            self.assertNotIn("200", m.original)

    def test_never_mutates_def_signature_before_body(self) -> None:
        src = (
            "def guarded (n : Nat) (_h : n < 10) : Nat :=\n"
            "  if n < 5 then 1 else 2\n"
        )
        _, mutants = smc.generate_mutants_for_source(src, "CnLaw/Sig.lean")
        for m in mutants:
            self.assertGreaterEqual(m.line, 2, f"Mutated signature on line 1: {m}")
            self.assertNotEqual(m.original, "10")

    def test_proofs_end_mutable_declarations(self) -> None:
        cases = (
            ("theorem", "  theorem test : 10 = 10 := rfl\n", 0),
            ("lemma", "  private lemma test : 10 = 10 := rfl\n", 0),
            ("example", "  example : 10 = 10 := by\n    rfl\n", 0),
            ("example", "  example: 10 = 10 := rfl\n", 0),
            ("example", "  example(n : Nat) : 10 = 10 := rfl\n", 0),
            ("theorem", "  theorem«test» : 10 = 10 := rfl\n", 0),
            ("theorem", "@[simp]theorem test : (10 : Nat) + 0 = 10 := rfl\n", 0),
            ("theorem", "@[simp] theorem test : (10 : Nat) + 0 = 10 := rfl\n", 0),
            ("theorem", "  @[simp]theorem test : (10 : Nat) + 0 = 10 := rfl\n", 0),
            ("theorem", "  @[simp] theorem test : (10 : Nat) + 0 = 10 := rfl\n", 0),
            ("theorem", "  @[simp] private theorem test : (10 : Nat) + 0 = 10 := rfl\n", 0),
            ("theorem", "  @[simp]\n  theorem test : (10 : Nat) + 0 = 10 := rfl\n", 1),
        )
        for def_kind in ("def", "abbrev"):
            for proof_kind, proof, attr_lines in cases:
                with self.subTest(def_kind=def_kind, proof=proof):
                    before = f"{def_kind} x : Nat := 5\n"
                    after = "def y : Nat :=\n  7\n"
                    src = before + proof + after
                    decls, mutants = smc.generate_mutants_for_source(src, "CnLaw/Indented.lean")
                    self.assertEqual([d.kind for d in decls], [def_kind, proof_kind, "def"])
                    x, p, y = decls
                    self.assertEqual((x.name, y.name), ("x", "y"))
                    self.assertEqual((x.end_offset, x.end_line), (len(before), 1))
                    self.assertIsNone(p.body_start_offset)
                    attr_size = sum(len(s) for s in proof.splitlines(keepends=True)[:attr_lines])
                    self.assertEqual(p.start_offset, len(before) + attr_size)
                    self.assertEqual(p.start_line, 2 + attr_lines)
                    self.assertEqual(p.end_offset, len(before + proof))
                    self.assertEqual(y.start_offset, len(before + proof))
                    self.assertEqual(y.start_line, 2 + proof.count("\n"))
                    self.assertEqual(y.end_line, y.start_line + 1)

                    expected = {
                        ("x", "5", "4", before.index("5"), 1),
                        ("x", "5", "6", before.index("5"), 1),
                        ("y", "7", "6", src.rindex("7"), y.end_line),
                        ("y", "7", "8", src.rindex("7"), y.end_line),
                    }
                    self.assertEqual(len(mutants), len(expected))
                    self.assertEqual(
                        {(m.decl_name, m.original, m.replacement, m.start_offset, m.line)
                         for m in mutants},
                        expected,
                    )
                    for m in mutants:
                        self.assertEqual(m.end_offset, m.start_offset + 1)
                        self.assertEqual(src[m.start_offset:m.end_offset], m.original)

    def test_indented_definitions_do_not_expand_mutation_scope(self) -> None:
        src = (
            "  def hidden : Nat := 9\n"
            "  abbrev hiddenAlias : Nat := 11\n"
            "  theorem test : 10 = 10 := rfl\n"
        )
        decls, mutants = smc.generate_mutants_for_source(src, "CnLaw/Indented.lean")
        self.assertEqual([d.kind for d in decls], ["theorem"])
        self.assertEqual(mutants, [])

    def test_indented_proof_prefix_identifiers_are_not_boundaries(self) -> None:
        for name in ("theorem'", "lemma?", "example!", "theorem.foo", "theorem℘"):
            with self.subTest(name=name):
                src = (
                    f"def {name} (x : Nat) : Nat := x\n"
                    "def x : Nat :=\n"
                    f"  {name} 42\n"
                )
                decls, mutants = smc.generate_mutants_for_source(src, "CnLaw/Indented.lean")
                self.assertEqual([d.kind for d in decls], ["def", "def"])
                self.assertEqual(decls[1].end_line, 3)
                pos = src.index("42")
                self.assertEqual(len(mutants), 2)
                self.assertEqual(
                    {(m.decl_name, m.original, m.replacement,
                      m.start_offset, m.end_offset, m.line) for m in mutants},
                    {("x", "42", replacement, pos, pos + 2, 3)
                     for replacement in ("41", "43")},
                )

class RunCmdBoundaryTests(unittest.TestCase):
    def test_local_and_downstream_command_vs_proof(self) -> None:
        model = ("import Lean\nopen Lean Elab Command\nnamespace Toy\n"
                 "def below (n : Nat) := decide (n < 7)\n")
        for command, body in (
            (True, 'theorem Anchor : True := True.intro\n'
                   '  run_cmd if below 7 then throwError "gate failed"\n'),
            (False, "theorem Anchor : below 7 = false := by\n  decide\n"),
        ):
            decls, mutants = smc.generate_mutants_for_source(model + body + "end Toy\n", "Toy.lean")
            mutant = next(m for m in mutants if m.operator == "comparison_flip")
            self.assertEqual((mutant.original, mutant.replacement), ("<", "≤"))
            downstream = smc.parse_declarations("import Toy\nopen Lean Elab Command Toy\n" + body)
            message = "gate failed" if command else "tactic 'decide' proved that the proposition is false"
            with self.subTest(command=command, stage="local"):
                result = smc.classify_compile_result(
                    1, f"/tmp/Mutant.lean:6:3: error: {message}", mutant, decls,
                )
                self.assertEqual(result[:4], (
                    ("INVALID", "none", "other_def_elaboration_error", []) if command
                    else ("KILLED", "local", "proof_rejected", ["Anchor"])
                ))
            with self.subTest(command=command, stage="downstream"):
                result = smc.classify_compile_result(
                    0, "", mutant, decls, killed_downstream_rel="Consumer.lean",
                    downstream_output=f"Consumer.lean:4:3: error: {message}",
                    downstream_declarations=downstream,
                )
                self.assertEqual(result[:4], (
                    ("INVALID", "none", "downstream_syntax_or_elab_error", []) if command
                    else ("KILLED", "downstream", "downstream_proof_rejected", ["Anchor"])
                ))

    def test_run_cmd_identifier_prefixes_are_not_boundaries(self) -> None:
        for name in ("run_cmd'", "run_cmd.foo", "run_cmd?", "run_cmd!", "run_cmd₂", "run_cmd℘"):
            with self.subTest(name=name):
                decls = smc.parse_declarations(f"theorem Anchor : True :=\n  {name}\n")
                self.assertEqual([(d.name, d.end_line) for d in decls], [("Anchor", 2)])


class ArrayLiteralBoundaryTests(unittest.TestCase):
    def test_array_proof_rejection_is_killed(self) -> None:
        for prefix, column in (("#[", 28), ("#v[", 29)):
            with self.subTest(prefix=prefix):
                source = ("namespace Toy\n"
                          "def below (n : Nat) := decide (n < 7)\n"
                          f"theorem OnLine : {prefix}below 7][0]! = false :=\n"
                          f"  {prefix}below 7] |> fun _ => by decide\nend Toy\n")
                decls, mutants = smc.generate_mutants_for_source(source, "Toy.lean")
                mutant = next(m for m in mutants if m.operator == "comparison_flip")
                result = smc.classify_compile_result(
                    1, f"/tmp/Mutant.lean:4:{column}: error: Tactic `decide` proved that the proposition is false",
                    mutant, decls,
                )
                self.assertEqual(result[:4], ("KILLED", "local", "proof_rejected", ["OnLine"]))

    def test_array_def_keeps_mutations_and_hash_commands_remain_barriers(self) -> None:
        for prefix in ("#[", "#v["):
            for command in ("#guard true", "#customCheck"):
                with self.subTest(prefix=prefix, command=command):
                    source = ("def below (n : Nat) : Bool :=\n"
                              f"  {prefix}decide (n < 7)][0]!\n"
                              f"  {command}\n")
                    decls, mutants = smc.generate_mutants_for_source(source, "Toy.lean")
                    self.assertEqual([(d.name, d.end_line) for d in decls], [("below", 2)])
                    self.assertIn(("below", "<", "≤"),
                                  {(m.decl_name, m.original, m.replacement) for m in mutants})


class MutationOperatorTests(unittest.TestCase):
    def test_all_four_operator_families_generated_on_sample(self) -> None:
        _, mutants = smc.generate_mutants_for_source(SAMPLE_LEAN, "CnLaw/Demo.lean")
        ops = {m.operator for m in mutants}
        self.assertEqual(ops, set(smc.OPERATOR_ORDER))

        sub_ops = {(m.decl_name, m.operator, m.sub_operator, m.original, m.replacement) for m in mutants}
        # comparison_flip
        self.assertIn(("ratePenalty", "comparison_flip", "lt_to_le", "<", "≤"), sub_ops)
        # threshold_perturb (pct_shift, zero_to_one, large underscore format)
        self.assertIn(("ratePenalty", "threshold_perturb", "pct_shift", "3", "4"), sub_ops)
        self.assertIn(("zeroRule", "threshold_perturb", "zero_to_one", "0", "1"), sub_ops)
        self.assertIn(("zeroRule", "threshold_perturb", "threshold_inc", "5_000_000", "5_000_001"), sub_ops)
        self.assertIn(("zeroRule", "threshold_perturb", "threshold_dec", "5_000_000", "4_999_999"), sub_ops)
        # guard_branch_swap
        self.assertIn(("ratePenalty", "guard_branch_swap", "and_to_or", "&&", "||"), sub_ops)
        self.assertTrue(
            any(m.decl_name == "zeroRule" and m.sub_operator == "if_branch_swap" for m in mutants)
        )
        # option_branch_omit (some_to_none, or_pattern_drop, match_arm_collapse)
        self.assertIn(("ratePenalty", "option_branch_omit", "some_to_none", "some ((3 * x' * fine) / 100)", "none"), sub_ops)
        self.assertTrue(
            any(m.decl_name == "classify" and m.sub_operator == "or_pattern_drop" for m in mutants)
        )
        self.assertIn(("classify", "option_branch_omit", "match_arm_collapse", "true", "false"), sub_ops)

    def test_zero_to_one_ignores_arrows_and_assignments(self) -> None:
        src = (
            "def f : List Nat → Nat\n"
            "  | [] => 0\n"
            "  | x :: xs => x + f xs\n"
            "def g : Nat := 0\n"
        )
        _, mutants = smc.generate_mutants_for_source(src, "CnLaw/Zero.lean")
        self.assertFalse(any(m.sub_operator == "zero_to_one" for m in mutants))

    def test_tuple_projections_are_not_mutated_as_thresholds(self) -> None:
        src = "def fstPlus (p : Nat × Nat) : Nat := p.1 + p.2\n"
        _, mutants = smc.generate_mutants_for_source(src, "CnLaw/Tuple.lean")
        self.assertEqual(mutants, [])

    def test_apply_mutant_is_pure_and_reversible(self) -> None:
        _, mutants = smc.generate_mutants_for_source(SAMPLE_LEAN, "CnLaw/Demo.lean")
        for m in mutants:
            mutated = smc.apply_mutant(SAMPLE_LEAN, m)
            self.assertNotEqual(mutated, SAMPLE_LEAN)
            # Applying to a corrupted source raises ValueError.
            with self.assertRaises(ValueError):
                smc.apply_mutant(" " * len(SAMPLE_LEAN), m)

    def test_stratified_selection_is_deterministic_and_balanced(self) -> None:
        _, candidates = smc.generate_mutants_for_source(SAMPLE_LEAN, "CnLaw/Demo.lean")
        sel_a = smc.select_stratified_mutants(candidates, 8, id_prefix="demo")
        sel_b = smc.select_stratified_mutants(candidates, 8, id_prefix="demo")
        self.assertEqual(sel_a, sel_b)
        self.assertEqual(len(sel_a), 8)
        self.assertEqual({m.operator for m in sel_a}, set(smc.OPERATOR_ORDER))
        self.assertEqual([m.mutant_id for m in sel_a], [f"demo-{i:02d}" for i in range(1, 9)])


class DownstreamDiscoveryTests(unittest.TestCase):
    def test_missing_import_avoids_lexing_but_candidates_are_checked(self):
        with patch.object(smc, "mask_lean_source", wraps=smc.mask_lean_source) as mask:
            self.assertFalse(smc._directly_imports("import Other", "Target"))
            mask.assert_not_called()
            self.assertFalse(smc._directly_imports("-- import Target", "Target"))
            self.assertTrue(smc._directly_imports("import /- Other -/ Target", "Target"))
            self.assertEqual(mask.call_count, 2)

    def test_real_bridge_uses_generated_witness_entry(self) -> None:
        self.assertEqual(
            smc.discover_direct_importers("CnLaw/Semantics/Shared/StatutoryTimePeriodBridge.lean"),
            ["CnLaw/Generated/CivilCommercial/NormVerify.lean"],
        )

    def test_fragment_body_is_checked_through_generated_entry(self) -> None:
        fragment = (ROOT / "scripts/norm_verify_witnesses.lean").read_text(encoding="utf-8")
        generated = (ROOT / "CnLaw/Generated/CivilCommercial/NormVerify.lean").read_text(encoding="utf-8")
        self.assertIn(generated[generated.index("section\n"):], fragment)
        self.assertIn("def NormSemanticsPilot.civilCode", generated)
        self.assertNotIn("def NormSemanticsPilot.civilCode", fragment)

    def test_direct_imports_ignore_decoys_and_keep_existing_order(self) -> None:
        module = "CnLaw.Semantics.Target"
        direct = f"import {module}\n"
        files = {
            "CnLaw/Semantics/Target.lean": direct,
            "CnLaw/Semantics/B.lean": f"import Std {module} -- comment\n",
            "CnLaw/Semantics/A.lean": f"import /- comment -/ {module}\n",
            "CnLaw/Findings/F.lean": direct,
            "CnLaw/Generated/G.lean": direct,
            "CnLaw/Examples/E.lean": direct,
            "CnLaw/Kernel/K.lean": direct,
            "CnLawNormVerify/N.lean": direct,
            "scripts/judgments/witness.lean": direct,
            "CnLaw/Semantics/Comments.lean": f"/- outer /- nested -/\n{direct}-/\n-- {direct}",
            "CnLaw/Semantics/String.lean": f'def text := "\n{direct}"\n',
            "CnLaw/Semantics/Prefix.lean": f"import {module}Extra\nimport {module}.Child\nimport {module}'\n",
            "CnLaw/Semantics/Transitive.lean": "import CnLaw.Semantics.A\n",
            "CnLaw.lean": direct,
            "CnLawNormVerify.lean": direct,
            "CnLaw/Generated/.cache/Copy.lean": direct,
            "CnLaw/Semantics/__pycache__/Copy.lean": direct,
            ".lake/build/Copy.lean": direct,
            "docs/Example.lean": direct,
            "scripts/unrelated.lean": direct,
            "scripts/norm_verify_witnesses.lean": direct,
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for rel, source in files.items():
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding="utf-8")
            expected = [
                "CnLaw/Semantics/A.lean", "CnLaw/Semantics/B.lean", "CnLaw/Findings/F.lean",
                "CnLaw/Examples/E.lean", "CnLaw/Generated/G.lean", "CnLaw/Kernel/K.lean",
                "CnLawNormVerify/N.lean", "scripts/judgments/witness.lean",
            ]
            self.assertEqual(smc.discover_direct_importers("CnLaw/Semantics/Target.lean", root), expected)
            self.assertEqual(smc.discover_direct_importers("CnLaw/Semantics/Target.lean", root), expected)

    def test_real_normverify_and_judgment_consumers(self) -> None:
        cases = (
            ("CnLaw/Semantics/Shared/ActionVocabulary.lean", "CnLawNormVerify/Conformance.lean"),
            ("CnLaw/Semantics/Social/LaborContract/Basic.lean", "scripts/judgments/guiding_cases_labor_and_time_effect.lean"),
        )
        for module, consumer in cases:
            with self.subTest(module=module):
                self.assertIn(consumer, smc.discover_direct_importers(module))

    def test_real_dry_run_reports_plan_and_fragment_without_compiling(self) -> None:
        with tempfile.TemporaryDirectory() as td, patch.object(smc, "_run_isolated_lean_compile") as compile_lean:
            out = Path(td) / "dry-run.json"
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                rc = smc.main([
                    "--file", "CnLaw/Semantics/Shared/StatutoryTimePeriodBridge.lean",
                    "--dry-run", "--check-downstream", "--json-out", str(out),
                ])
            self.assertEqual(rc, 0)
            compile_lean.assert_not_called()
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["downstream_importers"], ["CnLaw/Generated/CivilCommercial/NormVerify.lean"])
            self.assertEqual(payload["downstream_unchecked_sources"], ["scripts/norm_verify_witnesses.lean"])
            self.assertNotIn("baseline_ok", payload)
            self.assertIn("Not compiled independently", stdout.getvalue())
            self.assertIn("no witness main execution", stdout.getvalue())


class ClassificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.decls, self.mutants = smc.generate_mutants_for_source(SAMPLE_LEAN, "CnLaw/Demo.lean")
        self.rate_mut = next(m for m in self.mutants if m.decl_name == "ratePenalty" and m.operator == "comparison_flip")
        self.thm_line = next(d.start_line for d in self.decls if d.name == "rate_anchor")

    def test_classify_survived(self) -> None:
        status, stage, reason, decls, excerpt = smc.classify_compile_result(
            0, "", self.rate_mut, self.decls
        )
        self.assertEqual((status, stage, reason, decls, excerpt), ("SURVIVED", "none", "all_theorems_passed", [], ""))

    def test_classify_killed_local_theorem(self) -> None:
        out = f"/tmp/Mutant.lean:{self.thm_line + 1}:2: error: tactic 'decide' proved that the proposition is false\n"
        status, stage, reason, decls, excerpt = smc.classify_compile_result(
            1, out, self.rate_mut, self.decls
        )
        self.assertEqual(status, "KILLED")
        self.assertEqual(stage, "local")
        self.assertEqual(reason, "proof_rejected")
        self.assertEqual(decls, ["rate_anchor"])
        self.assertIn("decide", excerpt)

    def test_stdin_proof_rejection_and_existing_invalid_boundaries(self) -> None:
        source = "namespace Toy\ndef below (n : Nat) := decide (n < 7)\ntheorem Seven : below 7 = false := by decide\nend Toy\n"
        decls, mutants = smc.generate_mutants_for_source(source, "CnLaw/Toy.lean")
        mutant = next(m for m in mutants if m.original == "<" and m.replacement == "≤")
        proof = "<stdin>:3:38: error: Tactic `decide` proved that the proposition is false"
        tagged = proof.replace("error:", "error(lean.typeMismatch):")
        for output in (proof, tagged, proof + "\n" + tagged):
            with self.subTest(output=output):
                result = smc.classify_compile_result(1, output, mutant, decls)
                self.assertEqual(result[:4], ("KILLED", "local", "proof_rejected", ["Seven"]))
        cases = (
            (1, proof.replace(":3:38:", ":2:38:"), "def_elaboration_or_syntax_error"),
            (1, proof.replace(":3:38:", ":99:38:"), "other_def_elaboration_error"),
            (1, proof + "\n<stdin>:2:5: error: type mismatch", "def_elaboration_or_syntax_error"),
            (1, proof + "\n<stdin>:3:5: error: expected token", "def_elaboration_or_syntax_error"),
            (1, proof + "\nobject file does not exist", "environment_error"),
            (1, proof + "\nmaximum recursion depth has been reached", "resource_limit"),
            (124, proof, "timeout"),
            (137, proof, "environment_error"),
        )
        for rc, output, reason in cases:
            with self.subTest(rc=rc, output=output):
                self.assertEqual(smc.classify_compile_result(rc, output, mutant, decls)[:4],
                                 ("INVALID", "none", reason, []))
        shifted = proof.replace(":3:38:", ":4:38:")
        self.assertEqual(smc.classify_compile_result(1, shifted, mutant, decls, line_delta=1)[:4],
                         ("KILLED", "local", "proof_rejected", ["Seven"]))

    def test_stdin_source_must_be_exact_and_unmixed(self) -> None:
        proof = f"<stdin>:{self.thm_line}:2: error: type mismatch"
        for path in ("stdin", "./<stdin>", "/tmp/<stdin>", "<stdin>.lean",
                     "<stdin>/Mutant.lean", "<other>/CnLaw/Demo.lean", "CnLaw/Unrelated.lean",
                     "/tmp/Mutant.lean", "CnLaw/Demo.lean"):
            other = proof.replace("<stdin>", path)
            outputs = [proof + "\n" + other, other + "\n" + proof]
            if path not in ("/tmp/Mutant.lean", "CnLaw/Demo.lean"):
                outputs.append(other)
            for output in outputs:
                with self.subTest(output=output):
                    self.assertEqual(smc.classify_compile_result(1, output, self.rate_mut, self.decls)[:4],
                                     ("INVALID", "none", "unknown_compile_failure", []))
        downstream = proof.replace("<stdin>", "CnLaw/Downstream.lean")
        for output in (proof, proof.replace("<stdin>", "<stdin>/CnLaw/Downstream.lean"),
                       proof + "\n" + downstream, downstream + "\n" + proof):
            with self.subTest(downstream=output):
                result = smc.classify_compile_result(
                    0, "", self.rate_mut, self.decls, killed_downstream_rel="CnLaw/Downstream.lean",
                    downstream_output=output, downstream_declarations=self.decls,
                )
                self.assertEqual(result[:4], ("INVALID", "none", "downstream_unknown_compile_failure", []))

    def test_file_compilation_never_accepts_stdin_diagnostics(self) -> None:
        for path, expected in (("<stdin>", "INVALID"), ("/tmp/Mutant.lean", "KILLED"),
                               ("CnLaw/Demo.lean", "KILLED")):
            output = f"{path}:{self.thm_line}:2: error: type mismatch"
            with self.subTest(path=path), patch.object(
                smc, "_run_isolated_lean_compile", return_value=(1, output, None, "", []),
            ):
                record = smc._evaluate_one_mutant(
                    SAMPLE_LEAN, self.rate_mut, self.decls, root=ROOT, timeout_sec=90, downstream_rels=[],
                )
                self.assertEqual(record["status"], expected)
                if expected == "INVALID":
                    self.assertEqual(record["reason_category"], "unknown_compile_failure")
                    self.assertEqual(record["killed_by_declarations"], [])

    def test_classify_killed_downstream(self) -> None:
        status, stage, reason, decls, excerpt = smc.classify_compile_result(
            0,
            "",
            self.rate_mut,
            self.decls,
            killed_downstream_rel="CnLaw/Downstream.lean",
            downstream_output=f"CnLaw/Downstream.lean:{self.thm_line + 1}:2: error: omega could not prove the goal\n",
            downstream_declarations=self.decls,
        )
        self.assertEqual(status, "KILLED")
        self.assertEqual(stage, "downstream")
        self.assertEqual(reason, "downstream_proof_rejected")
        self.assertEqual(decls, ["rate_anchor"])
        self.assertIn("omega", excerpt)

    def test_missing_lake_is_not_a_downstream_proof_rejection(self) -> None:
        result = smc.classify_compile_result(
            0, "", self.rate_mut, self.decls,
            killed_downstream_rel="CnLaw/Downstream.lean",
            downstream_output="bash: line 1: lake: command not found\n",
        )
        self.assertEqual(result[:3], ("INVALID", "none", "downstream_environment_error"))

    def test_classify_invalid_when_error_inside_mutated_def(self) -> None:
        out = f"/tmp/Mutant.lean:{self.rate_mut.line}:4: error: type mismatch\n"
        status, stage, reason, decls, _ = smc.classify_compile_result(
            1, out, self.rate_mut, self.decls
        )
        self.assertEqual(status, "INVALID")
        self.assertEqual(stage, "none")
        self.assertEqual(reason, "def_elaboration_or_syntax_error")
        self.assertEqual(decls, [])

    def test_classify_invalid_on_syntax_error_or_timeout(self) -> None:
        out = f"/tmp/Mutant.lean:{self.thm_line}:1: error: expected token\n"
        status, _, _, _, _ = smc.classify_compile_result(1, out, self.rate_mut, self.decls)
        self.assertEqual(status, "INVALID")

        status_t, _, reason_t, _, _ = smc.classify_compile_result(124, "timeout", self.rate_mut, self.decls)
        self.assertEqual(status_t, "INVALID")
        self.assertEqual(reason_t, "timeout")

    def test_classify_downstream_missing_olean_as_invalid_never_killed(self) -> None:
        status, stage, reason, _, _ = smc.classify_compile_result(
            0,
            "",
            self.rate_mut,
            self.decls,
            killed_downstream_rel="CnLaw/Downstream.lean",
            downstream_output=(
                "CnLaw/Downstream.lean:1:0: error: object file "
                "'/tmp/x/olean/CnLaw/Kernel/Basic.olean' of module CnLaw.Kernel.Basic does not exist\n"
            ),
        )
        self.assertEqual(status, "INVALID")
        self.assertEqual(stage, "none")
        self.assertEqual(reason, "downstream_environment_error")

    def test_downstream_errors_require_matching_proof_owners(self) -> None:
        proof = f"CnLaw/Downstream.lean:{self.thm_line + 1}:2: error: type mismatch\n"
        definition = f"CnLaw/Downstream.lean:{self.rate_mut.line}:2: error: type mismatch\n"
        cases = (
            ("", "downstream_unknown_compile_failure"),
            ("lean crashed", "downstream_unknown_compile_failure"),
            ("timeout", "downstream_timeout"),
            (definition, "downstream_syntax_or_elab_error"),
            (proof + definition, "downstream_syntax_or_elab_error"),
            ("CnLaw/Downstream.lean:9999:0: error: type mismatch", "downstream_syntax_or_elab_error"),
            (proof.replace("Downstream.lean", "Unrelated.lean"), "downstream_unknown_compile_failure"),
            (proof.replace("type mismatch", "unknown identifier 'missing'"), "downstream_syntax_or_elab_error"),
            (proof.replace("type mismatch", "(deterministic) timeout at 'isDefEq'"), "downstream_resource_limit"),
        )
        for output, reason in cases:
            with self.subTest(output=output):
                result = smc.classify_compile_result(
                    0, "", self.rate_mut, self.decls, killed_downstream_rel="CnLaw/Downstream.lean",
                    downstream_output=output, downstream_declarations=self.decls,
                )
                self.assertEqual(result[:4], ("INVALID", "none", reason, []))
        unmapped = smc.classify_compile_result(
            0, "", self.rate_mut, self.decls, killed_downstream_rel="CnLaw/Downstream.lean",
            downstream_output=proof,
        )
        self.assertEqual(unmapped[:3], ("INVALID", "none", "downstream_unknown_compile_failure"))

    def test_downstream_all_proof_kinds_and_absolute_path(self) -> None:
        proofs = [d for d in self.decls if d.kind in smc.PROOF_DECL_KINDS]
        output = "\n".join(f"/tmp/repo/CnLaw/Downstream.lean:{d.start_line}:2: error: type mismatch" for d in proofs)
        result = smc.classify_compile_result(
            0, "", self.rate_mut, self.decls, killed_downstream_rel="CnLaw/Downstream.lean",
            downstream_output=output, downstream_declarations=self.decls,
        )
        self.assertEqual(result[:3], ("KILLED", "downstream", "downstream_proof_rejected"))
        self.assertEqual(result[3], [d.name for d in proofs])

    def test_commands_and_indented_defs_are_not_previous_proof_failures(self) -> None:
        for command in ("#guard false", "  #guard false", "#customCheck false", "  def helper : Nat := true"):
            with self.subTest(command=command):
                source = f"import CnLaw.Semantics.Target\ntheorem intact : True := by trivial\n{command}\n"
                declarations = smc.parse_declarations(source)
                self.assertEqual([(d.name, d.end_line) for d in declarations], [("intact", 2)])
                for downstream in (False, True):
                    with self.subTest(downstream=downstream):
                        if downstream:
                            result = smc.classify_compile_result(
                                0, "", self.rate_mut, self.decls, killed_downstream_rel="CnLaw/Consumer.lean",
                                downstream_output="CnLaw/Consumer.lean:3:0: error: expression did not evaluate to true",
                                downstream_declarations=declarations,
                            )
                        else:
                            result = smc.classify_compile_result(
                                1, "/tmp/Mutant.lean:3:0: error: expression did not evaluate to true",
                                self.rate_mut, declarations,
                            )
                        self.assertEqual(result[:2], ("INVALID", "none"))
                        self.assertEqual(result[3], [])

    def test_local_environment_resource_and_mixed_errors_are_invalid(self) -> None:
        proof = f"/tmp/Mutant.lean:{self.thm_line + 1}:2: error: type mismatch\n"
        other_def = next(d for d in self.decls if d.name == "zeroRule")
        cases = (
            ("bash: line 1: lake: command not found", "environment_error", []),
            (proof.replace("type mismatch", "maximum recursion depth has been reached"), "resource_limit", []),
            (proof.replace("/tmp/Mutant.lean", "CnLaw/Unrelated.lean"), "unknown_compile_failure", []),
            ("lean crashed", "unknown_compile_failure", []),
            (proof + f"/tmp/Mutant.lean:{other_def.start_line}:2: error: type mismatch\n",
             "other_def_elaboration_error", ["rate_anchor"]),
        )
        for output, reason, declarations in cases:
            with self.subTest(reason=reason):
                result = smc.classify_compile_result(1, output, self.rate_mut, self.decls)
                self.assertEqual(result[:4], ("INVALID", "none", reason, declarations))
        for returncode in (-9, 137, 139):
            with self.subTest(returncode=returncode):
                result = smc.classify_compile_result(returncode, proof, self.rate_mut, self.decls)
                self.assertEqual(result[:4], ("INVALID", "none", "environment_error", []))

    def test_tagged_proof_diagnostics_preserve_kills_and_excerpt(self) -> None:
        for downstream in (False, True):
            path = "CnLaw/Consumer.lean" if downstream else "/tmp/Mutant.lean"
            tagged = f"{path}:{self.thm_line}:2: error(lean.typeMismatch): type mismatch\n"
            plain = f"{path}:{self.thm_line}:2: error: unsolved goals\n"
            for output in (tagged, tagged + plain):
                with self.subTest(downstream=downstream, output=output):
                    result = smc.classify_compile_result(
                        0 if downstream else 1, "" if downstream else output,
                        self.rate_mut, self.decls,
                        killed_downstream_rel=path if downstream else None,
                        downstream_output=output if downstream else "",
                        downstream_declarations=self.decls if downstream else None,
                    )
                    self.assertEqual(result[:4], (
                        "KILLED", "downstream" if downstream else "local",
                        "downstream_proof_rejected" if downstream else "proof_rejected", ["rate_anchor"],
                    ))
                    self.assertEqual(result[4], "type mismatch")

    def test_mixed_tagged_definition_errors_never_count_as_kills(self) -> None:
        other_def = next(d for d in self.decls if d.name == "zeroRule")
        for downstream in (False, True):
            path = "CnLaw/Consumer.lean" if downstream else "/tmp/Mutant.lean"
            proof = f"{path}:{self.thm_line}:2: error: unsolved goals\n"
            for code, message in (("lean.typeMismatch", "type mismatch"),
                                  ("lean.unknownIdentifier", "Unknown identifier `missing`")):
                definition = f"{path}:{other_def.start_line}:2: error({code}): {message}\n"
                for output in (proof + definition, definition + proof):
                    with self.subTest(downstream=downstream, code=code, output=output):
                        result = smc.classify_compile_result(
                            0 if downstream else 1, "" if downstream else output,
                            self.rate_mut, self.decls,
                            killed_downstream_rel=path if downstream else None,
                            downstream_output=output if downstream else "",
                            downstream_declarations=self.decls if downstream else None,
                        )
                        self.assertEqual(result[:2], ("INVALID", "none"))
                        if code == "lean.typeMismatch":
                            self.assertEqual(result[2], "downstream_syntax_or_elab_error" if downstream
                                             else "other_def_elaboration_error")


class DownstreamExecutionTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.module = "CnLaw/Semantics/Target.lean"
        self.plan = ["CnLaw/Generated/A.lean", "CnLawNormVerify/B.lean"]
        for rel, source in [(self.module, SAMPLE_LEAN)] + [
            (rel, "import CnLaw.Semantics.Target\ntheorem anchor : True := by trivial\n")
            for rel in self.plan
        ]:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8", newline="\n")

    def _run_module(self, **kwargs) -> dict:
        return smc.run_module_mutation(
            self.module, root=self.root, max_mutants=1, jobs=1, check_downstream=True, **kwargs,
        )

    def test_baseline_and_survivor_must_complete_the_same_plan(self) -> None:
        with patch.object(smc, "_run_isolated_lean_compile", return_value=(0, "", None, "", self.plan)) as compile_lean:
            result = self._run_module()
        self.assertEqual(compile_lean.call_count, 2)
        baseline, mutant = compile_lean.call_args_list
        self.assertEqual(baseline.args[0], SAMPLE_LEAN)
        self.assertNotEqual(mutant.args[0], SAMPLE_LEAN)
        for call in (baseline, mutant):
            self.assertEqual(call.kwargs["module_rel"], self.module)
            self.assertEqual(call.kwargs["downstream_rels"], self.plan)
        self.assertEqual(result["baseline_downstream_checked"], self.plan)
        self.assertEqual(result["mutants"][0]["status"], "SURVIVED")
        self.assertEqual(result["mutants"][0]["downstream_checked"], self.plan)

    def test_unhealthy_or_incomplete_baseline_never_evaluates_mutants(self) -> None:
        cases = (
            (127, "lake: command not found", None, "", []),
            (0, "", self.plan[0], f"{self.plan[0]}:2:0: error: type mismatch", self.plan[:1]),
            (0, "", self.plan[0], "timeout", self.plan[:1]),
            (0, "", None, "", []),
            (0, "", None, "", self.plan[:1]),
            (0, "", None, "", self.plan[::-1]),
        )
        for response in cases:
            with self.subTest(response=response):
                with patch.object(smc, "_run_isolated_lean_compile", return_value=response) as compile_lean:
                    with patch.object(smc, "_evaluate_one_mutant") as evaluate:
                        with self.assertRaisesRegex(RuntimeError, "Unmutated baseline failed"):
                            self._run_module()
                        evaluate.assert_not_called()
                        compile_lean.assert_called_once()

    def test_incomplete_mutant_checks_never_survive(self) -> None:
        for checked in ([], self.plan[:1]):
            with self.subTest(checked=checked):
                with patch.object(smc, "_run_isolated_lean_compile", side_effect=[
                    (0, "", None, "", self.plan), (0, "", None, "", checked),
                ]):
                    result = self._run_module()
                record = result["mutants"][0]
                self.assertEqual((record["status"], record["reason_category"]), ("INVALID", "downstream_incomplete"))
                self.assertEqual(result["summary"]["valid_total"], 0)
                self.assertIsNone(record["killed_by_module"])

    def test_local_and_downstream_kills_preserve_early_stop_evidence(self) -> None:
        line = next(d.start_line for d in smc.parse_declarations(SAMPLE_LEAN) if d.name == "rate_anchor")
        cases = (
            ((1, f"/tmp/Mutant.lean:{line}:2: error: type mismatch", None, "", []), "local", None, []),
            ((0, "", self.plan[0], f"{self.plan[0]}:2:2: error: type mismatch", self.plan[:1]),
             "downstream", self.plan[0], self.plan[:1]),
        )
        for response, stage, module, checked in cases:
            with self.subTest(stage=stage):
                with patch.object(smc, "_run_isolated_lean_compile", side_effect=[(0, "", None, "", self.plan), response]):
                    result = self._run_module()
                record = result["mutants"][0]
                self.assertEqual((record["status"], record["kill_stage"]), ("KILLED", stage))
                self.assertEqual(record["killed_by_module"], module)
                self.assertEqual(record["downstream_checked"], checked)
                self.assertTrue(record["killed_by_declarations"])

    def test_actual_generated_source_maps_simulated_downstream_rejection(self) -> None:
        module = "CnLaw/Semantics/Shared/StatutoryTimePeriodBridge.lean"
        downstream = "CnLaw/Generated/CivilCommercial/NormVerify.lean"
        source = (ROOT / module).read_text(encoding="utf-8")
        declarations, mutants = smc.generate_mutants_for_source(source, module)
        ds_source = (ROOT / downstream).read_text(encoding="utf-8")
        proof = next(d for d in smc.parse_declarations(ds_source) if d.name == "baselineDefense_certified")
        output = f"{downstream}:{proof.start_line}:2: error: type mismatch"
        with patch.object(smc, "_run_isolated_lean_compile", return_value=(0, "", downstream, output, [downstream])):
            result = smc._evaluate_one_mutant(
                source, mutants[0], declarations, root=ROOT, timeout_sec=90, downstream_rels=[downstream],
            )
        self.assertEqual((result["status"], result["kill_stage"]), ("KILLED", "downstream"))
        self.assertEqual(result["killed_by_declarations"], ["baselineDefense_certified"])

    @unittest.skipIf(smc.os.name == "nt", "POSIX subprocess/overlay harness; WSL needs separate integration")
    def test_isolated_compile_records_attempts_and_stops_at_failure(self) -> None:
        ok = subprocess.CompletedProcess([], 0, "")
        failed = subprocess.CompletedProcess([], 1, f"{self.plan[0]}:2:0: error: type mismatch")
        cases = (
            ([ok, failed], self.plan[0], self.plan[:1], 2),
            ([ok, subprocess.CompletedProcess([], -9, failed.stdout)], self.plan[0], self.plan[:1], 2),
            ([ok, subprocess.TimeoutExpired("lean", 90)], self.plan[0], self.plan[:1], 2),
            ([ok, ok, ok], None, self.plan, 3),
        )
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*.lean")}
        for responses, stopped, checked, count in cases:
            with self.subTest(stopped=stopped, responses=responses):
                with patch.object(smc.subprocess, "run", side_effect=responses) as run:
                    result = smc._run_isolated_lean_compile(
                        SAMPLE_LEAN, root=self.root, module_rel=self.module, downstream_rels=self.plan,
                    )
                self.assertEqual((result[0], result[2], result[4]), (0, stopped, checked))
                self.assertEqual(run.call_count, count)
                self.assertIn("--root=", run.call_args_list[0].args[0][-1])
                self.assertIn("LEAN_PATH", run.call_args_list[1].args[0][-1])
                if isinstance(responses[1], subprocess.CompletedProcess) and responses[1].returncode == -9:
                    declarations, mutants = smc.generate_mutants_for_source(SAMPLE_LEAN, self.module)
                    classified = smc.classify_compile_result(
                        *result[:2], mutants[0], declarations, killed_downstream_rel=result[2],
                        downstream_output=result[3], downstream_declarations=smc.parse_declarations(
                            (self.root / self.plan[0]).read_text(encoding="utf-8")),
                    )
                    self.assertEqual(classified[:3], ("INVALID", "none", "downstream_environment_error"))
        self.assertEqual({p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*.lean")}, before)

    def test_wsl_command_uses_exec_and_preserves_the_script(self) -> None:
        inner = 'td=$(mktemp -d); ds="CnLaw/Generated/A.lean"; printf "%s\\n" "$td" "$ds" "$LEAN_PATH"'
        with patch.object(smc, "os") as host_os, patch.object(
            smc, "_to_wsl_path", return_value="/mnt/c/work tree",
        ) as to_wsl_path:
            host_os.name = "nt"
            command = smc._lean_shell_cmd(inner, root=self.root)
        to_wsl_path.assert_called_once_with(self.root)
        self.assertEqual(command, [
            "wsl", "--exec", "bash", "-lc",
            'export PATH="$HOME/.elan/bin:$PATH"; cd \'/mnt/c/work tree\' && ' + inner,
        ])

    def test_wsl_timeout_preserves_downstream_attempts(self) -> None:
        plan = ["CnLaw/A.lean", "CnLaw/B.lean", "CnLaw/C.lean"]
        declarations, mutants = smc.generate_mutants_for_source(SAMPLE_LEAN, self.module)
        for checked in (plan[:1], plan[:2]):
            prefix = "".join(f"__CNLAW_DS_CHECK__:{rel}\n" for rel in checked)
            for output in (prefix.encode("utf-8"), prefix):
                with self.subTest(checked=checked, output=output):
                    with patch.object(smc, "os") as host_os, patch.object(
                        smc, "_to_wsl_path", return_value="/mnt/c/work tree",
                    ), patch.object(smc.subprocess, "run", side_effect=subprocess.TimeoutExpired(
                        "wsl", 90, output=output,
                    )):
                        host_os.name = "nt"
                        result = smc._run_isolated_lean_compile(
                            SAMPLE_LEAN, root=self.root, module_rel=self.module, downstream_rels=plan,
                        )
                    self.assertEqual(result, (0, "", checked[-1], "timeout", checked))
                    classified = smc.classify_compile_result(
                        *result[:2], mutants[0], declarations,
                        killed_downstream_rel=result[2], downstream_output=result[3],
                    )
                    self.assertEqual(classified[:4], ("INVALID", "none", "downstream_timeout", []))

    def test_wsl_timeout_without_attempts_remains_local(self) -> None:
        declarations, mutants = smc.generate_mutants_for_source(SAMPLE_LEAN, self.module)
        for plan in ([], self.plan):
            for output in (None, b"", b"local compilation\n", "local compilation\n"):
                with self.subTest(plan=plan, output=output):
                    with patch.object(smc, "os") as host_os, patch.object(
                        smc, "_to_wsl_path", return_value="/mnt/c/work tree",
                    ), patch.object(smc.subprocess, "run", side_effect=subprocess.TimeoutExpired(
                        "wsl", 90, output=output,
                    )):
                        host_os.name = "nt"
                        result = smc._run_isolated_lean_compile(
                            SAMPLE_LEAN, root=self.root, module_rel=self.module, downstream_rels=plan,
                        )
                    self.assertEqual(result, (124, "timeout", None, "", []))
                    classified = smc.classify_compile_result(
                        *result[:2], mutants[0], declarations,
                        killed_downstream_rel=result[2], downstream_output=result[3],
                    )
                    self.assertEqual(classified[:4], ("INVALID", "none", "timeout", []))

    def test_wsl_normal_trace_parsing_is_preserved(self) -> None:
        prefix = "".join(f"__CNLAW_DS_CHECK__:{rel}\n" for rel in self.plan)
        failure = f"__CNLAW_DS_FAIL__:{self.plan[-1]}\n{self.plan[-1]}:2:0: error: type mismatch\n"
        cases = (
            (0, prefix, (0, "", None, "", self.plan)),
            (0, prefix + failure, (0, "", self.plan[-1], failure.splitlines()[1], self.plan)),
            (1, "local error", (1, "local error", None, "", [])),
        )
        for returncode, output, expected in cases:
            with self.subTest(returncode=returncode, output=output):
                with patch.object(smc, "os") as host_os, patch.object(
                    smc, "_to_wsl_path", return_value="/mnt/c/work tree",
                ), patch.object(smc.subprocess, "run", return_value=subprocess.CompletedProcess(
                    [], returncode, output,
                )):
                    host_os.name = "nt"
                    result = smc._run_isolated_lean_compile(
                        SAMPLE_LEAN, root=self.root, module_rel=self.module, downstream_rels=self.plan,
                    )
                self.assertEqual(result, expected)

    @unittest.skipIf(smc.os.name == "nt", "Bash protocol simulation; not a WSL/Lean integration test")
    def test_wsl_shell_keeps_inner_positional_parameters_literal(self) -> None:
        # A shell function checks argv only. No Lean compilation is claimed here.
        stub = '''lake() {
  if [ "$2" = lean ]; then return 0; fi
  [ "$1" = env ] && [ "$2" = sh ] && [ "$3" = -c ] &&
    [ "$4" = 'LEAN_PATH="$1:$LEAN_PATH" exec lean "$2"' ] &&
    [ "$5" = _ ] && [ -d "$6" ] && [ -f "$7" ]
}
'''
        run_process = subprocess.run

        def run_wsl(command: list[str], **kwargs) -> subprocess.CompletedProcess:
            self.assertEqual(command[:4], ["wsl", "--exec", "bash", "-lc"])
            self.assertEqual(len(command), 5)
            self.assertIn('echo "__CNLAW_DS_CHECK__:$ds"', command[4])
            self.assertIn('"$td/olean" "$ds"', command[4])
            return run_process([*command[2:4], stub + command[4]], **kwargs)

        with patch.object(smc, "os") as host_os, patch.object(
            smc, "_to_wsl_path", return_value=self.root.as_posix(),
        ), patch.object(smc.subprocess, "run", side_effect=run_wsl) as run:
            host_os.name = "nt"
            result = smc._run_isolated_lean_compile(
                SAMPLE_LEAN, root=self.root, module_rel=self.module, downstream_rels=self.plan,
            )
        run.assert_called_once()
        self.assertEqual(result, (0, "", None, "", self.plan))


class ReportSyncAndCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.json_file = self.temp_dir / "benchmark.json"
        self.report_file = self.temp_dir / "semantic_mutation_benchmark.md"
        self.payload = _make_synthetic_payload()
        smc.write_benchmark_outputs(self.payload, json_path=self.json_file, report_path=self.report_file)
        self.enterContext(patch.object(smc, "OUT_JSON", self.json_file))
        self.enterContext(patch.object(smc, "OUT_REPORT", self.report_file))

    def _run_check(self, expected_rc: int, diagnostic: str = "") -> None:
        before = [
            (self.json_file.read_bytes(), self.json_file.stat().st_mtime_ns),
            (self.report_file.read_bytes(), self.report_file.stat().st_mtime_ns),
        ]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as stderr:
            rc = smc.main(["--check"])
        self.assertEqual(rc, expected_rc, stderr.getvalue())
        if diagnostic:
            self.assertIn(diagnostic, stderr.getvalue())
        else:
            self.assertEqual(stderr.getvalue(), "")
        after = [
            (self.json_file.read_bytes(), self.json_file.stat().st_mtime_ns),
            (self.report_file.read_bytes(), self.report_file.stat().st_mtime_ns),
        ]
        self.assertEqual(after, before)

    def test_valid_synthetic_sync_passes_without_mutation(self) -> None:
        self._run_check(0)
        report_text = self.report_file.read_text(encoding="utf-8")
        self.assertIn("87.5%", report_text)  # 7/8 killed
        self.assertIn("social-01", report_text)  # survivor listed
        self.assertIn("跨模块下游拦截记录", report_text)

    def test_report_drift_encoding_and_newlines_rejected(self) -> None:
        orig = self.report_file.read_bytes()
        cases = (
            (orig.replace(b"87.5%", b"99.9%", 1), "out of sync"),
            (b"# truncated\n", "out of sync"),
            (b"\xef\xbb\xbf" + orig, "UTF-8 (no BOM)"),
            (orig.replace(b"\n", b"\r\n"), "LF line endings"),
            (orig[:-1], "trailing newline"),
            (b"\xff" + orig, "Invalid UTF-8"),
        )
        for sample, diag in cases:
            with self.subTest(diag=diag):
                self.report_file.write_bytes(sample)
                self._run_check(1, diag)

    def test_schema_and_aggregate_invariants_enforced(self) -> None:
        # 1. Wrong schema version
        bad = copy.deepcopy(self.payload)
        bad["schema_version"] = "wrong.v0"
        self.json_file.write_text(json.dumps(bad) + "\n", encoding="utf-8", newline="\n")
        self._run_check(1, "schema_version")

        # 2. Tampered kill_rate arithmetic
        bad = copy.deepcopy(self.payload)
        bad["summary"]["kill_rate"] = 0.5
        self.json_file.write_text(json.dumps(bad) + "\n", encoding="utf-8", newline="\n")
        self._run_check(1, "kill_rate")

        # 3. Missing one of the 8 departments
        bad = copy.deepcopy(self.payload)
        bad["modules"].pop()
        self.json_file.write_text(json.dumps(bad) + "\n", encoding="utf-8", newline="\n")
        self._run_check(1, "Department coverage mismatch")

        # 4. Duplicate mutant_id
        bad = copy.deepcopy(self.payload)
        bad["modules"][1]["mutants"][0]["mutant_id"] = bad["modules"][0]["mutants"][0]["mutant_id"]
        self.json_file.write_text(json.dumps(bad) + "\n", encoding="utf-8", newline="\n")
        self._run_check(1, "Duplicate mutant_id")

        # 5. Invalid JSON
        self.json_file.write_bytes(b"{not-json\n")
        self._run_check(1, "Invalid benchmark.json")


class EvidenceConsistencyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.payload = json.loads(smc.OUT_JSON.read_text(encoding="utf-8"))

    def _record(self, payload: dict, mutant_id: str) -> tuple[dict, dict]:
        for module in payload["modules"]:
            for mutant in module["mutants"]:
                if mutant["mutant_id"] == mutant_id:
                    return module, mutant
        self.fail(f"Missing real fixture {mutant_id}")

    def _resummarize(self, payload: dict) -> None:
        records = [mut for mod in payload["modules"] for mut in mod["mutants"]]
        for mod in payload["modules"]:
            mod["summary"] = smc._summarize_records(mod["mutants"])
        payload["summary"].update(smc._summarize_records(records))
        payload["summary"]["by_operator"] = {
            op: smc._summarize_records([m for m in records if m["operator"] == op]) for op in smc.OPERATOR_ORDER
        }

    def _assert_rejected_with_synced_report(self, payload: dict) -> None:
        self._resummarize(payload)
        with tempfile.TemporaryDirectory() as td:
            json_path, report_path = Path(td) / "benchmark.json", Path(td) / "report.md"
            smc.write_benchmark_outputs(payload, json_path=json_path, report_path=report_path)
            errors = smc.check_committed_outputs(json_path, report_path)
        self.assertTrue(errors)
        self.assertFalse(any("out of sync" in error for error in errors), errors)
        self.assertTrue(any(".mutants[" in error or ".downstream_importers" in error
                            or ".baseline_" in error for error in errors), errors)

    def test_individual_local_kill_contradictions_rejected(self) -> None:
        cases = (
            {"killed_by_declarations": []},
            {"reason_category": "all_theorems_passed"},
            {"killed_by_module": "CnLaw/Nonexistent.lean"},
            {"downstream_checked": ["CnLaw/Outside.lean"]},
            {"kill_stage": "none"},
            {"kill_stage": "downstream"},
            {"killed_by_declarations": [""]},
            {"killed_by_declarations": ["suggestion_referral", "suggestion_referral"]},
        )
        for change in cases:
            with self.subTest(change=change):
                payload = copy.deepcopy(self.payload)
                _, mutant = self._record(payload, "constitutional-02")
                mutant.update(change)
                self._assert_rejected_with_synced_report(payload)

    def test_survivor_requires_complete_ordered_plan_and_no_kill_evidence(self) -> None:
        module, _ = self._record(self.payload, "economic-01")
        plan = module["downstream_importers"]
        self.assertGreater(len(plan), 1)
        changes = (
            {"downstream_checked": []}, {"downstream_checked": plan[:-1]},
            {"downstream_checked": plan[1:]}, {"downstream_checked": plan[::-1]},
            {"downstream_checked": plan + plan[-1:]},
            {"reason_category": "proof_rejected"}, {"kill_stage": "local"},
            {"killed_by_declarations": ["fake"]}, {"killed_by_module": plan[0]},
        )
        for change in changes:
            with self.subTest(change=change):
                payload = copy.deepcopy(self.payload)
                _, mutant = self._record(payload, "economic-01")
                mutant.update(change)
                self._assert_rejected_with_synced_report(payload)

    def test_downstream_kill_allows_early_stop_but_requires_last_attempt(self) -> None:
        module, mutant = self._record(self.payload, "economic-01")
        plan = module["downstream_importers"]
        mutant.update(status="KILLED", kill_stage="downstream", reason_category="downstream_proof_rejected",
                      killed_by_module=plan[0], downstream_checked=plan[:1])
        self._resummarize(self.payload)
        # v1 historically omits downstream declaration names; no new mandatory field.
        self.assertEqual(smc.validate_benchmark_payload(self.payload), [])
        for change in (
            {"killed_by_module": plan[-1]}, {"killed_by_module": None},
            {"killed_by_module": "CnLaw/Nonexistent.lean"}, {"downstream_checked": []},
            {"downstream_checked": plan[1:2], "killed_by_module": plan[1]},
            {"downstream_checked": plan[:2], "killed_by_module": plan[0]},
            {"reason_category": "all_theorems_passed"}, {"kill_stage": "none"},
        ):
            with self.subTest(change=change):
                payload = copy.deepcopy(self.payload)
                _, record = self._record(payload, "economic-01")
                record.update(change)
                self._assert_rejected_with_synced_report(payload)
        mutant.update(killed_by_module=plan[-1], downstream_checked=plan, killed_by_declarations=["anchor"])
        self.assertEqual(smc.validate_benchmark_payload(self.payload), [])

    def test_new_downstream_evidence_requires_declarations_after_rerender(self) -> None:
        cases = (("legacy", [], True), ("same_module", [], False),
                 ("same_module", ["anchor"], True), ("other_module", [], True))
        for baseline_owner, declarations, valid in cases:
            with self.subTest(baseline_owner=baseline_owner, declarations=declarations):
                payload = copy.deepcopy(self.payload)
                module, mutant = self._record(payload, "economic-01")
                plan = module["downstream_importers"]
                mutant.update(status="KILLED", kill_stage="downstream", reason_category="downstream_proof_rejected",
                              killed_by_module=plan[0], downstream_checked=plan[:1], killed_by_declarations=declarations)
                if baseline_owner != "legacy":
                    owner = module if baseline_owner == "same_module" else payload["modules"][0]
                    owner["baseline_downstream_checked"] = list(owner["downstream_importers"])
                self._resummarize(payload)
                with tempfile.TemporaryDirectory() as td:
                    json_path, report_path = Path(td) / "benchmark.json", Path(td) / "report.md"
                    smc.write_benchmark_outputs(payload, json_path=json_path, report_path=report_path)
                    errors = smc.check_committed_outputs(json_path, report_path)
                if valid:
                    self.assertEqual(errors, [])
                else:
                    self.assertTrue(errors)
                    self.assertTrue(any("killed_by_declarations" in error for error in errors), errors)
                    self.assertFalse(any("out of sync" in error or "summary" in error for error in errors), errors)

    def test_invalid_reason_phase_and_partial_coverage(self) -> None:
        for reason in sorted(smc.LOCAL_INVALID_REASONS | smc.DOWNSTREAM_INVALID_REASONS):
            with self.subTest(reason=reason):
                payload = copy.deepcopy(self.payload)
                module, mutant = self._record(payload, "economic-01")
                mutant.update(status="INVALID", kill_stage="none", reason_category=reason,
                              killed_by_module=None, killed_by_declarations=[], downstream_checked=[])
                if reason in smc.DOWNSTREAM_INVALID_REASONS and reason != "downstream_incomplete":
                    mutant["downstream_checked"] = module["downstream_importers"][:1]
                if reason == "other_def_elaboration_error":
                    mutant["killed_by_declarations"] = ["partial_proof_failure"]
                self._resummarize(payload)
                self.assertEqual(smc.validate_benchmark_payload(payload), [])
                mutant["kill_stage"] = "local"
                self._assert_rejected_with_synced_report(payload)
        for reason, checked, declarations in (
            ("all_theorems_passed", [], []), ("proof_rejected", [], []), ("invented_failure", [], []),
            ("environment_error", [], ["fake"]), ("downstream_timeout", [], []),
            ("timeout", ["CnLaw/Outside.lean"], []),
        ):
            with self.subTest(reason=reason):
                payload = copy.deepcopy(self.payload)
                _, mutant = self._record(payload, "constitutional-02")
                mutant.update(status="INVALID", kill_stage="none", reason_category=reason,
                              killed_by_declarations=declarations, downstream_checked=checked)
                self._assert_rejected_with_synced_report(payload)

    def test_policy_and_optional_new_baseline_evidence(self) -> None:
        self.payload["selection_policy"]["check_downstream"] = False
        self._assert_rejected_with_synced_report(self.payload)
        for module in self.payload["modules"]:
            module["downstream_importers"] = []
            for mutant in module["mutants"]:
                mutant["downstream_checked"] = []
        self.assertEqual(smc.validate_benchmark_payload(self.payload), [])

        payload = json.loads(smc.OUT_JSON.read_text(encoding="utf-8"))
        for module in payload["modules"]:
            module["baseline_downstream_checked"] = list(module["downstream_importers"])
        self.assertEqual(smc.validate_benchmark_payload(payload), [])
        module, _ = self._record(payload, "economic-01")
        module["baseline_downstream_checked"] = []
        self._assert_rejected_with_synced_report(payload)
        module["baseline_downstream_checked"] = module["downstream_importers"]
        module["baseline_ok"] = False
        self._assert_rejected_with_synced_report(payload)

    def test_bad_evidence_lists_fail_without_exceptions(self) -> None:
        for field in ("downstream_importers", "downstream_checked", "killed_by_declarations"):
            for value in (None, "not-a-list", [0], [""], ["   "], ["same", "same"]):
                with self.subTest(field=field, value=value):
                    payload = copy.deepcopy(self.payload)
                    module, mutant = self._record(payload, "constitutional-02")
                    (module if field == "downstream_importers" else mutant)[field] = value
                    self.assertTrue(smc.validate_benchmark_payload(payload))


class CommittedBenchmarkSyncTests(unittest.TestCase):
    def test_committed_artifacts_exist_and_pass_check(self) -> None:
        self.assertTrue(smc.OUT_JSON.is_file(), f"Missing committed {smc.OUT_JSON}")
        self.assertTrue(smc.OUT_REPORT.is_file(), f"Missing committed {smc.OUT_REPORT}")
        errors = smc.check_committed_outputs()
        self.assertEqual(errors, [])
        payload = json.loads(smc.OUT_JSON.read_text(encoding="utf-8"))
        summary = payload["summary"]
        self.assertEqual((summary["total"], summary["killed"], summary["survived"], summary["invalid"]), (167, 135, 32, 0))

    def test_tampered_constitutional_evidence_rejected_after_rerender(self) -> None:
        payload = json.loads(smc.OUT_JSON.read_text(encoding="utf-8"))
        mutant = next(m for mod in payload["modules"] for m in mod["mutants"]
                      if m["mutant_id"] == "constitutional-02")
        mutant.update(
            killed_by_declarations=[], reason_category="all_theorems_passed",
            killed_by_module="CnLaw/Nonexistent.lean", downstream_checked=["CnLaw/Outside.lean"],
        )
        with tempfile.TemporaryDirectory() as td:
            json_file = Path(td) / "benchmark.json"
            report_file = Path(td) / "report.md"
            smc.write_benchmark_outputs(payload, json_path=json_file, report_path=report_file)
            with patch.object(smc, "OUT_JSON", json_file), patch.object(smc, "OUT_REPORT", report_file):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(smc.main(["--check"]), 1)


if __name__ == "__main__":
    unittest.main()
