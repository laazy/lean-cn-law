#!/usr/bin/env python3
"""Unit tests for scripts/build_defect_ledger.py (Unified 2-Bucket Defect Ledger)."""

from __future__ import annotations

import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_defect_ledger as bdl  # noqa: E402
import national_batch_audit as nba  # noqa: E402


class StaticProofTests(unittest.TestCase):
    def test_theorem_block_cache_preserves_doc_changes_and_isolates_results(self):
        source = "/-- First -/ theorem proof : True := trivial\n"
        rows = bdl._extract_theorem_blocks(source)
        self.assertEqual(rows[0][2], "First")
        rows.clear()
        self.assertEqual(bdl._extract_theorem_blocks(source)[0][2], "First")
        self.assertEqual(bdl._extract_theorem_blocks(source.replace("First", "Other"))[0][2], "Other")

    def test_proof_linkage(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        faults = root / "results/national_310/faults.jsonl"
        lean = root / "CnLaw/Generated/NationalAudit310.lean"
        for path in (faults, lean):
            path.parent.mkdir(parents=True)
        decl = bdl.STATIC_DECLS["punctuation"]
        other = bdl.STATIC_DECLS["danglingRef"]
        good = {"lean_decl": decl}

        def write(*rows):
            faults.write_text("".join(json.dumps(dict(
                id=f"{i:012x}", basis="proved", kind="punctuation",
                citation=f"《示范法》第{i}条",
            ) | row) + "\n" for i, row in enumerate(rows, 1)), encoding="utf-8")

        write({"basis": "mechanical"})
        item, = bdl.build_ledger(root)["items"]
        self.assertFalse(item["has_lean_proof"])
        self.assertEqual(item["lean_theorems"], [])
        namespace = "CnLaw.Generated.NationalAudit310"
        source = (
            f"namespace {namespace}\n"
            'def punctuationWitnesses : List PunctuationWitness := [\n'
            '  ⟨"000000000001", "示范法", 1, 0⟩,\n'
            '  ⟨"000000000002", "示范法", 0, 1⟩\n'
            ']\n'
            + "".join(f"theorem {d.rsplit('.', 1)[1]} : True := True.intro\n" for d in (decl, other))
            + f"end {namespace}\n"
        )
        lean.write_text(source, encoding="utf-8")
        for row in ({}, {"lean_decl": " "}, {"lean_decl": other},
                    good | {"basis": "mechanical"}):
            write(row)
            with self.assertRaisesRegex(ValueError, "000000000001"):
                bdl.build_ledger(root)
        write(good, good)
        with patch.object(bdl.sync_registry, "scan_public_theorems_in_source",
                          wraps=bdl.sync_registry.scan_public_theorems_in_source) as scan:
            items = bdl.build_ledger(root)["items"]
            scan.assert_called_once()
        self.assertEqual(len(items), 2)
        for i in items:
            self.assertTrue(i["has_lean_proof"])
            self.assertEqual(i["lean_theorems"], [decl])
        fallback = root / "CnLawNational/AxiomAudit.lean"
        fallback.parent.mkdir()
        fallback.write_text(source, encoding="utf-8")
        lean.write_text("", encoding="utf-8")
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "000000000001"):
                bdl.build_ledger(root)
            if lean.exists():
                lean.unlink()

    def test_proof_requires_witness_id_in_matching_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            faults = root / "results/national_310/faults.jsonl"
            lean = root / "CnLaw/Generated/NationalAudit310.lean"
            for path in (faults, lean):
                path.parent.mkdir(parents=True)
            certificate = (ROOT / lean.relative_to(root)).read_text(encoding="utf-8")
            lean.write_text(certificate, encoding="utf-8")
            source_rows = [json.loads(line) for line in
                           (ROOT / faults.relative_to(root)).read_text(encoding="utf-8").splitlines()]
            normal = next(r for r in source_rows if r["basis"] == "proved" and r["kind"] == "punctuation")

            def build(row):
                faults.write_text(json.dumps(row) + "\n", encoding="utf-8")
                item, = bdl.build_ledger(root)["items"]
                return item

            self.assertTrue(build(normal)["has_lean_proof"])
            with self.assertRaisesRegex(ValueError, normal["id"]):
                build(dict(normal, id=f" {normal['id']} "))
            for fid, kind, citation in (
                ("aabbccddeeff", "danglingRef", "《示范法》第三条援引第二条第四款"),
                ("bbccddeeff00", "designationGap", "《示范法》起始条号（第三条）"),
                (normal["id"], "danglingRef", "《示范法》第三条援引第二条第四款"),
            ):
                with self.subTest(id=fid, kind=kind), self.assertRaisesRegex(ValueError, fid):
                    build(dict(normal, id=fid, kind=kind, citation=citation, lean_decl=bdl.STATIC_DECLS[kind]))

            # A same-named list in a nested namespace can compile without
            # contributing to the theorem over the canonical witness list.
            fid = "aabbccddeeff"
            header = "def danglingOutOfRangeWitnesses : List DanglingArticleWitness := ["
            shadow = f'namespace Other\n{header}\n  ⟨"{fid}", "示例法", "示例法", 99, 1⟩\n]\nend Other\n'
            lean.write_text(certificate.replace(header, shadow + header), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, fid):
                build(dict(normal, id=fid, kind="danglingRef", lean_decl=bdl.STATIC_DECLS["danglingRef"]))

            # The ID appears in the source but the comment removes it from the proof.
            fid = normal["id"]
            uncommented = next(line for line in certificate.splitlines() if f'⟨"{fid}",' in line)
            lean.write_text(certificate.replace(uncommented, f"/-\n{uncommented}\n-/"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, fid):
                build(normal)

    def test_export_rejects_uncovered_proved_rows_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            lean = root / nba.STATIC_CERTIFICATE
            lean.parent.mkdir(parents=True)
            lean.write_bytes((ROOT / nba.STATIC_CERTIFICATE).read_bytes())
            with patch.object(nba, "ROOT", root):
                for kind, proof_type in (("danglingRef", "dangling_para"), ("designationGap", "start_gap")):
                    fid = nba.stable_fault_id(proof_type)
                    row = {"id": fid, "kind": kind, "basis": "proved", "proof_meta": {"type": proof_type}}
                    with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, fid):
                        nba.write_exports([], [row], {}, [], {})
            self.assertFalse((root / "results").exists())


class UnifiedDefectLedgerTests(unittest.TestCase):
    def test_conflict_theorem_attribute_layout_preserves_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            module = root / "CnLaw/Semantics/Economic/DemoLaw.lean"
            module.parent.mkdir(parents=True)
            name = "art12_penalty_inversion_witness"
            for separator in ("\n", " ", ""):
                with self.subTest(separator=separator):
                    module.write_text(
                        f"namespace Demo\n@[simp]{separator}theorem {name} : True := True.intro\nend Demo\n",
                        encoding="utf-8",
                    )
                    rows = bdl.scan_deep_semantics_conflicts(root)
                    self.assertEqual([row["lean_theorems"] for row in rows], [[f"Demo.{name}"]])

    def test_conflict_theorem_documents_follow_public_declaration_positions(self):
        prefix = 'def continued : String := "before' + "\\" + '\n    after"\n'
        source = prefix + """namespace One
/-! 第一节 -/ /-- 第一项核心缺陷定理。 -/ @[simp] theorem penalty_inversion_witness : True := True.intro
/-- 私有观察，不作为立法缺陷入库。 -/
@[simp] private theorem hidden_penalty_inversion : True := True.intro
theorem afterPrivate : True := True.intro
/-- 实现文档，旧规则会误挂在下一条定理上。 -/
@[simp] def markedDef : Bool := true
theorem afterDef : True := True.intro
/-
/-- 仅位于注释内的文档。 -/
@[simp] theorem commented_penalty_inversion : True := True.intro
-/ @[simp] theorem afterComment : True := True.intro
def commentInString := "hello
/- hello"
/-- 多行字符串后的缺陷定理。 -/
@[simp] theorem afterString_penalty_inversion : True := True.intro
end One
namespace Two
/-! 第二节 -/
/-- 第二项核心缺陷定理。 -/
@[simp]
theorem
penalty_inversion_witness : True := True.intro
end Two
"""
        self.assertEqual(
            bdl._extract_theorem_blocks(source),
            [
                ("One.penalty_inversion_witness", "penalty_inversion_witness", "第一项核心缺陷定理。", "第一节"),
                ("One.afterPrivate", "afterPrivate", "", "第一节"),
                ("One.afterDef", "afterDef", "", "第一节"),
                ("One.afterComment", "afterComment", "", "第一节"),
                ("One.afterString_penalty_inversion", "afterString_penalty_inversion", "多行字符串后的缺陷定理。", "第一节"),
                ("Two.penalty_inversion_witness", "penalty_inversion_witness", "第二项核心缺陷定理。", "第二节"),
            ],
        )

    def test_trailing_block_comment_does_not_supply_theorem_docstring(self):
        prefix = (
            "namespace Demo\n"
            "def unrelated : Nat := 0 /-\n"
            "/-- 不作为立法缺陷入库。 -/\n"
            "-/"
        )
        suffix = "\n@[simp] theorem art12_penalty_inversion_witness : True := True.intro\nend Demo\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            module = root / "CnLaw/Semantics/Economic/DemoLaw.lean"
            module.parent.mkdir(parents=True)
            for trailing, doc in (("", ""), (" /-- 真实说明。 -/", "真实说明。")):
                with self.subTest(trailing=trailing):
                    source = prefix + trailing + suffix
                    module.write_text(source, encoding="utf-8")
                    self.assertEqual(
                        bdl._extract_theorem_blocks(source),
                        [("Demo.art12_penalty_inversion_witness", "art12_penalty_inversion_witness", doc, "")],
                    )
                    rows = bdl.scan_deep_semantics_conflicts(root)
                    self.assertEqual([row["lean_theorems"] for row in rows], [["Demo.art12_penalty_inversion_witness"]])
                    if doc:
                        self.assertEqual(rows[0]["summary_zh"], doc)

    @classmethod
    def setUpClass(cls) -> None:
        cls.ledger = bdl.build_ledger(ROOT)
        cls.summary = cls.ledger["summary"]
        cls.items = cls.ledger["items"]

    def test_determinism_and_committed_file_sync(self) -> None:
        rendered_1 = bdl.render_ledger_json(ROOT)
        rendered_2 = bdl.render_ledger_json(ROOT)
        self.assertEqual(rendered_1, rendered_2)
        self.assertNotIn("\r\n", rendered_1, "CRLF forbidden in rendered ledger")

        # Topic PRs may add new deep_semantics_exposed findings without editing the global
        # ledger hotspot; post-merge sync-status.yml refreshes results/unified_defects_ledger.json
        # and runs strict `build_defect_ledger.py --check`.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(bdl.main(["--check-topic"]), 0)

        committed = ROOT / bdl.LEDGER_OUTPUT_REL
        self.assertTrue(committed.is_file(), f"Missing {bdl.LEDGER_OUTPUT_REL}")
        raw = committed.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM forbidden")
        self.assertNotIn(b"\r\n", raw, "CRLF forbidden")
        committed_doc = json.loads(raw.decode("utf-8"))
        self.assertEqual(committed_doc.get("schema_version"), bdl.SCHEMA_VERSION)
        cs = committed_doc["summary"]
        self.assertEqual(
            cs["confirmed_total"] + cs["candidate_to_review_total"],
            cs["total_deduplicated"],
        )
        self.assertEqual(len(committed_doc["items"]), cs["total_deduplicated"])

    def test_strict_check_mode_and_topic_isolation_in_sandbox(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = pathlib.Path(tmp)
            ledger_path = sandbox / bdl.LEDGER_OUTPUT_REL
            base_sha = "a" * 40

            with patch.object(bdl, "ROOT", sandbox):
                # Missing ledger fails closed in both strict and topic modes.
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(bdl.main(["--check"]), 1)
                    self.assertEqual(bdl.main(["--check-topic"]), 1)

                # Initial central sync writes a clean UTF-8/LF ledger passing strict --check.
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(bdl.main([]), 0)
                raw = ledger_path.read_bytes()
                self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM forbidden")
                self.assertNotIn(b"\r\n", raw, "CRLF forbidden")
                base_ledger_text = raw.decode("utf-8")
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(bdl.main(["--check"]), 0)
                    self.assertEqual(bdl.main(["--check-topic"]), 0)

                # Simulate a topic PR exposing a new conflict while leaving the global ledger untouched.
                mod = sandbox / "CnLaw" / "Semantics" / "Economic" / "TopicConflictDemo.lean"
                mod.parent.mkdir(parents=True)
                mod.write_text(
                    "/-!\n# 《示范专题法》第88条边界证明\n-/\n"
                    "namespace CnLaw.Semantics.Economic.TopicConflictDemo\n"
                    "/-- 核心缺陷定理：第 88 条临界点罚款上限倒挂。 -/\n"
                    "theorem art88_penalty_inversion_witness : True := True.intro\n"
                    "end CnLaw.Semantics.Economic.TopicConflictDemo\n",
                    encoding="utf-8",
                    newline="\n",
                )

                # Strict --check (used by sync-status.yml) must still reject out-of-sync committed files.
                err = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                    self.assertEqual(bdl.main(["--check"]), 1)
                self.assertIn("OUT OF SYNC", err.getvalue())

                # Topic isolation must accept the untouched base ledger without hotspot edits.
                with patch.object(bdl, "read_base_file", return_value=base_ledger_text):
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(bdl.main(["--check-topic"]), 0)
                        self.assertEqual(bdl.check_topic_ledger(sandbox, base=base_sha), 0)

                    # Hand-edited partial drift (neither base nor full fresh output) must fail closed.
                    ledger_path.write_text('{"schema_version":"stale"}\n', encoding="utf-8", newline="\n")
                    partial_err = io.StringIO()
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(partial_err):
                        self.assertEqual(bdl.check_topic_ledger(sandbox, base=base_sha), 1)
                    self.assertIn("Restore base", partial_err.getvalue())

                    # Full regeneration (e.g. central sync commit) passes both strict and topic modes.
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(bdl.main([]), 0)
                        self.assertEqual(bdl.main(["--check"]), 0)
                        self.assertEqual(bdl.check_topic_ledger(sandbox, base=base_sha), 0)

    def test_two_bucket_partition_and_confirmed_taxonomy(self) -> None:
        s = self.summary
        self.assertEqual(set(self.ledger["buckets"].keys()), {"confirmed", "candidate_to_review"})
        for item in self.items:
            self.assertIn(item["review_bucket"], {"confirmed", "candidate_to_review"})

        confirmed = [e for e in self.items if e["review_bucket"] == "confirmed"]
        candidates = [e for e in self.items if e["review_bucket"] == "candidate_to_review"]
        self.assertEqual(len(confirmed), s["confirmed_total"])
        self.assertEqual(len(candidates), s["candidate_to_review_total"])
        self.assertEqual(len(confirmed) + len(candidates), s["total_deduplicated"])
        self.assertEqual(len(self.items), s["total_deduplicated"])

        # Confirmed bucket must match results/summary.json exactly
        core_summary = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(s["confirmed_total"], int(core_summary["total_faults"]))
        self.assertEqual(s["confirmed_by_taxonomy"], core_summary["by_taxonomy"])
        self.assertEqual(sum(s["confirmed_by_taxonomy"].values()), s["confirmed_total"])

        # Proof counts partition cleanly
        cand_lean = sum(1 for e in candidates if e["has_lean_proof"])
        self.assertEqual(cand_lean, s["candidate_with_lean_proof"])
        self.assertEqual(
            s["candidate_with_lean_proof"] + s["candidate_doctrinal_only"],
            s["candidate_to_review_total"],
        )
        self.assertEqual(
            sum(1 for e in self.items if e["has_lean_proof"]),
            s["total_with_lean_proof"],
        )

    def test_zero_double_counting_and_complete_source_accounting(self) -> None:
        ids = [e["id"] for e in self.items]
        self.assertEqual(len(ids), len(set(ids)), "Duplicate ledger entry IDs found")

        seen_channel_ids: set[tuple[str, str]] = set()
        counts_by_ch: dict[str, int] = {ch: 0 for ch in bdl.CHANNEL_ORDER}
        for e in self.items:
            self.assertTrue(e["source_channels"])
            self.assertTrue(e["source_ids"])
            for sid in e["source_ids"]:
                pair = (sid["channel"], sid["id"])
                self.assertNotIn(pair, seen_channel_ids, f"Double-counted source record: {pair}")
                seen_channel_ids.add(pair)
                counts_by_ch[sid["channel"]] += 1

        # Every raw record across all 7 channels is accounted for exactly once
        self.assertEqual(counts_by_ch, self.summary["raw_channel_counts"])
        self.assertEqual(sum(counts_by_ch.values()), self.summary["raw_total_before_dedup"])
        self.assertEqual(
            self.summary["raw_total_before_dedup"] - self.summary["deduplicated_merged_count"],
            self.summary["total_deduplicated"],
        )

    def test_part_a_b_and_z3_exact_proof_linkage(self) -> None:
        s = self.summary
        self.assertEqual(s["raw_channel_counts"]["national_semantic_300"], 393)
        self.assertEqual(s["semantic_300_proved_raw"], 305)
        self.assertEqual(s["semantic_300_doctrinal_only_raw"], 88)
        self.assertEqual(s["raw_channel_counts"]["national_z3_300"], 36)
        self.assertEqual(s["z3_300_proved_raw"], 36)
        self.assertEqual(s["raw_channel_counts"]["national_static_300"], 137)
        self.assertEqual(s["raw_channel_counts"]["core_deep_audit"], 22)
        self.assertEqual(s["raw_channel_counts"]["admin_regs_z3"], 95)
        self.assertEqual(s["admin_regs_z3_proved_raw"], 95)
        self.assertEqual(s["raw_channel_counts"]["ji_static_audit"], 80)
        self.assertEqual(s["ji_static_proved_raw"], 71)
        self.assertEqual(s["ji_static_mechanical_raw"], 9)

        # Every Z3 finding (national 300 & 584 admin regs) in the ledger must carry a verified Lean proof
        for e in self.items:
            if "national_z3_300" in e["source_channels"] or "admin_regs_z3" in e["source_channels"]:
                self.assertTrue(e["has_lean_proof"], f"Z3 item missing Lean proof: {e['id']}")
                self.assertTrue(e["lean_file"], f"Z3 item missing lean_file: {e['id']}")
                self.assertTrue(e["lean_theorems"], f"Z3 item missing lean_theorems: {e['id']}")
            if "admin_regs_z3" in e["source_channels"]:
                self.assertEqual(e["review_bucket"], "candidate_to_review")
                self.assertIn("CnLaw/Findings/AdminRegsZ3Discoveries.lean", e["lean_files"])
            if "ji_static_audit" in e["source_channels"]:
                self.assertEqual(e["review_bucket"], "candidate_to_review")
                if e["has_lean_proof"]:
                    self.assertIn("CnLaw/Generated/JudicialInterpAudit.lean", e["lean_files"])

        ji_items = [e for e in self.items if "ji_static_audit" in e["source_channels"]]
        self.assertEqual(sum(1 for e in ji_items if e["has_lean_proof"]), 71)
        self.assertEqual(sum(1 for e in ji_items if not e["has_lean_proof"]), 9)

    def test_human_readable_counterexamples_and_channel_labels(self) -> None:
        for ch_meta in self.ledger["channels"].values():
            self.assertNotIn("扫雷", ch_meta["zh"])
        for e in self.items:
            for field in ("title_zh", "summary_zh", "counterexample_zh"):
                text = str(e.get(field) or "")
                self.assertFalse(
                    '{"' in text or "Z3 边界见证：{" in text,
                    f"Raw JSON leaked into human-facing {field} for {e['id']}: {text[:120]}",
                )
            if e["source_channels"] == ["national_z3_300"] or e["source_channels"] == ["admin_regs_z3"]:
                self.assertTrue(
                    str(e.get("counterexample_zh") or "").startswith("反例情景："),
                    f"Z3-only item missing Chinese counterexample: {e['id']}",
                )

        # Unit checks for fractional percentages and statutory rank wording
        self.assertEqual(bdl._fmt_unit_value("1/8", "pct"), "12.5%")
        self.assertEqual(bdl._fmt_unit_value("1/2", "pct"), "50%")
        self.assertEqual(bdl._fmt_unit_value("3/200", "pct"), "1.5%")

        same_rank = bdl._format_z3_witness_zh(
            {
                "admin_reconsideration_law_days": 60,
                "special_law_days": 15,
                "min_conflict_day": 16,
                "max_conflict_day": 60,
                "conflict_window_days": 45,
            }
        )
        self.assertIn("《行政复议法》仍允许受理", same_rank)
        self.assertNotIn("上位法", same_rank)

        lower_reg = bdl._format_z3_witness_zh(
            {
                "admin_reconsideration_law_days": 60,
                "special_reg_days": 15,
                "min_conflict_day": 16,
                "max_conflict_day": 60,
                "conflict_window_days": 45,
                "norm_level": "adminRegulation",
            }
        )
        self.assertIn("上位法仍允许受理", lower_reg)

        # Verify all 10 live Z3 witness schemas format cleanly without raw JSON or double-percent
        for rel in ("results/national_300_z3/z3_findings.json", "results/admin_regs_z3/z3_findings.json"):
            doc = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            for row in doc.get("findings", []):
                w = bdl._parse_z3_witness(row.get("z3_witness"))
                self.assertIsInstance(w, dict, f"Expected parsed witness dict for {row.get('id')}")
                rendered = bdl._format_z3_witness_zh(w, str(row.get("kind", "")))
                self.assertTrue(rendered.startswith("反例情景："))
                self.assertNotIn("%%", rendered)
                self.assertNotIn('{"', rendered)

    def test_channels_6_and_7_fail_closed_on_unverified_theorem(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = pathlib.Path(tmp)
            lean_dir = sandbox / "CnLaw" / "Findings"
            lean_dir.mkdir(parents=True)
            (lean_dir / "AdminRegsZ3Discoveries.lean").write_text(
                "namespace CnLaw.Findings.AdminRegsZ3Discoveries\n"
                "theorem real_thm : True := True.intro\n"
                "end CnLaw.Findings.AdminRegsZ3Discoveries\n",
                encoding="utf-8",
                newline="\n",
            )
            az_dir = sandbox / "results" / "admin_regs_z3"
            az_dir.mkdir(parents=True)
            (az_dir / "z3_findings.json").write_text(
                json.dumps(
                    {
                        "findings": [
                            {
                                "id": "bad000000001",
                                "basis": "proved",
                                "kind": "penalty-inversion",
                                "domain": "市场秩序与价格监管",
                                "reg_short_title": "示范条例",
                                "citation_zh": "《示范条例》第1条",
                                "explanation_zh": "测试未验证定理拒收。",
                                "lean_file": "CnLaw/Findings/AdminRegsZ3Discoveries.lean",
                                "lean_decl": "CnLaw.Findings.AdminRegsZ3Discoveries.nonexistent_thm",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
                newline="\n",
            )
            with self.assertRaises(ValueError):
                bdl.build_ledger(sandbox)

        with tempfile.TemporaryDirectory() as tmp:
            sandbox = pathlib.Path(tmp)
            lean_dir = sandbox / "CnLaw" / "Generated"
            lean_dir.mkdir(parents=True)
            (lean_dir / "JudicialInterpAudit.lean").write_text(
                "namespace CnLaw.Generated.JudicialInterpAudit\n"
                "theorem real_cert : True := True.intro\n"
                "end CnLaw.Generated.JudicialInterpAudit\n",
                encoding="utf-8",
                newline="\n",
            )
            ji_dir = sandbox / "results" / "ji_static_audit"
            ji_dir.mkdir(parents=True)
            (ji_dir / "faults.jsonl").write_text(
                json.dumps(
                    {
                        "id": "badji0000001",
                        "basis": "proved",
                        "kind": "danglingRef",
                        "citation": "《示范司法解释》第1条",
                        "explanation": "测试司法解释未验证定理拒收。",
                        "lean_decl": "CnLaw.Generated.JudicialInterpAudit.nonexistent_cert",
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
                newline="\n",
            )
            with self.assertRaises(ValueError):
                bdl.build_ledger(sandbox)

    def test_schema_integrity_departments_and_links(self) -> None:
        valid_depts = set(bdl.DEPARTMENT_ORDER)
        for e in self.items:
            self.assertIn(e["department"], valid_depts)
            self.assertTrue(e["citation_zh"])
            self.assertTrue(e["title_zh"])
            self.assertTrue(e["summary_zh"])
            self.assertTrue(e["review_url"].startswith("https://github.com/lean-cn-law/lean-cn-law/issues"))
            self.assertTrue(e["department_issue_url"].startswith("https://github.com/lean-cn-law/lean-cn-law/issues/44"))
            self.assertIn("template=legal_review.yml", e["review_form_url"])

            if e["has_lean_proof"]:
                self.assertTrue(e["lean_file"])
                self.assertTrue(e["lean_theorems"])
                self.assertTrue(e["lean_file_url"].startswith(bdl.GITHUB_BLOB + "/"))
                for lf in e["lean_files"]:
                    self.assertTrue((ROOT / lf).is_file(), f"Nonexistent lean_file {lf} on {e['id']}")
            else:
                self.assertEqual(e["lean_file"], "")
                self.assertEqual(e["lean_theorems"], [])
                self.assertEqual(e["lean_file_url"], "")

        # Department rollup matches global totals
        self.assertEqual(sum(d["total"] for d in self.ledger["by_department"]), self.summary["total_deduplicated"])
        self.assertEqual(sum(d["confirmed"] for d in self.ledger["by_department"]), self.summary["confirmed_total"])
        self.assertEqual(
            sum(d["candidate_to_review"] for d in self.ledger["by_department"]),
            self.summary["candidate_to_review_total"],
        )

    def test_deep_semantics_exposed_scanner_surfaces_real_conflicts_and_filters_positive_rules(self) -> None:
        # Live repo must surface real exposed deep-semantics conflicts
        self.assertGreaterEqual(self.summary["deep_semantics_exposed_new_unique"], 8)
        deep_files = {
            e["lean_file"]
            for e in self.items
            if "deep_semantics_exposed" in e["source_channels"]
        }
        for expected in (
            "CnLaw/Semantics/CivilCommercial/Property/MovableSecurityPriority.lean",
            "CnLaw/Semantics/CivilCommercial/Company/LegalLiabilityPenalties.lean",
            "CnLaw/Semantics/Criminal/Sentencing/SentenceMerge.lean",
            "CnLaw/Semantics/CivilCommercial/Company/BoardRecusal.lean",
        ):
            self.assertIn(expected, deep_files, f"Expected deep semantics conflict file missing: {expected}")

        # Positive ordinary rule modules must NOT be flagged as false positives
        for clean_file in (
            "CnLaw/Semantics/Economic/Taxation/VatInputTransfer.lean",
            "CnLaw/Semantics/Procedural/CivilProcedure/AuctionDefault.lean",
            "CnLaw/Semantics/Social/WorkInjury/IllegalEmploymentCompensation.lean",
            "CnLaw/Semantics/CivilCommercial/Property/OwnersVoting.lean",
        ):
            self.assertNotIn(clean_file, deep_files, f"False positive flagged in {clean_file}")

        # Synthetic scanner isolation test
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = pathlib.Path(tmp)
            mod = sandbox / "CnLaw" / "Semantics" / "Economic" / "DemoLaw.lean"
            mod.parent.mkdir(parents=True)
            mod.write_text(
                """/-!
# 《示范经济法》第12条数值边界与冲突证明
-/
namespace CnLaw.Semantics.DemoLaw

/-- 守恒定理：修法补丁消除罚则倒挂。 -/
theorem art12_patched_monotone : True := True.intro

/-- 排期观察（不作为 legislativeDefect 入库）。 -/
theorem art12_scheduling_note : True := True.intro

/-- 核心缺陷定理：第 12 条 10 万元临界点处罚款上限倒挂。 -/
theorem art12_penalty_inversion_witness : True := True.intro

/-- 正面单调性：无冲突。 -/
theorem art12_no_conflict : True := True.intro

end CnLaw.Semantics.DemoLaw
""",
                encoding="utf-8",
                newline="\n",
            )
            found = bdl.scan_deep_semantics_conflicts(sandbox)
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["law"], "示范经济法")
            self.assertEqual(found[0]["articles"], [12])
            self.assertEqual(found[0]["department"], "经济法")
            self.assertEqual(
                found[0]["lean_theorems"],
                ["CnLaw.Semantics.DemoLaw.art12_penalty_inversion_witness"],
            )


if __name__ == "__main__":
    unittest.main()
