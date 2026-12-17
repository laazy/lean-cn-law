"""Unit tests for M3.4 Expansion: 584-Regulation State Council Admin Regs Z3 Sweep."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import admin_reg_batch_audit as arba  # noqa: E402
import admin_regs_z3_sweep as az3  # noqa: E402
from parsers import Article, Paragraph  # noqa: E402

HAS_Z3 = importlib.util.find_spec("z3") is not None

XZFY_ANCHOR = (
    "公民、法人或者其他组织认为行政行为侵犯其合法权益的，可以自知道或者应当知道该行政行为之日起"
    "六十日内提出行政复议申请；但是法律规定的申请期限超过六十日的除外。"
)
XZSS_ANCHOR = (
    "公民、法人或者其他组织直接向人民法院提起诉讼的，应当自知道或者应当知道作出行政行为之日起"
    "六个月内提出。法律另有规定的除外。"
)


def _make_reg(
    short_title: str,
    articles: dict[int, tuple[str, list[Paragraph]]],
    *,
    effective: str = "2024-01-01",
    is_unnumbered: bool = False,
) -> arba.AdminRegRecord:
    art_map = {}
    for ano, (src, paras) in articles.items():
        art_map[ano] = Article(
            law_id=short_title,
            article_no=ano,
            header_raw=f"第{ano}条" if ano else "全文",
            paragraphs=paras,
            open_texture=[],
            source_file=src,
            line_no=1,
        )
    return arba.AdminRegRecord(
        path=f"行政法规/{short_title}",
        title=short_title,
        short_title=short_title,
        status="in_force",
        reconciliation_reason="official_match_exact_effective",
        effective=effective,
        promulgated=effective,
        issuer="国务院",
        doc_no="",
        has_full_text=is_unnumbered,
        has_pending_amendment=False,
        body_sha256="0" * 64,
        articles=art_map,
        is_unnumbered=is_unnumbered,
    )


class OfflineArtifactIntegrityTests(unittest.TestCase):
    """Unconditional offline tests (run with or without z3-solver installed)."""

    def test_theorem_word_index_keeps_unicode_boundaries_and_overlapping_keywords(self):
        text = "xtheorem hidden\ntheorem   longer_name\ntheorem\n中文名\ntheorem theorem following"
        self.assertEqual(az3._theorem_words(text), {"longer_name", "中文名", "theorem", "following"})

    def test_committed_artifacts_and_cli_check_pass(self) -> None:
        self.assertEqual(az3.check_committed_outputs(), [])
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(az3.main(["--check"]), 0, err.getvalue())
            self.assertEqual(az3.main(["--check-committed"]), 0, err.getvalue())

        payload = json.loads(az3.OUT_JSON.read_text(encoding="utf-8"))
        summary = payload["summary"]
        findings = payload["findings"]
        self.assertEqual(summary["live_admin_regs_scanned"], 584)
        self.assertEqual(summary["articles_scanned"], 22155)
        self.assertEqual(summary["paragraphs_scanned"], 33156)
        self.assertEqual(summary["unnumbered_admin_regs_scanned"], 22)
        self.assertEqual(summary["unnumbered_lines_scanned"], 2379)
        self.assertEqual(summary["total_findings"], len(findings))
        self.assertGreaterEqual(len(findings), 80)
        self.assertGreaterEqual(summary["by_defect_class"].get("class_a_penalty_inversion", 0), 40)
        self.assertEqual(summary["by_defect_class"].get("class_b_integer_ratio_unsat", 0), 0)
        self.assertGreaterEqual(summary["by_defect_class"].get("class_c_boundary_gap_overlap", 0), 8)
        self.assertGreaterEqual(summary["by_defect_class"].get("class_d_age_period_limitation", 0), 25)
        self.assertGreaterEqual(len(summary["discrete_quorum_rules_verified_sat"]), 4)
        self.assertGreaterEqual(len(summary["explicit_boundary_notes_filtered"]), 5)
        self.assertTrue(all(f["reviewStatus"] == "underReview" for f in findings))
        self.assertTrue(all(f["basis"] == "proved" for f in findings))

    def test_drift_and_tampering_caught_offline(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            j_path = tmp / az3.OUT_JSON.name
            c_path = tmp / az3.OUT_CSV.name
            r_path = tmp / az3.OUT_REPORT.name
            j_bytes = az3.OUT_JSON.read_bytes()
            c_bytes = az3.OUT_CSV.read_bytes()
            r_bytes = az3.OUT_REPORT.read_bytes()

            with (
                patch.object(az3, "OUT_JSON", j_path),
                patch.object(az3, "OUT_CSV", c_path),
                patch.object(az3, "OUT_REPORT", r_path),
            ):
                # Clean baseline
                j_path.write_bytes(j_bytes)
                c_path.write_bytes(c_bytes)
                r_path.write_bytes(r_bytes)
                self.assertEqual(az3.check_committed_outputs(), [])

                # Report BOM / CRLF / drift detection
                r_path.write_bytes(b"\xef\xbb\xbf" + r_bytes)
                self.assertTrue(any("UTF-8 (no BOM)" in e for e in az3.check_committed_outputs()))
                r_path.write_bytes(r_bytes.replace(b"\n", b"\r\n"))
                self.assertTrue(any("UTF-8 (no BOM)" in e for e in az3.check_committed_outputs()))
                r_path.write_bytes(r_bytes.replace(b"584", b"585", 1))
                self.assertTrue(any("out of sync" in e for e in az3.check_committed_outputs()))
                r_path.write_bytes(r_bytes)

                # Tampered boolean replacing int distribution count
                tampered = json.loads(j_bytes)
                tampered["summary"]["by_taxonomy"]["interpretiveGap"] = True
                j_path.write_bytes(az3.render_json_text(tampered).encode("utf-8"))
                self.assertTrue(any("by_taxonomy" in e for e in az3.check_committed_outputs()))

                # Tampered witness arithmetic
                tampered = json.loads(j_bytes)
                f0 = next(f for f in tampered["findings"] if f["kind"] == "penalty-inversion")
                w0 = json.loads(f0["z3_witness"])
                w0["ceiling_inversion"] = not w0["ceiling_inversion"]
                f0["z3_witness"] = json.dumps(w0, ensure_ascii=False, sort_keys=True)
                j_path.write_bytes(az3.render_json_text(tampered).encode("utf-8"))
                c_path.write_bytes(az3.render_csv_text(tampered["findings"]).encode("utf-8"))
                self.assertTrue(any("Inversion flags mismatch" in e for e in az3.check_committed_outputs()))

                # Tampered missing Lean theorem reference
                tampered = json.loads(j_bytes)
                tampered["findings"][0]["lean_decl"] = f"{az3.LEAN_MODULE}.nonexistent_theorem_xyz"
                j_path.write_bytes(az3.render_json_text(tampered).encode("utf-8"))
                c_path.write_bytes(az3.render_csv_text(tampered["findings"]).encode("utf-8"))
                self.assertTrue(any("Missing theorem nonexistent_theorem_xyz" in e for e in az3.check_committed_outputs()))

                # Fabricated unnumbered paragraph citation
                tampered = json.loads(j_bytes)
                tampered["findings"][0]["citation_zh"] = "《测试条例》全文第1款"
                j_path.write_bytes(az3.render_json_text(tampered).encode("utf-8"))
                c_path.write_bytes(az3.render_csv_text(tampered["findings"]).encode("utf-8"))
                self.assertTrue(any("Fabricated unnumbered paragraph citation" in e for e in az3.check_committed_outputs()))

    def _assert_rerendered_row_cases(self, payload, cases) -> None:
        rows = {f["id"]: f for f in payload["findings"]}
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            with (
                patch.object(az3, "OUT_JSON", tmp / az3.OUT_JSON.name),
                patch.object(az3, "OUT_CSV", tmp / az3.OUT_CSV.name),
                patch.object(az3, "OUT_REPORT", tmp / az3.OUT_REPORT.name),
            ):
                for fid, changes, expected_error in cases:
                    with self.subTest(fid=fid, changes=changes):
                        original = rows[fid]
                        original_state = original.copy()
                        original.update(changes)
                        try:
                            payload["summary"].update(az3._finding_statistics(payload["findings"]))
                            az3.OUT_JSON.write_bytes(az3.render_json_text(payload).encode("utf-8"))
                            az3.OUT_CSV.write_bytes(az3.render_csv_text(payload["findings"]).encode("utf-8"))
                            az3.OUT_REPORT.write_bytes(az3.render_report_md(payload).encode("utf-8"))
                            errors = az3.check_committed_outputs()
                            if expected_error is None:
                                self.assertEqual(errors, [])
                            else:
                                self.assertTrue(any(expected_error in e for e in errors), errors)
                                self.assertFalse(any("out of sync" in e or "does not match integer counts" in e for e in errors), errors)
                        finally:
                            original.clear()
                            original.update(original_state)

    def test_lean_registration_rejects_consistently_rerendered_tampering(self) -> None:
        payload = json.loads(az3.OUT_JSON.read_text(encoding="utf-8"))
        fid = "69e5573bbb0e"
        cases = (
            ({"lean_decl": "Wrong.roadTransport_art74_floor_inversion"}, "lean_decl"),
            ({"lean_decl": f"{az3.LEAN_MODULE}.dualUseExport_art42_ceiling_inversion"}, "lean_decl"),
            ({"lean_decl": "roadTransport_art74_floor_inversion"}, "lean_decl"),
            ({"lean_file": "./" + az3.LEAN_FILE}, "lean_file"),
            ({"basis": "mechanical", "lean_decl": "", "lean_file": ""}, "basis"),
            ({"basis": "unknown"}, "basis"),
        )
        self._assert_rerendered_row_cases(payload, [
            (fid, {}, None),
            *((fid, changes, f"Lean registration mismatch for {fid}: {field} ") for changes, field in cases),
        ])

    def test_kind_class_and_witness_downgrade_rejected(self) -> None:
        payload = json.loads(az3.OUT_JSON.read_text(encoding="utf-8"))
        rows = {f["id"]: f for f in payload["findings"]}
        downgrade = dict(basis="mechanical", lean_decl="", lean_file="")
        fid = "69e5573bbb0e"
        cases = [
            (fid, dict(downgrade, kind=kind), f"Invalid kind for {fid}")
            for kind in ("penalty-inversoin", "age-boundary-overlap", "integer-unsat")
        ]
        cases.append((fid, dict(downgrade, defect_class="unknown"), f"Invalid defect_class for {fid}"))
        # Both directions in class C, including the geological multi-tier witness.
        for fid, kind, extra in (
            ("bca4a5998767", "boundary-overlap", {"patch_disjoint_verified": True, "overlap_value": "10000"}),
            ("1b920dd8fe22", "boundary-gap", {"patch_gap_free_verified": True, "uncovered_value": "50000"}),
            ("4141af92326d", "boundary-gap", {"patch_gap_free_verified": True, "uncovered_value": "3"}),
        ):
            changes = dict(downgrade, kind=kind)
            expected = f"{kind.capitalize()} witness kind mismatch for {fid}"
            cases.append((fid, changes, expected))
            # Adding the other kind's required fields must not hide the old witness.
            mixed = dict(json.loads(rows[fid]["z3_witness"]), **extra)
            cases.append((fid, dict(changes, z3_witness=json.dumps(mixed)), expected))
        # A patch flag alone is not an overlap witness, even if the old gap
        # fields were removed instead of retained in a mixed witness.
        fid = "bca4a5998767"
        cases.append((fid, dict(downgrade, kind="boundary-overlap",
                                z3_witness=json.dumps({"patch_disjoint_verified": True})),
                      f"Incomplete boundary-overlap witness for {fid}"))
        # Preserve the geological exception only with a nonempty consistent list.
        fid = "4141af92326d"
        for count in (0, 5, True):
            witness = dict(json.loads(rows[fid]["z3_witness"]), overlap_count=count)
            cases.append((fid, {"z3_witness": json.dumps(witness)},
                          f"Incomplete boundary-overlap witness for {fid}"))
        for fid in ("63902755cca3", "7c970fd04eb0"):
            changes = dict(downgrade, kind="age-boundary-overlap")
            expected = f"Incomplete or mismatched age-boundary-overlap witness for {fid}"
            cases.append((fid, changes, expected))
            mixed = dict(json.loads(rows[fid]["z3_witness"]), overlap_age_years=60,
                         eligibility_range=[0, 60], dismissal_threshold=60, patch_disjoint_verified=True)
            cases.append((fid, dict(changes, z3_witness=json.dumps(mixed)), expected))
        self._assert_rerendered_row_cases(payload, cases)

    def test_boundary_overlap_witness_formats_are_mutually_exclusive(self) -> None:
        payload = json.loads(az3.OUT_JSON.read_text(encoding="utf-8"))
        rows = {f["id"]: f for f in payload["findings"]}
        scalar_id, tier_id = "1b920dd8fe22", "4141af92326d"
        scalar, tiers = (json.loads(rows[fid]["z3_witness"]) for fid in (scalar_id, tier_id))
        self.assertEqual(len(tiers["overlaps"]), 6)
        cases = [(scalar_id, {}, None), (tier_id, {}, None)]
        for fid, witness, extra in (
            (tier_id, tiers, {"overlap_value": scalar["overlap_value"], "overlap_count": 0}),
            (tier_id, tiers, {"overlap_value": scalar["overlap_value"]}),
            (tier_id, tiers, {"overlap_value": None}),
            (scalar_id, scalar, {"overlap_count": 0}),
            (scalar_id, scalar, {"overlaps": [], "overlap_count": 0}),
        ):
            cases.append((fid, {"z3_witness": json.dumps(witness | extra)},
                          f"Incomplete boundary-overlap witness for {fid}"))
        self._assert_rerendered_row_cases(payload, cases)

    def test_unregistered_mechanical_rows_remain_valid(self) -> None:
        payload = json.loads(az3.OUT_JSON.read_text(encoding="utf-8"))
        # Synthetic rows exercise the validator at an unregistered source key;
        # these are not new findings or claims about a mirror provision.
        fid = "69e5573bbb0e"
        original = next(f for f in payload["findings"] if f["id"] == fid)
        mechanical = dict(basis="mechanical", lean_decl="", lean_file="",
                          citation_zh=original["citation_zh"].replace("第74条", "第740条"),
                          provision_id=original["provision_id"].replace("/art74/", "/art740/"))
        cases = [(fid, mechanical, None)]
        for defect_class, kind, witness in (
            ("class_b_integer_ratio_unsat", "integer-unsat", {
                "ratio_lo": "1/2", "ratio_hi": "1/2", "unsat_seats_n": list(range(1, 21, 2)),
                "smallest_solvable_n": 2, "smallest_solvable_excess_d": 1,
                "patch_all_sat_1_to_20": True,
            }),
            ("class_c_boundary_gap_overlap", "boundary-gap", {
                "uncovered_value": "0", "patch_gap_free_verified": True,
                "unit": "yuan", "matched_tokens": ["超过0元", "不足0元"],
            }),
            ("class_c_boundary_gap_overlap", "boundary-overlap", {
                "overlap_value": "0", "patch_disjoint_verified": True,
                "unit": "yuan", "matched_tokens": ["0元以上", "0元以下"],
                "branch_modalities": ["discretionary", "discretionary"],
                "conflict_type": "floor_divergence_with_continuous_ceiling",
                "hi_floor_yuan": "100", "lo_floor_yuan": "0",
                "hi_ceil_yuan": "200", "lo_ceil_yuan": "200",
            }),
            ("class_d_age_period_limitation", "age-boundary-overlap", {
                "overlap_age_years": 60, "eligibility_range": [0, 60],
                "dismissal_threshold": 60, "patch_disjoint_verified": True,
            }),
        ):
            changes = dict(mechanical, defect_class=defect_class, kind=kind, z3_witness=json.dumps(witness),
                           z3_status="unsat_domain_gap" if kind == "integer-unsat" else "sat_counterexample")
            cases.append((fid, changes, None))
        self._assert_rerendered_row_cases(payload, cases)

    def test_lean_registration_article_boundaries_and_shared_proofs(self) -> None:
        title = "道路运输条例"
        base = dict(id="synthetic", reg_short_title=title, kind="penalty-inversion")
        slug = "7c11d2d8e900"
        for art, label, tail, kind, expected in (
            ("74", "第74条", "art74/p1/i2", "penalty-inversion", "proved"),
            ("740", "第740条", "art740", "penalty-inversion", "mechanical"),
            ("74_1", "第74条之一", "art74_1/p1", "penalty-inversion", "mechanical"),
            ("74.01", "第74.01条", "art74.01", "penalty-inversion", "mechanical"),
            ("0", "全文（第9行）", "full/line9", "penalty-inversion", "mechanical"),
            ("74", "第74条 × 《行政复议法》第20条", "art74", "period-limitation-clash", "proved"),
            ("74", "第74条 × 《行政诉讼法》第46条", "art74", "litigation-limitation-clash", "proved"),
        ):
            with self.subTest(art=art, kind=kind):
                basis, decl, file = az3._lean_info(title, art, kind)
                self.assertEqual(basis, expected)
                row = dict(base, kind=kind, citation_zh=f"《{title}》（2026-03-20）{label}",
                           provision_id=f"/cn/admin_reg/{slug}/{tail}",
                           basis=basis, lean_decl=decl, lean_file=file)
                errors: list[str] = []
                az3._check_lean_registration(row, errors)
                self.assertEqual(errors, [])
                if basis == "mechanical":
                    row["lean_decl"] = f"{az3.LEAN_MODULE}.roadTransport_art74_floor_inversion"
                else:
                    row["basis"] = "mechanical"
                az3._check_lean_registration(row, errors)
                self.assertTrue(any("Lean registration mismatch" in e for e in errors), errors)
        # Article prefix or malformed location must not silently become unregistered.
        basis, decl, file = az3._lean_info(title, "74", "penalty-inversion")
        row = dict(base, citation_zh=f"《{title}》第74条", basis=basis, lean_decl=decl, lean_file=file)
        for tail in ("art740", "art74_1", "art74.01", "art74junk", "full", "art74/i1"):
            with self.subTest(tail=tail):
                row["provision_id"] = f"/cn/admin_reg/{slug}/{tail}"
                errors = []
                az3._check_lean_registration(row, errors)
                self.assertTrue(any("article mismatch" in e for e in errors), errors)

    def test_citation_helper_never_fabricates_unnumbered_para(self) -> None:
        p = Paragraph(para_no=0, text="一、测试正文。", line_no=9)
        cit = az3._format_reg_citation("暂行规定", "1955-12-29", 0, p)
        self.assertEqual(cit, "《暂行规定》（1955-12-29）全文（第9行）")
        self.assertNotIn("第0款", cit)
        pid = az3._format_provision_id("行政法规/暂行规定", 0, p)
        self.assertTrue(pid.endswith("/full/line9"))


@unittest.skipUnless(HAS_Z3, "install scripts/search-requirements.txt")
class AdminRegsZ3EngineTests(unittest.TestCase):
    """Exact Z3 solver & anti-false-positive unit tests across all 4 classes."""

    def test_class_a_ceiling_floor_severity_wildlife_and_monotone_filter(self) -> None:
        # 1. Threshold ceiling inversion (Internet Info Reg Art. 19: <5w -> [10w,100w], >=5w -> 3-5x)
        invs, mono, clamped = az3.scan_admin_class_a_sentence(
            "有违法所得的，没收违法所得，处违法所得3倍以上5倍以下的罚款；"
            "没有违法所得或者违法所得不足5万元的，处10万元以上100万元以下的罚款。"
        )
        self.assertEqual(len(invs), 1)
        self.assertTrue(invs[0]["z3"]["ceiling_inversion"])
        self.assertFalse(invs[0]["z3"]["floor_inversion"])
        self.assertEqual(invs[0]["z3"]["witness_x_fen"], 5_000_000)

        # 2. Pure threshold floor inversion (Road Transport Reg Art. 74: <1w -> [3w,6w], >=1w -> 2-10x)
        invs_f, _, _ = az3.scan_admin_class_a_sentence(
            "有违法所得的，没收违法所得，处违法所得2倍以上10倍以下的罚款；"
            "没有违法所得或者违法所得不足1万元的，处3万元以上6万元以下的罚款。"
        )
        self.assertEqual(len(invs_f), 1)
        self.assertFalse(invs_f[0]["z3"]["ceiling_inversion"])
        self.assertTrue(invs_f[0]["z3"]["floor_inversion"])
        self.assertEqual(invs_f[0]["z3"]["witness_x_fen"], 1_000_000)

        # 3. Wildlife zero-catch inversion (Terrestrial Wildlife Reg Art. 32)
        invs_w, _, _ = az3.scan_admin_class_a_sentence(
            "并处以相当于猎获物价值10倍以下的罚款，没有猎获物的处1万元以下罚款。"
        )
        self.assertEqual(len(invs_w), 1)
        self.assertEqual(invs_w[0]["subkind"], "zero_fallback_inversion")
        self.assertEqual(invs_w[0]["z3"]["witness_x_fen"], 100)

        # 4. Consolidation prevents double-counting aggravated sub-clause inside same zero-fallback sentence
        invs_p, _, _ = az3.scan_admin_class_a_sentence(
            "责令改正，没收违法所得，并处违法所得5倍以下的罚款；"
            "没有违法所得的，处10万元以上100万元以下的罚款，情节较重的处100万元以上500万元以下的罚款。"
        )
        self.assertEqual(len(invs_p), 1)
        self.assertEqual(len(invs_p[0].get("aggravated_zero_fallback", [])), 1)

        # 5. Monotone filter: Human Genetic Resources Reg Art. 36 (<100w -> [50w,500w], >=100w -> 5-10x)
        invs_ok, mono_ok, clamped_ok = az3.scan_admin_class_a_sentence(
            "没收违法采集、保藏的人类遗传资源和违法所得，处50万元以上500万元以下罚款，"
            "违法所得在100万元以上的，处违法所得5倍以上10倍以下罚款。"
        )
        self.assertEqual(invs_ok, [])
        self.assertEqual(mono_ok, 1)
        self.assertEqual(clamped_ok, 0)

    def test_class_b_constructive_sat_and_synthetic_unsat(self) -> None:
        for rk in ("shanghai_shipping_council", "medical_accident_panel", "organ_transplant_ethics", "plan_eia_review_group"):
            with self.subTest(rule_kind=rk):
                res = az3.z3_verify_discrete_panel_sat(label=rk, rule_kind=rk)
                self.assertTrue(res["sat"])
                self.assertIsInstance(res["witness"], dict)

        # Synthetic Class B ratio unsat still detected deterministically
        reg = _make_reg(
            "合成差额条例",
            {
                1: (
                    "行政法规/合成差额条例/第001条.md",
                    [Paragraph(1, "候选人数应多于应选委员人数十分之一至五分之一。", line_no=3)],
                )
            },
        )
        res = az3.run_sweep_on_records([reg], xzfy_art20=XZFY_ANCHOR, xzss_art46=XZSS_ANCHOR)
        b_rows = [f for f in res["findings"] if f["defect_class"] == "class_b_integer_ratio_unsat"]
        self.assertEqual(len(b_rows), 1)
        self.assertEqual(json.loads(b_rows[0]["z3_witness"])["unsat_seats_n"], [1, 2, 3, 4])

    def test_class_c_gaps_explicit_equal_guard_and_geological_vs_sibling_tiers(self) -> None:
        # 1. Strict gap (Flight Rules Art. 72) + explicit equal guard (1955 Work Years)
        reg_flight = _make_reg(
            "飞行基本规则",
            {
                72: (
                    "行政法规/飞行基本规则/第072条.md",
                    [Paragraph(1, "水平能见度大于8公里的，按规定高度通过；水平能见度小于8公里的，按管制员指示通过。", line_no=3)],
                )
            },
        )
        reg_1955 = _make_reg(
            "退职退休工作年限暂行规定",
            {
                0: (
                    "行政法规/退职退休工作年限暂行规定/全文.md",
                    [Paragraph(0, "九、剩余的月数，超过六个月的，按一年计算；六个月和不满六个月的，按半年计算。", line_no=10)],
                )
            },
            is_unnumbered=True,
        )
        # 2. Geological Disaster Reg Art. 4 (NO exclusion note -> finding) vs Safety Accident Reg Art. 3 (WITH note -> filtered!)
        tiers_txt = (
            "分为四个等级：(一)特大型：因灾死亡30人以上或者直接经济损失1000万元以上的；"
            "(二)大型：因灾死亡10人以上30人以下或者直接经济损失500万元以上1000万元以下的；"
            "(三)中型：因灾死亡3人以上10人以下或者直接经济损失100万元以上500万元以下的；"
            "(四)小型：因灾死亡3人以下或者直接经济损失100万元以下的。"
        )
        reg_geo = _make_reg(
            "地质灾害防治条例",
            {4: ("行政法规/地质灾害防治条例/第004条.md", [Paragraph(1, tiers_txt, line_no=3)])},
        )
        reg_safe = _make_reg(
            "生产安全事故报告和调查处理条例",
            {
                3: (
                    "行政法规/生产安全事故报告和调查处理条例/第003条.md",
                    [
                        Paragraph(1, tiers_txt, line_no=3),
                        Paragraph(2, "本条第一款所称的“以上”包括本数，所称的“以下”不包括本数。", line_no=5),
                    ],
                )
            },
        )
        res = az3.run_sweep_on_records([reg_flight, reg_1955, reg_geo, reg_safe], xzfy_art20=XZFY_ANCHOR, xzss_art46=XZSS_ANCHOR)
        gaps = [f for f in res["findings"] if f["kind"] == "boundary-gap"]
        ovls = [f for f in res["findings"] if f["kind"] == "boundary-overlap"]
        self.assertEqual([g["reg_short_title"] for g in gaps], ["飞行基本规则"])
        self.assertEqual([o["reg_short_title"] for o in ovls], ["地质灾害防治条例"])
        self.assertEqual(len(res["summary"]["explicit_equal_guards_filtered"]), 1)
        self.assertEqual(len(res["summary"]["explicit_boundary_notes_filtered"]), 1)
        self.assertEqual(json.loads(ovls[0]["z3_witness"])["overlap_count"], 6)

    def test_class_d_reconsideration_litigation_and_anti_fp_guards(self) -> None:
        reg_legacy = _make_reg(
            "城市市容和环境卫生管理条例",
            {
                40: (
                    "行政法规/城市市容和环境卫生管理条例/第040条.md",
                    [
                        Paragraph(
                            1,
                            "当事人对行政处罚决定不服的，可以自接到处罚通知之日起15日内，向作出处罚决定机关的上一级机关申请复议；"
                            "对复议决定不服的，可以自接到复议决定书之日起15日内向人民法院起诉。"
                            "当事人也可以自接到处罚通知之日起15日内直接向人民法院起诉。",
                            line_no=3,
                        )
                    ],
                )
            },
            effective="2017-03-01",
        )
        reg_emergency = _make_reg(
            "集会游行示威法实施条例",
            {
                14: (
                    "行政法规/集会游行示威法实施条例/第014条.md",
                    [Paragraph(1, "负责人对主管公安机关不许可的决定不服的，可以自接到不许可决定书之日起3日内向同级人民政府申请复议。", line_no=3)],
                )
            },
        )
        reg_scenic = _make_reg(
            "风景名胜区条例",
            {
                51: (
                    "行政法规/风景名胜区条例/第051条.md",
                    [Paragraph(1, "有关单位或者个人对责令限期拆除决定不服的，可以在接到责令限期拆除决定之日起15日内，向人民法院起诉。", line_no=3)],
                )
            },
            effective="2026-03-20",
        )
        reg_admin_ruling = _make_reg(
            "特殊标志管理条例",
            {
                12: (
                    "行政法规/特殊标志管理条例/第012条.md",
                    [Paragraph(1, "国务院工商行政管理部门自收到申请之日起3个月内作出裁定，当事人对裁定不服的，可以自收到通知之日起15日内，向国务院工商行政管理部门申请复议。", line_no=3)],
                )
            },
            effective="1996-07-13",
        )
        reg_court_ruling = _make_reg(
            "合成司法裁定条例",
            {
                1: (
                    "行政法规/合成司法裁定条例/第001条.md",
                    [Paragraph(1, "当事人对人民法院作出的裁定不服的，可以在收到裁定之日起10日内申请复议一次。", line_no=3)],
                )
            },
        )
        res = az3.run_sweep_on_records(
            [reg_legacy, reg_emergency, reg_scenic, reg_admin_ruling, reg_court_ruling],
            xzfy_art20=XZFY_ANCHOR,
            xzss_art46=XZSS_ANCHOR,
        )
        by_kind = {}
        for f in res["findings"]:
            by_kind.setdefault(f["kind"], []).append(f)

        # 15-day reconsideration (incl. agency ruling) caught; 3-day emergency & court ruling filtered!
        self.assertEqual(
            sorted(f["reg_short_title"] for f in by_kind["period-limitation-clash"]),
            ["城市市容和环境卫生管理条例", "特殊标志管理条例"],
        )
        self.assertEqual(len(res["summary"]["emergency_or_judicial_reconsiderations_filtered"]), 2)

        # Direct 15-day suits caught; post-reconsideration 15-day suit filtered!
        lit_map = {f["reg_short_title"]: f for f in by_kind["litigation-limitation-clash"]}
        self.assertEqual(set(lit_map), {"城市市容和环境卫生管理条例", "风景名胜区条例"})
        self.assertEqual(lit_map["城市市容和环境卫生管理条例"]["taxonomy"], "legislativeDefect")
        self.assertEqual(lit_map["风景名胜区条例"]["taxonomy"], "interpretiveGap")
        self.assertEqual(len(res["summary"]["post_reconsideration_suits_filtered"]), 1)

    def test_z3_unknown_fails_closed(self) -> None:
        with patch.object(az3.z3.Optimize, "check", autospec=True, return_value=az3.z3.unknown), patch.object(
            az3.z3.Optimize, "reason_unknown", autospec=True, return_value="injected timeout"
        ):
            with self.assertRaisesRegex(RuntimeError, "Z3 unknown for direct litigation min"):
                az3.z3_solve_direct_litigation_clash(15)


if __name__ == "__main__":
    unittest.main()
