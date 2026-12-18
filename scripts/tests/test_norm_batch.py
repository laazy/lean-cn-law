from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from norm_batch import CorpusIndex, compile_lines, render_lean
from norm_sources import Position, Rejection


FIXTURE = Path(__file__).with_name("fixtures") / "norm_candidates.jsonl"


class NormBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = CorpusIndex()
        cls.lines = FIXTURE.read_bytes().splitlines()
        cls.rows = [json.loads(line) for line in cls.lines]

    def first(self):
        return deepcopy(self.rows[0])

    def check(self, row):
        return compile_lines([json.dumps(row)], self.index)

    def rejected(self, row, code, field):
        self.assertEqual(self.check(row)["rejected"], [dict(line=1, field=field, code=code)])

    def test_mixed_batch_and_reproducible_lean(self):
        result = compile_lines(self.lines, self.index)
        self.assertEqual([x["line"] for x in result["accepted"]], [1, 2])
        self.assertEqual([x["semantic_review"] for x in result["accepted"]], ["pending", "pending"])
        self.assertEqual(result["accepted"][0]["validity_bases"], ["edition"])
        self.assertEqual(result["accepted"][1]["validity_bases"], ["edition"] * 4)
        self.assertEqual(result["counts"]["by_reason"], {"quote_mismatch": 1, "no_longer_effective": 1})
        self.assertEqual(result["rejected"][1], dict(line=4, code="no_longer_effective", field="refs[0]"))
        lean = render_lean(result)
        self.assertEqual(lean, render_lean(compile_lines(self.lines, self.index)))
        self.assertIn("def record_2", lean)
        self.assertNotIn("def record_3", lean)
        self.assertIn("CorpusPosition.resolveAt", lean)
        self.assertIn(".determined .inForce", lean)

    def test_proof_batches_check_the_source_and_every_reference_in_order(self):
        row = deepcopy(self.rows[1])
        row["refs"] *= 6  # several full batches and a non-empty tail
        lean = render_lean(self.check(row), self.index)
        expressions = ["record_1.source", *(
            f"(record_1.targets[{i}]'(by decide))" for i in range(len(row["refs"]))
        )]
        paths = [line.strip() for line in lean.splitlines() if "TextPosition.ofPath?" in line]
        validity = [line.strip() for line in lean.splitlines() if "CorpusPosition.resolveAt " in line]
        self.assertEqual(len(paths), len(expressions))
        self.assertEqual(len(validity), len(expressions))
        for expr, path, check in zip(expressions, paths, validity):
            self.assertIn(f"= some {expr})", path)
            self.assertIn(f"resolveAt {expr} record_1.asOf", check)
            self.assertIn(".determined .inForce _ => true | _ => false) = true", check)
        self.assertEqual(lean.count(" := by decide +kernel"), 3)

    def test_provenance_rejections(self):
        for key in ("model", "prompt", "schema"):
            row = self.first()
            del row[key]
            with self.subTest(key=key):
                self.rejected(row, "missing_field", "rule." + key)
        row = self.first()
        row["schema"] = "future-version"
        self.rejected(row, "unsupported_schema", "schema")
        row = self.first()
        row["source"]["sha256"] = "0" * 64
        self.rejected(row, "wrong_snapshot", "source")

    def test_excerpt_uses_printed_path_and_physical_slot_for_owner_and_reference(self):
        # 财税〔2018〕164号, part IV. Parts I–III are outside the pinned excerpt.
        row = json.loads(FIXTURE.with_name("norm_excerpt.jsonl").read_bytes())
        excerpt = row["source"]
        self.assertEqual(excerpt["path"], [4])
        slot = '⟨Generated.IitTransitionNotice.sec_0, "4", some 0⟩'
        result = self.check(row)
        self.assertEqual(result["rejected"], [])
        lean = render_lean(result, self.index)
        self.assertIn(slot, lean)
        self.assertIn('⟨0, 0⟩, [4]⟩', lean)
        self.assertEqual(render_lean(result), lean)

        # Supply an extra target to exercise the structural reference check.
        other = deepcopy(self.rows[1])
        other["refs"].append(excerpt)
        lean = render_lean(self.check(other), self.index)
        self.assertIn(slot, lean)
        self.assertIn('⟨Generated.LaborContractLaw.sec_14, "2", some 1⟩', lean)
        self.assertIn('⟨14, 0⟩, [2, 3]⟩', lean)
        self.assertIn('⟨Generated.LaborContractLaw.sec_39, "", none⟩', lean)

        excerpt["path"] = [1]
        self.rejected(row, "missing_path", "source")
        self.rejected(other, "missing_path", "refs[3]")

    def test_wrong_scoped_quote_even_when_real_elsewhere(self):
        row = self.first()
        row["quote"] = "人民法院应当按劳务关系处理。"
        corpus_path = self.index.meta[row["source"]["corpus"]]["local_file"]
        self.assertIn(row["quote"], self.index.raw[corpus_path])
        self.rejected(row, "quote_mismatch", "quote")
        row["quote"] = "应当 按劳动关系处理。"
        self.rejected(row, "quote_mismatch", "quote")

    def test_nested_path_and_wrong_parent(self):
        row = deepcopy(self.rows[1])
        row["source"]["path"] = [2, 30]
        self.rejected(row, "missing_path", "source")
        row["source"]["path"] = [2, 1]
        self.rejected(row, "quote_mismatch", "quote")
        row["source"]["path"] = [True]
        self.rejected(row, "invalid_integer", "source.path")

    def test_effective_day_excludes_repealed_sibling(self):
        row = deepcopy(self.rows[3])
        row["as_of"] = "2025-08-31"
        self.assertEqual(self.check(row)["counts"]["accepted"], 1)
        row["as_of"] = "2025-09-01"
        self.rejected(row, "no_longer_effective", "refs[0]")
        row["as_of"] = "2020-12-31"
        self.rejected(row, "not_yet_effective", "source")
        row["as_of"] = "2025-02-29"
        self.rejected(row, "invalid_date", "as_of")

    def test_dated_and_undated_targets(self):
        row = self.first()
        p = row["source"].copy()
        row["refs"] = [p]
        p["article"] = 999
        self.rejected(row, "missing_path", "refs[0]")
        p.update(article=33, path=[1])
        self.assertEqual(self.check(row)["accepted"][0]["validity_bases"], ["edition", "edition"])
        p.update(article=32, path=[])
        self.assertEqual(self.check(row)["accepted"][0]["validity_bases"], ["edition", "edition"])

    def test_deep_path_uses_same_edition_window_as_lean(self):
        law = "income_tax_impl"
        p = Position(law, self.index.meta[law]["sha256"], 6, 0, (1, 5, 4))
        self.assertTrue(self.index.locate(p, "source"))
        self.assertEqual(self.index.evidence(p, 20190101, "source"), "edition")
        with self.assertRaises(Rejection) as error:
            self.index.evidence(p, 20181231, "source")
        self.assertEqual(error.exception.code, "not_yet_effective")

    def test_deeper_child_inherits_nearest_override(self):
        law = "income_tax_impl"
        p = Position(law, self.index.meta[law]["sha256"], 6, 0, (1, 5, 4))
        old_windows = self.index.windows
        self.index.windows = {**old_windows, (law, 1, 6, 0, (1, 5)): (20190101, (20250101, "repealed"))}
        try:
            self.assertEqual(self.index.evidence(p, 20241231, "source"), "provision")
            with self.assertRaises(Rejection) as error:
                self.index.evidence(p, 20250101, "source")
            self.assertEqual(error.exception.code, "no_longer_effective")
        finally:
            self.index.windows = old_windows

    def test_broad_quote_cannot_hide_partial_repeal(self):
        row = self.first()
        row["source"]["path"] = []
        row["quote"] = "人民法院应当按劳务关系处理。"
        row["as_of"] = "2025-08-31"
        self.assertEqual(self.check(row)["counts"]["accepted"], 1)
        row["as_of"] = "2025-09-01"
        self.rejected(row, "quote_overlaps_inactive_text", "quote")
        row["quote"] = "人民法院应当按劳动关系处理。"
        self.assertEqual(self.check(row)["counts"]["accepted"], 1)

    def test_ascii_parentheses_in_pinned_corpus(self):
        law = "annual_leave_regulation"
        path = (1, 1)
        candidates = self.index.excerpts((law, 4, 0))
        self.assertIn(path, candidates)

    def test_historical_version_cutover(self):
        row = deepcopy(self.rows[1])
        old = self.index.meta["labor_contract_law_2007"]
        row["source"].update(corpus=old["id"], sha256=old["sha256"])
        row["refs"] = []
        row["as_of"] = "2013-06-30"
        self.assertEqual(self.check(row)["counts"]["accepted"], 1)
        row["as_of"] = "2013-07-01"
        self.rejected(row, "no_longer_effective", "source")

    def test_literal_whitespace_and_excluded_heading(self):
        row = deepcopy(self.rows[1])
        row["source"]["path"] = [2]
        exact = "（一）劳动者在该用人单位连续工作满十年的；\n\n（二）"
        row["quote"] = exact
        self.assertEqual(self.check(row)["counts"]["accepted"], 1)
        row["quote"] = exact.replace("\n\n", "\n")
        self.rejected(row, "quote_mismatch", "quote")
        law = "civil_code_security_interp"
        p = Position(law, self.index.meta[law]["sha256"], 36, 0, (4, 1))
        with self.assertRaises(Rejection) as catch:
            self.index.locate(p, "source")
        self.assertEqual(catch.exception.code, "missing_path")

    def test_bad_input_does_not_drop_good_neighbour(self):
        result = compile_lines([b"  ", b"{", b'{"schema":"a","schema":"b"}', self.lines[0]], self.index)
        self.assertEqual([x["code"] for x in result["rejected"]], ["invalid_json", "duplicate_key"])
        self.assertEqual([x["line"] for x in result["accepted"]], [4])
        row = self.first()
        row["what"] = 'An actual quotation: "example", a \\ and a tab\t.'
        lean = render_lean(self.check(row))
        self.assertIn('\\"example\\"', lean)
        self.assertIn('a \\\\ and a tab\\t', lean)
        self.assertEqual(compile_lines([], self.index)["counts"], dict(accepted=0, rejected=0, by_reason={}))
