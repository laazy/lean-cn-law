"""Unit tests for the 300-statute Layer-1 skeleton & Layer-2 Norm IR compilers."""

from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from build_national_skeleton import (  # noqa: E402
    DEPT_SPECS,
    effective_date_for_record,
    format_sec_def,
    lean_str,
    parse_unnumbered_markdown,
    sec_name_for,
)
import national_norm_extract as extract  # noqa: E402
from national_batch_audit import StatuteRecord  # noqa: E402
from national_norm_extract import (  # noqa: E402
    art_key,
    extract_json_object,
    load_keys,
    normalize_article_key,
    validate_norm,
)
from parsers import Article, Paragraph  # noqa: E402
from verify_national import (  # noqa: E402
    collect_declared_theorems,
    collect_native_national_theorems,
    national_lean_files,
    parse_audit_file,
)


class TestNationalLayer12(unittest.TestCase):
    def test_batched_build_preserves_orphans_and_requires_the_root_once(self):
        import verify_national as verify

        for modules in (["CnLawNational.Orphan"], ["CnLawNational.Orphan", "CnLawNational"]):
            with mock.patch.object(verify, "national_lean_files", return_value=["fixture"]), \
                 mock.patch.object(verify, "check_purity"), \
                 mock.patch.object(verify, "national_lean_modules", return_value=modules), \
                 mock.patch.object(verify, "run_cmd") as run, \
                 mock.patch.object(verify, "collect_native_national_theorems", side_effect=StopIteration):
                with self.assertRaises(StopIteration):
                    verify.main()
                self.assertEqual(run.call_args_list, [
                    mock.call(verify.lean_cmd("lake build CnLawNational.Orphan CnLawNational")),
                    mock.call([sys.executable, "scripts/evaluate_elements.py", "--check"]),
                ])

    def test_concurrent_benchmark_failure_blocks_national(self):
        import verify_national as verify

        def run(command, **kwargs):
            if "scripts/evaluate_elements.py" in command:
                raise RuntimeError("benchmark drift")
            return "'tested' does not depend on any axioms"

        with mock.patch.object(verify, "national_lean_files", return_value=["fixture"]), \
             mock.patch.object(verify, "check_purity"), \
             mock.patch.object(verify, "national_lean_modules", return_value=["CnLawNational"]), \
             mock.patch.object(verify, "run_cmd", side_effect=run), \
             mock.patch.object(verify, "collect_native_national_theorems", return_value=(["tested"], {"tested"})):
            with self.assertRaisesRegex(RuntimeError, "benchmark drift"):
                verify.main()

    def test_nested_audit_name_is_a_regular_national_module(self) -> None:
        import verify_national

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            audit = root / "CnLawNational/AxiomAudit.lean"
            nested = root / "CnLawNational/N/Administrative/AxiomAudit.lean"
            nested.parent.mkdir(parents=True)
            audit.write_text("theorem rootOnly : True := True.intro\n", encoding="utf-8")
            nested.write_text("theorem nestedProbe : True := True.intro\n", encoding="utf-8")
            with mock.patch.object(verify_national, "ROOT", root):
                self.assertEqual(verify_national.national_lean_modules(),
                                 ["CnLawNational.N.Administrative.AxiomAudit"])
                self.assertEqual(collect_declared_theorems(national_lean_files()), {"nestedProbe"})

    def test_skeleton_index_covers_all_300_live_statutes_and_effective_dates(self) -> None:
        idx_path = ROOT / "reports" / "national_300_skeleton_index.json"
        self.assertTrue(idx_path.is_file(), "Missing reports/national_300_skeleton_index.json")
        data = json.loads(idx_path.read_text(encoding="utf-8"))
        self.assertEqual(data["totals"]["live_statutes"], 300)
        self.assertGreaterEqual(data["totals"]["articles_and_bodies"], 23257)
        self.assertGreaterEqual(data["totals"]["paragraphs"], 37866)
        self.assertEqual(len(data["statutes"]), 300)
        self.assertEqual(len(data["departments"]), len(DEPT_SPECS))
        law_ids = [s["law_id"] for s in data["statutes"]]
        self.assertEqual(len(law_ids), len(set(law_ids)), "Duplicate law_id in skeleton index")

        # Post-2026-03-12 revised editions MUST carry their revised mirror effectiveDate
        by_title = {s["short_title"]: s for s in data["statutes"]}
        self.assertEqual(by_title["监狱法"]["effective_date"], "2026-11-01")
        self.assertEqual(by_title["律师法"]["effective_date"], "2026-09-01")
        self.assertEqual(by_title["国防动员法"]["effective_date"], "2026-10-01")

    def test_unnumbered_statutes_use_sequential_paragraph_numbers(self) -> None:
        idx_data = json.loads((ROOT / "reports" / "national_300_skeleton_index.json").read_text(encoding="utf-8"))
        unnumbered = [s for s in idx_data["statutes"] if s["is_unnumbered_body"]]
        self.assertEqual(len(unnumbered), 9)
        for s in unnumbered:
            mod_rel = s["module"].replace(".", "/") + ".lean"
            text = (ROOT / mod_rel).read_text(encoding="utf-8")
            m = re.search(r"def s_0 : Sec := .*?\[(\([^\]]*\))\]", text)
            self.assertIsNotNone(m, f"Missing s_0 subs in {mod_rel}")
            labels = re.findall(r'\("(\d+)", \.inForce\)', m.group(1))
            expected = [str(i) for i in range(1, s["paragraph_count"] + 1)]
            self.assertEqual(labels, expected, f"Non-sequential para labels in {mod_rel}")

    def test_parse_unnumbered_markdown_preserves_line_numbers_and_open_texture(self) -> None:
        raw = "---\ntitle: 测试决定\n---\n\n# 标题\n\n第一段，应当在合理期限内办理。\n\n第二段，可以酌情处理。\n"
        art = parse_unnumbered_markdown("test_dec", "决定/测试.md", raw)
        self.assertEqual([p.para_no for p in art.paragraphs], [1, 2])
        self.assertEqual([p.line_no for p in art.paragraphs], [7, 9])
        self.assertEqual(art.line_no, 7)
        self.assertIn("discretionaryMay", art.open_texture)
        self.assertIn("reasonableScope", art.open_texture)

    def test_effective_date_precedence(self) -> None:
        newer = StatuteRecord(1, "行政法", "测试法", "测试法", "法律/测试法", "2013-01-01", "", "2026-11-01", "readme", False, "deadbeef")
        older = StatuteRecord(2, "行政法", "测试法2", "测试法2", "法律/测试法2", "2024-07-01", "", "2024-07-01", "readme", False, "deadbeef")
        self.assertEqual(effective_date_for_record(newer), "2026-11-01")
        self.assertEqual(effective_date_for_record(older), "2024-07-01")

    def test_lean_str_escapes_control_chars_and_rejects_surrogates(self) -> None:
        self.assertEqual(lean_str('a"b\\c\x01\n'), '"a\\"b\\\\c\\x01\\n"')
        with self.assertRaises(ValueError):
            lean_str("bad\ud800surrogate")

    def test_national_axiom_audit_covers_all_declared_theorems_and_strips_comments(self) -> None:
        files = national_lean_files()
        self.assertGreaterEqual(len(files), 350)
        declared = collect_declared_theorems(files)
        audited = parse_audit_file(ROOT / "CnLawNational" / "AxiomAudit.lean")
        self.assertEqual(declared - audited, set())

        with tempfile.TemporaryDirectory() as td:
            fake_audit = pathlib.Path(td) / "Audit.lean"
            fake_audit.write_text(
                "/- #print axioms Fake.Commented -/\n-- #print axioms Fake.LineComment\n#print axioms Real.Thm\n",
                encoding="utf-8",
            )
            self.assertEqual(parse_audit_file(fake_audit), {"Real.Thm"})

    def test_national_native_audit_matches_public_theorems_exactly_once(self) -> None:
        module = "CnLawNational.S.Example"
        first, second = f"{module}.first", f"{module}.second"

        def collect(audited):
            inventory = {
                "theorems": [{"name": name, "module": module} for name in (first, second)],
                "audited": audited,
            }
            with mock.patch("verify_national.run_native_inventory_query", return_value=inventory):
                return collect_native_national_theorems([module])

        self.assertEqual(collect([second, first]), ([first, second], {first, second}))
        # Nat.add has a valid axiom-free Lean output but is not a theorem of this layer.
        for commands, reason, name in (
            ([first, second, "Nat.add"], "unexpected", "Nat.add"),
            ([second, first, first], "duplicate", first),
            ([first], "missing", second),
        ):
            with self.subTest(commands=commands):
                with self.assertRaises(RuntimeError) as caught:
                    collect(commands)
                self.assertIn(reason, str(caught.exception))
                self.assertIn(name, str(caught.exception))

        with self.assertRaises(RuntimeError) as caught:
            collect([first, "Nat.add"])
        self.assertIn(second, str(caught.exception))
        self.assertIn("Nat.add", str(caught.exception))

    def test_sec_name_and_format(self) -> None:
        self.assertEqual(sec_name_for(47), "s_47")
        self.assertEqual(sec_name_for("17_1"), "s_17_1")
        art = Article(
            law_id="cn_06_015",
            article_no=47,
            header_raw="第四十七条",
            paragraphs=[Paragraph(para_no=1, text="经济补偿按劳动者在本单位工作的年限支付。", line_no=3)],
            open_texture=[],
            source_file="法律/劳动合同法/第47条.md",
            line_no=1,
        )
        defn = format_sec_def("cn_06_015", art)
        self.assertIn("def s_47 : Sec :=", defn)
        self.assertIn('("1", .inForce)', defn)

    def test_normalize_article_key_handles_suffixes_and_chinese_numerals(self) -> None:
        self.assertEqual(normalize_article_key(47), "47")
        self.assertEqual(normalize_article_key("第四十七条"), "47")
        self.assertEqual(normalize_article_key("第120条之一"), "120_1")
        self.assertEqual(normalize_article_key("第120条之六"), "120_6")
        self.assertEqual(normalize_article_key("第一百三十三条之一"), "133_1")
        self.assertEqual(normalize_article_key("全文"), "0")
        self.assertIsNone(normalize_article_key(True))
        self.assertIsNone(normalize_article_key(None))

    def test_validate_norm_preserves_full_fields_on_revalidation(self) -> None:
        text = "甲" * 220 + "尾"
        art = Article(
            law_id="demo", article_no=1, header_raw="第一条",
            paragraphs=[Paragraph(para_no=1, text=text, line_no=1)],
            open_texture=[], source_file="demo.md", line_no=1,
        )
        for delta in (-1, 0, 1):
            with self.subTest(delta=delta):
                fields = {
                    "who": "甲" * (160 + delta),
                    "what": "乙" * (300 + delta),
                    "when": "丙" * (120 + delta),
                    "amt": "1" * (179 + delta) + "元",
                    "scope": "丁" * (120 + delta),
                    "quote": text[:220 + delta],
                    "cond": [str(i) + "甲" * (179 + delta) for i in range(6 + delta)],
                    "exc": [str(i) + "乙" * (179 + delta) for i in range(6 + delta)],
                }
                raw = dict(article="1", para=1, kind="duty", **fields)
                clean, error = validate_norm(raw, "demo", {"1": art})
                self.assertIsNone(error)
                self.assertIsNotNone(clean)
                for key, value in fields.items():
                    self.assertEqual(clean[key], value, key)
                self.assertEqual(validate_norm(clean, "demo", {"1": art}), (clean, None))

    def test_validate_norm_fail_closed_gates(self) -> None:
        art = Article(
            law_id="cn_06_015",
            article_no=47,
            header_raw="第四十七条",
            paragraphs=[
                Paragraph(para_no=1, text="经济补偿按劳动者在本单位工作的年限，每满一年支付一个月工资的标准向劳动者支付。", line_no=3),
                Paragraph(para_no=2, text="劳动者月工资高于三倍的，向其支付经济补偿的年限最高不超过十二年。", line_no=5),
            ],
            open_texture=[],
            source_file="法律/劳动合同法/第47条.md",
            line_no=1,
        )
        art_ins = Article(
            law_id="cn_08_001",
            article_no="120_6",
            header_raw="第一百二十条之六",
            paragraphs=[Paragraph(para_no=1, text="明知是宣扬恐怖主义、极端主义的图书而非法持有，情节严重的，处三年以下有期徒刑。", line_no=3)],
            open_texture=[],
            source_file="法律/刑法/第120条之六.md",
            line_no=1,
        )
        amap = {art_key(art.article_no): art, art_key(art_ins.article_no): art_ins}

        # Valid norm passes (including Chinese numeral and 之六 inserted article)
        ok, err = validate_norm(
            {
                "article": "第四十七条",
                "para": 1,
                "kind": "duty",
                "who": "用人单位",
                "what": "按工作年限支付经济补偿",
                "quote": "每满一年支付一个月工资的标准向劳动者支付。",
            },
            "cn_06_015",
            amap,
        )
        self.assertIsNone(err)
        self.assertIsNotNone(ok)

        ok_ins, err_ins = validate_norm(
            {
                "article": "第120条之六",
                "para": "1",
                "kind": "penalty",
                "who": "行为人",
                "what": "非法持有宣扬恐怖主义图书情节严重处三年以下有期徒刑",
                "quote": "明知是宣扬恐怖主义、极端主义的图书而非法持有，情节严重的，处三年以下有期徒刑。",
            },
            "cn_08_001",
            amap,
        )
        self.assertIsNone(err_ins)
        self.assertEqual(ok_ins["article"], "120_6")

        # Strict fail-closed on None / missing para / bool para / non-str fields
        for bad_row, expected_err in [
            ({"article": "47", "para": 1, "kind": "duty", "who": None, "what": "x", "quote": "每满一年支付一个月工资"}, "invalid_who_or_what"),
            ({"article": "47", "kind": "duty", "who": "用人单位", "what": "x", "quote": "每满一年支付一个月工资"}, "missing_para"),
            ({"article": "47", "para": True, "kind": "duty", "who": "用人单位", "what": "x", "quote": "每满一年支付一个月工资"}, "invalid_para"),
            ({"article": "47", "para": 1.9, "kind": "duty", "who": "用人单位", "what": "x", "quote": "每满一年支付一个月工资"}, "invalid_para"),
            ({"article": "47", "para": 1, "kind": "duty", "who": "用人单位", "what": "x", "when": 123, "quote": "每满一年支付一个月工资"}, "invalid_qualifier"),
        ]:
            res, rerr = validate_norm(bad_row, "cn_06_015", amap)
            self.assertIsNone(res, f"Expected rejection for {bad_row}")
            self.assertEqual(rerr, expected_err)

        # Cross-paragraph quote misattribution MUST be rejected fail-closed
        bad, err = validate_norm(
            {
                "article": "47",
                "para": 1,
                "kind": "duty",
                "who": "用人单位",
                "what": "最高不超过十二年",
                "quote": "向其支付经济补偿的年限最高不超过十二年",
            },
            "cn_06_015",
            amap,
        )
        self.assertIsNone(bad)
        self.assertEqual(err, "quote_mismatch")

    def test_extraction_limits_results_to_requested_paragraphs(self) -> None:
        articles = {
            a: Article(
                law_id="demo", article_no=a, header_raw="", open_texture=[], source_file="demo.md", line_no=1,
                paragraphs=[Paragraph(para_no=p, text=f"合成样本{a}条{p}款甲应通知乙。", line_no=p)
                            for p in range(1, count + 1)],
            )
            for a, count in [(1, 2), (2, 1), (3, 17)]
        }

        def norm(a, p, kind="duty"):
            return dict(article=str(a), para=p, kind=kind, who="甲", what="通知乙",
                        quote=articles[a].paragraphs[p - 1].text)

        responses = [
            ({"norms": norms}, "offline") for norms in [
                [norm(2, 1), norm(1, 1), norm(1, 1, "procedure")],
                [norm(1, 2)],
                [norm(3, 15)],
                [norm(3, 17)],
                [norm(1, 1, "right"), norm(1, 2), norm(3, 17), norm(3, 16)],
            ]
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "reports").mkdir()
            meta = dict(law_id="demo", title_zh="合成样本", mirror_path="demo.md", department_en="demo")
            (root / "reports/national_300_skeleton_index.json").write_text(
                json.dumps({"statutes": [meta]}), encoding="utf-8",
            )
            args = SimpleNamespace(
                out_dir=root, keys_file=None, mirror=root, deepseek_model=None,
                depts=None, limit_statutes=None, max_articles=1, max_chars=2800,
                deepseek_workers=1, step_workers=0, skip_repair=False,
            )
            live = [SimpleNamespace(mirror_path="demo.md", articles=articles)]

            def rows(name):
                return [json.loads(line) for line in (root / name).read_text(encoding="utf-8").splitlines()]

            with (
                mock.patch.object(extract, "ROOT", root),
                mock.patch.object(extract, "load_keys", return_value={"deepseek": {}}),
                mock.patch.object(extract, "load_live_300_complete", return_value=live),
                mock.patch.object(extract, "call_llm", side_effect=responses) as llm,
            ):
                self.assertEqual(extract.run_extraction(args), 0)

            batches = rows("batches.jsonl")
            self.assertEqual([len(b["accepted"]) for b in batches], [2, 0, 0, 1])
            self.assertEqual([b["outside_request"] for b in batches],
                             [["2#1"], ["1#2"], ["3#15"], []])
            self.assertEqual(batches[2]["rejected_reasons"], {"outside_request": 1})
            repair_prompt = llm.call_args.args[2]
            self.assertIn("合成样本1条2款", repair_prompt)
            self.assertIn("合成样本2条1款", repair_prompt)
            self.assertIn("合成样本3条15款", repair_prompt)
            self.assertNotIn("合成样本1条1款", repair_prompt)
            repair, = rows("repair.jsonl")
            self.assertEqual(repair["outside_request"], ["1#1", "3#17"])
            self.assertEqual(repair["rejected_count"], 2)
            self.assertEqual(
                [(n["article"], n["para"], n["kind"]) for n in rows("verified_norms.jsonl")],
                [("1", 1, "duty"), ("1", 1, "procedure"), ("3", 17, "duty"),
                 ("1", 2, "duty"), ("3", 16, "duty")],
            )

    def test_step_default_base_url_uses_official_endpoint(self) -> None:
        with mock.patch.dict(os.environ, {"STEP_API_KEY": "dummy"}, clear=True):
            keys = load_keys(None)
            self.assertEqual(keys["step"]["base_url"], "https://api.stepfun.com/v1")

    def test_extract_json_object_handles_fences(self) -> None:
        raw = '```json\n{"norms": [{"article": "1"}]}\n```'
        parsed = extract_json_object(raw)
        self.assertEqual(len(parsed["norms"]), 1)

    def test_validate_norm_rejects_unicode_superscript_para(self) -> None:
        art = Article(
            law_id="cn_06_015",
            article_no=47,
            header_raw="第四十七条",
            paragraphs=[Paragraph(para_no=1, text="经济补偿按劳动者在本单位工作的年限支付。", line_no=3)],
            open_texture=[],
            source_file="法律/劳动合同法/第47条.md",
            line_no=1,
        )
        res, err = validate_norm(
            {
                "article": "47",
                "para": "²",
                "kind": "duty",
                "who": "用人单位",
                "what": "支付补偿",
                "quote": "经济补偿按劳动者在本单位工作的年限支付。",
            },
            "cn_06_015",
            {"47": art},
        )
        self.assertIsNone(res)
        self.assertEqual(err, "invalid_para")

    def test_resume_uses_only_current_batches_and_repairs(self) -> None:
        articles = {
            a: Article(
                law_id="demo", article_no=a, header_raw="", open_texture=[], source_file="demo.md", line_no=1,
                paragraphs=[Paragraph(para_no=1, text=f"样本第{a}条甲应通知乙。", line_no=1)],
            )
            for a in (1, 2)
        }

        def norm(a):
            return dict(article=str(a), para=1, kind="duty", who="甲", what="通知乙",
                        quote=articles[a].paragraphs[0].text)

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "reports").mkdir()
            meta = dict(law_id="demo", title_zh="合成样本", mirror_path="demo.md", department_en="demo")
            (root / "reports/national_300_skeleton_index.json").write_text(
                json.dumps({"statutes": [meta]}), encoding="utf-8",
            )
            args = SimpleNamespace(
                out_dir=root, keys_file=None, mirror=root, deepseek_model=None,
                depts=None, limit_statutes=None, max_articles=1, max_chars=2800,
                deepseek_workers=1, step_workers=0, skip_repair=False,
            )
            live = [SimpleNamespace(mirror_path="demo.md", articles=articles, sha256="v1")]

            def rows(name):
                return [json.loads(line) for line in (root / name).read_text(encoding="utf-8").splitlines()]

            def run(*answers):
                responses = [({"norms": norms}, "offline") for norms in answers]
                with (
                    mock.patch.object(extract, "ROOT", root),
                    mock.patch.object(extract, "load_keys", return_value={"deepseek": {}}),
                    mock.patch.object(extract, "load_live_300_complete", return_value=live),
                    mock.patch.object(extract, "call_llm", side_effect=responses) as llm,
                ):
                    self.assertEqual(extract.run_extraction(args), 0)
                    self.assertEqual(llm.call_count, len(answers))
                return [n["quote"] for n in rows("verified_norms.jsonl")]

            both = [norm(1)["quote"], norm(2)["quote"]]
            self.assertEqual(run([norm(1)], [], [norm(2)]), both)
            self.assertEqual(run(), both)
            second = articles.pop(2)
            self.assertEqual(run(), both[:1])
            articles[2] = second
            self.assertEqual(run(), both)
            # A complete last record need not end in a newline.
            for name in ("batches.jsonl", "repair.jsonl"):
                path = root / name
                path.write_bytes(path.read_bytes().rstrip(b"\n"))
            args.max_articles = 2
            self.assertEqual(run([norm(1), norm(2)]), both)
            args.max_articles = 1
            articles[2].paragraphs[0].text += "内容变化"
            updated = [norm(1)["quote"], norm(2)["quote"]]
            self.assertEqual(run([], [norm(2)]), updated)
            live[0].sha256 = "v2"
            self.assertEqual(run([norm(1)], [], [norm(2)]), updated)
            self.assertEqual(run(), updated)
            self.assertEqual(len(rows("batches.jsonl")), 6)
            self.assertEqual(len(rows("repair.jsonl")), 3)
            self.assertEqual(rows("repair.jsonl")[-1]["item_ids"], ["demo__2"])

            # Legacy rows without provenance cannot establish coverage or suppress repair.
            for name in ("batches.jsonl", "repair.jsonl"):
                old = rows(name)[-1]
                old.pop("request_sha256")
                (root / name).write_text(json.dumps(old) + "\n", encoding="utf-8")
            self.assertEqual(run([norm(1)], [], [norm(2)]), updated)

            # A matching fingerprint alone cannot authenticate invalid accepted rows.
            repair = rows("repair.jsonl")[-1]
            repair["accepted"][0]["quote"] = "不在该款中的引文"
            (root / "repair.jsonl").write_text(json.dumps(repair) + "\n", encoding="utf-8")
            self.assertEqual(run([norm(2)]), updated)

            # The same repair group and article can now need a different paragraph.
            articles[2].paragraphs.append(Paragraph(para_no=2, text="样本新增第二款。", line_no=2))
            extra = dict(norm(2), para=2, quote="样本新增第二款。")
            self.assertEqual(run([norm(2)], [extra]), updated + [extra["quote"]])
            self.assertEqual(run(), updated + [extra["quote"]])

    def test_layer2_norm_coverage_report_and_exports_present(self) -> None:
        cov_path = ROOT / "reports" / "national_300_norm_coverage.json"
        self.assertTrue(cov_path.is_file(), "Missing reports/national_300_norm_coverage.json")
        cov = json.loads(cov_path.read_text(encoding="utf-8"))
        t = cov["totals"]
        self.assertEqual(t["statutes_total"], 300)
        self.assertEqual(t["statutes_with_norms"], 300)
        self.assertGreaterEqual(t["article_coverage_pct"], 99.0)
        self.assertGreaterEqual(t["paragraph_coverage_pct"], 99.0)
        self.assertGreaterEqual(t["norms_compiled"], 45000)
        self.assertEqual(t["rejected_at_compile"], {})
        self.assertEqual(len(cov["by_department"]), len(DEPT_SPECS))
        self.assertTrue((ROOT / "CnLawNational" / "N" / "Index.lean").is_file())
        self.assertTrue((ROOT / "results" / "national_300_norms" / "numeric_penalty_catalog.jsonl").is_file())
        self.assertTrue((ROOT / "results" / "national_300_norms" / "norm_tension_candidates.jsonl").is_file())


if __name__ == "__main__":
    unittest.main()
