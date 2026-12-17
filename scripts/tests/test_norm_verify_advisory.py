"""Selection checks belong to the advisory bridge, not the shared parser."""

import contextlib
import io
import json
import pathlib
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from build_norm_verify import (REGISTRATIONS, ROOT, load_national_index, normalize_include_relpath,
                               registered_sources, registration_candidates, render, render_argument,
                               resolve_discovered, with_validity_snapshots, national_validity_anchors)
from legal_numeric_parse import parse_at
from norm_verify_advisory import anchor, parse_diagnostic_span


def parsed_article_units(body):
    from parsers import parse_single_markdown
    from generation.build_norm_verify import independently_pinned_units
    articles = parse_single_markdown("fixture", pathlib.Path("fixture.md"), "fixture.md",
                                     source_bytes=body.encode("utf-8"))
    return independently_pinned_units({}, 1, 0, parsed_articles=articles)


def excerpt_mappings(excerpts):
    from generation.build_norm_verify import text_mapping_inventory
    return text_mapping_inventory([
        dict(law="fixture", edition="v1", article=1, suffix=0, paragraph=path,
             quotation=quote, module="Fixture.A", declaration=f"Fixture.rule_{i}",
             directModel=True, registration="registered", mappedText=[dict(terms=words)])
        for i, (path, quote, words) in enumerate(excerpts)])


def article_mappings(units, terms):
    return excerpt_mappings((path, units[path], [term]) for path, term in terms.items())


class NormVerifyAdvisoryTest(unittest.TestCase):
    def test_combined_gates_share_only_exact_imports_and_only_within_one_run(self):
        from generation import build_norm_verify as verifier

        calls = []
        def gate(registrations, base, *, discover):
            self.assertEqual(base, "base")
            for imports in (("A",), ("A",), ("B",)):
                calls.append(discover.keywords["scan"](imports))

        args = ["build_norm_verify.py", "--required-base", "base", "--require-complete-base", "base"]
        with patch.object(sys, "argv", args), \
                patch.object(verifier, "scan_compiled_bindings", side_effect=lambda modules: modules[0]) as scan, \
                patch.object(verifier, "verify_required_projections", side_effect=gate), \
                patch.object(verifier, "verify_complete_articles") as complete:
            def second_gate(registrations, base, *, discover):
                calls.append(discover.keywords["scan"](("B",)))
            complete.side_effect = second_gate
            verifier.main()
            verifier.main()
            self.assertEqual(calls, ["A", "A", "B", "B"] * 2)
            self.assertEqual(scan.call_count, 4)
            complete.side_effect = SystemExit("incomplete articles")
            with self.assertRaisesRegex(SystemExit, "incomplete articles"):
                verifier.main()
            with patch.object(sys, "argv", args[:-1] + ["different"]), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    verifier.main()

    def test_repeated_excerpt_cannot_gain_coverage_from_two_longer_quotes(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        unit = "甲机关；乙机关。"
        units = parsed_article_units("第一条 "+unit+"\n"+unit)
        for left, right, expected in (("甲", "乙", 8), ("甲机关", "乙", 10), ("甲机关", "乙机关", 12)):
            with self.subTest(left=left, right=right):
                excerpts = [("1", "甲机关；", [left]), ("1", "乙机关。", [right]),
                            ("1", "机关", ["机关"]), ("2", unit, [unit])]
                mappings = excerpt_mappings(excerpts)
                records = [dict(path=p, quote=q, verified=True) for p, q, _ in excerpts]
                result = full_article_conclusion(units, mappings, records, mappings)
                self.assertEqual((result["mapped"], result["extracted"]), (expected, expected))
                self.assertEqual(result["status"], "complete" if expected == 12 else "partial")
                self.assertEqual(result["ambiguousSourceSpans"],
                                 [dict(start=1, end=3, text="机关"), dict(start=5, end=7, text="机关")])
                row = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture.A"])
                self.assertEqual(complete_article_errors([], [row], {"Fixture.A"}), [])

    def test_subitem_addresses_excluded_but_body_numbers_remain_material(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        for label in ("1.", "1．", "1、", "（1）"):
            for quantity in ("", "1份"):
                with self.subTest(label=label, quantity=quantity):
                    item = f"（一）公开：\n{label}核对{quantity}。"
                    units = parsed_article_units(f"第一条 甲：\n{item}\n乙：\n{item}")
                    mappings = excerpt_mappings([("1", units["1"], ["甲"]), ("2", units["2"], ["乙"]),
                                                 ("1.1", item, ["公开", "核对"]), ("2.1", item, ["公开", "核对"])])
                    records = [dict(path=p, quote=item, verified=True) for p in ("1.1", "2.1")]
                    result = full_article_conclusion(units, mappings, records, mappings[2:])
                    row = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture.A"])
                    errors = complete_article_errors([], [row], {"Fixture.A"})
                    if quantity:
                        error, = errors
                        self.assertEqual([g["text"] for g in error["sourceGaps"]], ["1份", "1份"])
                    else:
                        self.assertEqual(errors, [])
                        self.assertEqual(result["material"], 10)

    def test_duplicate_subitem_numbers_are_not_trusted_addresses(self):
        from generation.build_norm_verify import full_article_conclusion
        units = parsed_article_units("第一条 甲：\n（一）公开：\n1.核对。\n1.报送。")
        result = full_article_conclusion(units, [], [], [])
        self.assertEqual(result["material"], 9)

    def test_repeated_numbered_items_use_structural_offsets(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        for second in ("公开", "报送"):
            units = parsed_article_units("第一条 甲：\n（一）公开。\n乙：\n（一）"+second+"。")
            mappings = article_mappings(units, {"1": "甲", "2": "乙", "1.1": "公开", "2.1": second})
            verified = [r for r in mappings if "." in r["key"][4]]
            for parent_records in (False, True):
                with self.subTest(second=second, parent_records=parent_records):
                    records = [dict(path=p.split(".")[0] if parent_records else p,
                                    quote=units[p], verified=True) for p in ("1.1", "2.1")]
                    result = full_article_conclusion(units, mappings, records, verified)
                    self.assertEqual((result["material"], result["mapped"], result["extracted"]), (6, 6, 4))
                    # The child projections do not verify the two introductions.
                    self.assertEqual(result["status"], "partial")
                    self.assertEqual(result["unmappedSourceSpans"], [])
                    self.assertEqual(result["ambiguousSourceSpans"], [])
                    self.assertFalse(result["unresolvedMappingLocation"])
                    row = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture.A"])
                    self.assertEqual(complete_article_errors([], [row], {"Fixture.A"}), [])

    def test_item_address_exclusion_preserves_unmapped_body_numerals(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        units = parsed_article_units("第一条 甲：\n（一）公开一结果。\n乙：\n（一）公开一结果。")
        mappings = article_mappings(units, {"1": "甲", "2": "乙", "1.1": "公开", "2.1": "公开"})
        records = [dict(path=p, quote=units[p], verified=True) for p in ("1.1", "2.1")]
        result = full_article_conclusion(units, mappings, records, mappings[2:])
        gaps = [dict(start=8, end=11, text="一结果"), dict(start=21, end=24, text="一结果")]
        self.assertEqual(result["material"], 12)
        self.assertEqual(result["unmappedSourceSpans"], gaps)
        row = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture.A"])
        error, = complete_article_errors([], [row], {"Fixture.A"})
        self.assertEqual(error["sourceGaps"], gaps)

    def test_mapping_candidates_stay_in_the_registered_paragraph(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        for first, term, possible, mapped in (
            ("机关。", "机关", [], 4),
            ("机关机关机关。", "机关机关", [dict(start=0, end=6, text="机关机关机关")], 2),
        ):
            with self.subTest(first=first):
                units = parsed_article_units("第一条 "+first+"\n通知机关。")
                mappings = article_mappings(units, {"1": term, "2": "通知"})
                records = [dict(path=p, quote=units[p], verified=False) for p in ("1", "2")]
                result = full_article_conclusion(units, mappings, records, [])
                self.assertEqual(result["mapped"], mapped)
                self.assertEqual(result["ambiguousSourceSpans"], possible)
                self.assertFalse(result["unresolvedMappingLocation"])
                row = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture.A"])
                error, = complete_article_errors([], [row], {"Fixture.A"})
                self.assertEqual(error["sourceGaps"],
                                 [dict(start=len(first)+3, end=len(first)+5, text="机关")])
        # A model explicitly bound to path 0 can have candidates across paragraphs.
        units = parsed_article_units("第一条 机关。\n通知机关。")
        mappings = article_mappings(units, {"0": "机关", "2": "通知"})
        records = [dict(path=p, quote=units[p], verified=False) for p in ("1", "2")]
        result = full_article_conclusion(units, mappings, records, [])
        self.assertEqual(result["ambiguousSourceSpans"],
                         [dict(start=0, end=2, text="机关"), dict(start=6, end=8, text="机关")])
        row = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture.A"])
        self.assertEqual(complete_article_errors([], [row], {"Fixture.A"}), [])

    def test_multiline_repeated_items_keep_original_coordinates(self):
        from generation.build_norm_verify import full_article_conclusion
        items = "（一）公开。\n1. 核对。\n（二）报送。"
        units = parsed_article_units("第一条 甲：\n"+items+"\n乙：\n"+items)
        terms = {"1": "甲", "2": "乙"}
        terms.update((p, units[p][3:]) for p in ("1.1", "1.2", "2.1", "2.2"))
        mappings = article_mappings(units, terms)
        verified = [r for r in mappings if "." in r["key"][4]]
        for joined in (False, True):
            with self.subTest(joined=joined):
                records = [dict(path=p, quote=units[p].replace("\n", "") if joined else units[p],
                                verified=True) for p in ("1.1", "1.2", "2.1", "2.2")]
                result = full_article_conclusion(units, mappings, records, verified)
                self.assertEqual((result["material"], result["mapped"], result["extracted"]), (14, 14, 12))
                self.assertEqual(result["status"], "partial")
                self.assertEqual(result["unmappedSourceSpans"], [])
                self.assertEqual(result["ambiguousSourceSpans"], [])

    def test_structural_offsets_follow_numeric_paragraph_order(self):
        from generation.build_norm_verify import full_article_conclusion
        units = parsed_article_units("第一条 "+"\n".join(f"款{i}。" for i in range(1, 13)))
        mappings = article_mappings(units, {str(i): units[str(i)] for i in range(1, 13)})
        records = [dict(path=str(i), quote=units[str(i)], verified=True) for i in range(1, 13)]
        result = full_article_conclusion(units, mappings, records, mappings)
        self.assertEqual(result["status"], "complete")
        self.assertEqual((result["material"], result["mapped"], result["extracted"]), (27, 27, 27))
        reordered = dict(reversed(list(units.items())))
        self.assertEqual(full_article_conclusion(reordered, mappings, records, mappings), result)

    def test_incomplete_paragraph_structure_never_credits_coverage(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        units = parsed_article_units("第一条 甲甲。\n甲甲。\n应当公开结果。")
        mappings = article_mappings(units, {p: units[p] for p in ("1", "2", "3")})
        records = [dict(path=p, quote=units[p], verified=True) for p in ("1", "2", "3")]
        variants = [
            {p: text for p, text in units.items() if p != "2"},
            dict(units, **{"1": "甲"}),
            dict(units, **{"4": "并不存在。"}),
        ]
        for broken in variants:
            with self.subTest(units=broken):
                result = full_article_conclusion(broken, mappings, records, mappings)
                self.assertEqual((result["mapped"], result["extracted"]), (0, 0))
                self.assertEqual(result["status"], "partial")
                self.assertTrue(result["unresolvedMappingLocation"])
                self.assertEqual(result["ambiguousSourceSpans"], [])
                row = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture.A"])
                self.assertEqual(complete_article_errors([], [row], {"Fixture.A"}), [])
                error, = complete_article_errors([dict(row, status="complete")], [row], {"Fixture.A"})
                self.assertEqual(error["reason"], "confirmed coverage regressed")

    def test_untrusted_child_addresses_never_strip_or_credit_text(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        units = parsed_article_units("第一条 甲：\n（一）公开。")
        quote = units["1.1"]
        missing_parent = {p: text for p, text in units.items() if p != "1"}
        missing_child = {p: text for p, text in units.items() if p != "1.1"}
        duplicate = parsed_article_units("第一条 甲：\n（一）公开。\n（一）报送。")
        duplicate_text = parsed_article_units("第一条 甲：\n（一）公开。\n（一）公开。")
        first_line = parsed_article_units("第一条 （一）公开。")
        self.assertNotIn("1.1", first_line)
        first_line["1.1"] = first_line["1"]
        cases = [
            (missing_parent, "1.1", quote, 4),
            (missing_child, "1.1", quote, 4),
            (dict(units, **{"1.1": quote[:4]}), "1.1", quote[:4], 4),
            (dict(missing_child, **{"1.2": quote}), "1.2", quote, 4),
            (duplicate, "1.1", duplicate["1.1"], 7),
            (duplicate_text, "1.1", duplicate_text["1.1"], 7),
            (first_line, "1.1", first_line["1.1"], 3),
        ]
        for broken, path, child, material in cases:
            with self.subTest(units=broken, path=path):
                mappings = article_mappings({path: child}, {path: child})
                records = [dict(path="1", quote=child, verified=True)]
                result = full_article_conclusion(broken, mappings, records, mappings)
                self.assertEqual((result["material"], result["mapped"], result["extracted"]), (material, 0, 0))
                self.assertEqual(result["status"], "partial")
                self.assertTrue(result["unresolvedMappingLocation"])
                row = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture.A"])
                self.assertEqual(complete_article_errors([], [row], {"Fixture.A"}), [])

    def test_repeated_excerpt_does_not_hide_gap_in_another_paragraph(self):
        from generation.build_norm_verify import (
            complete_article_errors, full_article_conclusion, text_mapping_inventory,
        )
        units = {"1": "机关决定，机关执行。", "2": "应当公开结果。"}
        units["0"] = units["1"] + "\n" + units["2"]
        records = [dict(path=i, quote=units[i], verified=False) for i in ("1", "2")]

        def binding(path, quotation, term):
            return dict(law="fixture", edition="v1", article=1, suffix=0,
                        paragraph=path, quotation=quotation, module="Fixture.A",
                        declaration=term, directModel=True, registration="registered",
                        mappedText=[dict(terms=[term])])

        bindings = [binding("1", units["1"], units["1"]), binding("2", units["2"], "应当")]
        for repeated in (False, True):
            with self.subTest(repeated=repeated):
                extra = [binding("1", "机关", "机关")] if repeated else []
                mappings = text_mapping_inventory(bindings + extra)
                verdict = full_article_conclusion(units, mappings, records, [])
                row = dict(verdict, law="fixture", edition="v1", article=1, suffix=0,
                           owners=["Fixture.A"])
                errors = complete_article_errors([], [row], {"Fixture.A"})
                self.assertEqual(len(errors), 1)
                self.assertEqual(errors[0]["reason"], "definite source mapping gap")
                gap = dict(start=13, end=17, text="公开结果")
                self.assertEqual(errors[0]["sourceGaps"], [gap])
                self.assertEqual(verdict["unmappedSourceSpans"], [gap])
                self.assertEqual((verdict["mapped"], verdict["extracted"]), (10, 0))
                self.assertFalse(verdict["unresolvedMappingLocation"])
                self.assertEqual(verdict["ambiguousSourceSpans"],
                    [dict(start=0, end=2, text="机关"), dict(start=5, end=7, text="机关")]
                    if repeated else [])

    def test_repeated_mapping_candidates_are_local_and_never_credited(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        cases = [
            ("甲甲甲。", "甲甲", [[0, 2]], [],
             [dict(start=0, end=3, text="甲甲甲")], []),
            ("甲乙甲乙丙。", "甲乙", [[0, 1]], [],
             [dict(start=0, end=1, text="甲"), dict(start=2, end=3, text="甲")],
             [dict(start=1, end=2, text="乙"), dict(start=3, end=5, text="乙丙")]),
            # Both the quotation and the ambiguous term overlap themselves.
            ("甲甲甲甲。", "甲甲甲", [], [dict(term="甲甲", starts=[0, 1])],
             [dict(start=0, end=4, text="甲甲甲甲")], []),
        ]
        for quote, excerpt, spans, ambiguous, possible, gaps in cases:
            for verified in (False, True):
                with self.subTest(quote=quote, verified=verified):
                    mapping = dict(key=["fixture", "v1", 1, 0, "1", excerpt],
                                   spans=spans, ambiguous=ambiguous)
                    result = full_article_conclusion({"0": quote, "1": quote}, [mapping],
                        [dict(path="1", quote=quote, verified=verified)], [mapping])
                    self.assertEqual(result["status"], "partial")
                    self.assertEqual((result["mapped"], result["extracted"]), (0, 0))
                    self.assertEqual(result["unmappedSourceSpans"],
                                     [dict(start=0, end=len(quote)-1, text=quote[:-1])])
                    self.assertEqual(result["ambiguousSourceSpans"], possible)
                    self.assertFalse(result["unresolvedMappingLocation"])
                    self.assertEqual(result["definiteOmissions"], [])
                    row = dict(result, law="fixture", edition="v1", article=1, suffix=0,
                               owners=["Fixture.A"])
                    errors = complete_article_errors([], [row], {"Fixture.A"})
                    if gaps:
                        self.assertEqual(len(errors), 1)
                        self.assertEqual(errors[0]["reason"], "definite source mapping gap")
                        self.assertEqual(errors[0]["sourceGaps"], gaps)
                    else:
                        self.assertEqual(errors, [])

    def test_repeated_units_do_not_hide_another_unit_gap(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        units = parsed_article_units("第一条 甲甲。\n甲甲。\n应当公开结果。")
        for second_mapped in (False, True):
            with self.subTest(second_mapped=second_mapped):
                terms = {"1": "甲甲", "3": "应当"}
                if second_mapped:
                    terms["2"] = "甲甲"
                mappings = article_mappings(units, terms)
                records = [dict(path=p, quote=units[p], verified=False) for p in ("1", "2", "3")]
                result = full_article_conclusion(units, mappings, records, [])
                self.assertEqual((result["mapped"], result["extracted"]), (6 if second_mapped else 4, 0))
                self.assertEqual(result["ambiguousSourceSpans"], [])
                self.assertFalse(result["unresolvedMappingLocation"])
                row = dict(result, law="fixture", edition="v1", article=1, suffix=0,
                           owners=["Fixture.A"])
                error, = complete_article_errors([], [row], {"Fixture.A"})
                if second_mapped:
                    self.assertEqual(error["sourceGaps"], [dict(start=10, end=14, text="公开结果")])
                else:
                    self.assertEqual(error["reason"], "definite omission")
                    self.assertEqual([o["path"] for o in error["omissions"]], ["2"])

    def test_unlocatable_mapping_stays_conservative_with_bounded_candidates(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        units = parsed_article_units("第一条 甲甲甲。\n乙。")
        bounded = dict(key=["fixture", "v1", 1, 0, "1", "甲甲"], spans=[[0, 2]])
        records = [dict(path=path, quote=units[path], verified=False) for path in ("1", "2")]
        for path, quote in (("missing", "乙。"), ("1", "丙。")):
            for ambiguous_only in (False, True):
                with self.subTest(path=path, ambiguous_only=ambiguous_only):
                    unknown = dict(key=["fixture", "v1", 1, 0, path, quote],
                        spans=[] if ambiguous_only else [[0, len(quote)]],
                        ambiguous=[dict(term=quote, starts=[0])] if ambiguous_only else [])
                    result = full_article_conclusion(units, [bounded, unknown], records, [])
                    self.assertTrue(result["unresolvedMappingLocation"])
                    self.assertEqual(result["ambiguousSourceSpans"],
                                     [dict(start=0, end=3, text="甲甲甲")])
                    self.assertEqual((result["mapped"], result["extracted"]), (0, 0))
                    self.assertEqual(result["definiteOmissions"], [])
                    row = dict(result, law="fixture", edition="v1", article=1, suffix=0,
                               owners=["Fixture.A"])
                    self.assertEqual(complete_article_errors([], [row], {"Fixture.A"}), [])
                    error, = complete_article_errors([dict(row, status="complete")], [row], {"Fixture.A"})
                    self.assertEqual(error["reason"], "confirmed coverage regressed")

    def test_repeated_excerpt_does_not_hide_wholly_unmapped_record(self):
        from generation.build_norm_verify import complete_article_errors, full_article_conclusion
        units = {"0": "甲甲甲。\n乙。", "1": "甲甲甲。", "2": "乙。"}
        mappings = [dict(key=["fixture", "v1", 1, 0, "1", "甲甲"], spans=[[0, 2]])]
        records = [dict(path=path, quote=units[path], verified=False) for path in ("1", "2")]
        result = full_article_conclusion(units, mappings, records, [])
        omission = dict(path="2", quote="乙。", reason="whole actual record lacks mapped material")
        self.assertEqual(result["definiteOmissions"], [omission])
        row = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture.A"])
        error, = complete_article_errors([], [row], {"Fixture.A"})
        self.assertEqual(error["reason"], "definite omission")
        self.assertEqual(error["omissions"], [omission])

    def test_mapped_text_coverage_uses_unique_offsets_and_union(self):
        from generation.build_norm_verify import mapped_text_coverage, missing_text_mapping_spans
        quote = "甲及乙；乙。"
        coverage = mapped_text_coverage(quote, ["甲","及乙","乙","未出现"])
        self.assertEqual(coverage["covered"], 4)
        self.assertEqual(coverage["total"], len(quote))
        self.assertEqual(coverage["spans"], [[0, 3],[4,5]])
        self.assertEqual(coverage["ambiguous"], [])
        self.assertEqual(coverage["outsidePrimaryQuote"], ["未出现"])
        self.assertEqual(coverage["gaps"], [{"start":3,"end":4,"text":"；"},{"start":5,"end":6,"text":"。"}])
        old = {"owners":["Fixture.A"],"key":["fixture","v1",1,0,"1",quote],"spans":[[0,3]]}
        new = dict(old,spans=[[0,1]])
        self.assertEqual(len(missing_text_mapping_spans([old],[new],{"Fixture.A"})[0]["lost"]),2)
        self.assertEqual(missing_text_mapping_spans([old],[dict(old,spans=[[0,5]])],{"Fixture.A"}),[])
        self.assertEqual(missing_text_mapping_spans([old],[new],{"Fixture.Other"}),[])

    def test_clause_coverage_flags_omitted_sentence_but_not_connector_alone(self):
        from generation.build_norm_verify import (mapped_text_coverage, clause_mapping_coverage,
                                                    newly_unmapped_clauses)
        quote = "甲决定事项；乙负责监督。丙可以申请。"
        def row(terms):
            coverage = mapped_text_coverage(quote,terms)
            return {"key":["fixture","v1",1,0,"1",quote],"owners":["Fixture.A"],
                    **coverage,**clause_mapping_coverage(quote,coverage)}
        complete = row(["甲决定事项","乙负责监督","丙可以申请"])
        partial = row(["甲决定事项"])
        self.assertEqual([r["text"] for r in partial["unmappedClauses"]],["乙负责监督","丙可以申请"])
        self.assertEqual(len(newly_unmapped_clauses([complete],[partial],{"Fixture.A"})),2)
        self.assertEqual(newly_unmapped_clauses([partial],[partial],{"Fixture.A"}),[])
        self.assertEqual(newly_unmapped_clauses([complete],[partial],{"Fixture.B"}),[])
        quote2 = "甲或者乙，但丙除外。"
        c = mapped_text_coverage(quote2,["甲","乙"])
        report = clause_mapping_coverage(quote2,c)
        self.assertEqual(report["unmappedClauses"],[])
        self.assertTrue(any(r["text"]=="丙" and not r["mapped"] for r in report["subclauses"]))
        self.assertTrue(any("除外" in r["text"] for r in c["gaps"]))

    def test_nested_excerpt_coverage_requires_unique_same_anchor_and_preserves_regression(self):
        from generation.build_norm_verify import (text_mapping_inventory,
                                                   missing_text_mapping_spans, newly_unmapped_clauses)
        def binding(quote, words, edition="v1", module="Fixture.A"):
            return {"directModel":True,"registration":"registered","law":"fixture",
                    "edition":edition,"article":1,"suffix":0,"paragraph":"1",
                    "quotation":quote,"module":module,"declaration":module+".rule",
                    "mappedText":[{"terms":words}]}
        full = binding("甲决定；乙监督。",["甲决定"])
        sub = binding("乙监督。",["乙监督"],module="Fixture.B")
        row = lambda rows: next(r for r in rows if r["key"][-1] == full["quotation"])
        partial = text_mapping_inventory([full])
        complete = text_mapping_inventory([full,sub])
        self.assertEqual(row(complete)["unmappedClauses"],[])
        self.assertEqual(row(complete)["owners"],["Fixture.A","Fixture.B"])
        self.assertEqual(len(row(partial)["unmappedClauses"]),1)
        self.assertEqual(len(newly_unmapped_clauses(complete,partial,{"Fixture.A"})),1)
        self.assertTrue(missing_text_mapping_spans(complete,partial,{"Fixture.B"}))
        wrong_edition = dict(sub,edition="v2")
        self.assertEqual(row(text_mapping_inventory([full,wrong_edition]))["unmappedClauses"],
                         row(partial)["unmappedClauses"])
        repeated = binding("甲决定；乙监督。乙监督。",["甲决定"])
        repeated_row = next(r for r in text_mapping_inventory([repeated,sub])
                            if r["key"][-1] == repeated["quotation"])
        self.assertEqual(len(repeated_row["unmappedClauses"]),2)

    def test_text_gap_has_review_target_and_exact_quotation_offsets(self):
        from generation.build_norm_verify import report_text_mappings
        binding = {"directModel":True,"registration":"registered","law":"fixture","edition":"v1",
                   "article":1,"suffix":0,"paragraph":"1","quotation":"甲决定；乙监督。",
                   "module":"Fixture.A","declaration":"Fixture.rule",
                   "mappedText":[{"terms":["甲决定"]}]}
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            report_text_mappings([binding],{"Fixture.A"},"revision-a")
        data = json.loads(next(l.removeprefix("TEXT REVIEW ") for l in output.getvalue().splitlines()
                               if l.startswith("TEXT REVIEW ")))
        self.assertEqual(data["reviewTarget"]["revision"],"revision-a")
        self.assertEqual(data["reviewTarget"]["provision"]["article"]["base"],1)
        self.assertIn("verificationFinding", data["reviewTarget"]["subject"])
        gap = data["unmappedClauses"][0]
        self.assertEqual(data["quotation"][gap["start"]:gap["end"]],"乙监督")
        self.assertEqual(data["models"],["Fixture.rule"])

    def test_numbered_intro_requires_exact_verified_heading_and_every_child_record(self):
        from generation.build_norm_verify import full_article_conclusion
        intro = "甲有下列职权："
        one, two = "（一）决定事项；", "（二）监督事项。"
        whole = "\n".join([intro,one,two])
        units = {"0":whole,"1":whole,"1.1":one,"1.2":two}
        def mapping(path,quote,start=0):
            return {"key":["fixture","v1",1,0,path,quote],"spans":[[start,len(quote)]]}
        parent, first, second = mapping("1",intro),mapping("1.1",one,3),mapping("1.2",two,3)
        mappings = [parent,first,second]
        records = [{"path":"1","quote":one,"verified":True},{"path":"1","quote":two,"verified":True}]
        self.assertEqual(full_article_conclusion(units,mappings,records,mappings)["status"],"partial")
        self.assertEqual(full_article_conclusion(units,mappings,records,mappings,[parent])["status"],"complete")
        missing = [records[0],dict(records[1],verified=False)]
        self.assertEqual(full_article_conclusion(units,mappings,missing,mappings,[parent])["status"],"partial")
        self.assertEqual(full_article_conclusion(units,mappings,records,mappings,[mapping("1","决定事项；")])["status"],"partial")
        # Numerals inside an actual normative phrase remain material.
        altered = whole.replace("决定事项","决定一事项")
        wrong = dict(units,**{"0":altered,"1":altered,"1.1":one.replace("决定事项","决定一事项")})
        self.assertEqual(full_article_conclusion(wrong,mappings,records,mappings,[parent])["status"],"partial")

    def test_full_article_conclusion_requires_independent_full_source_and_verified_records(self):
        from generation.build_norm_verify import full_article_conclusion
        units = {"0":"甲或乙。\n丙。","1":"甲或乙。","2":"丙。"}
        def mapping(path,quote,spans):
            return {"key":["fixture","v1",1,0,path,quote],"spans":spans}
        mappings = [mapping("1","甲或乙。",[[0,3]]),mapping("2","丙。",[[0,1]])]
        records = [{"path":"1","quote":"甲或乙。","verified":True},{"path":"2","quote":"丙。","verified":True}]
        self.assertEqual(full_article_conclusion(units,mappings,records,mappings)["status"],"complete")
        self.assertEqual(full_article_conclusion({},mappings,records,mappings)["status"],"sourceUnavailable")
        self.assertEqual(full_article_conclusion(units,mappings,records[:1],mappings)["status"],"partial")
        self.assertEqual(full_article_conclusion(units,mappings,[dict(records[0],verified=False),records[1]],mappings)["status"],"partial")
        missing_connective = [mapping("1","甲或乙。",[[0,1],[2,3]]),mappings[1]]
        self.assertEqual(full_article_conclusion(units,missing_connective,records,mappings)["status"],"partial")
        wrong_path = [mapping("2","甲或乙。",[[0,3]]),mappings[1]]
        self.assertEqual(full_article_conclusion(units,wrong_path,records,mappings)["status"],"partial")
        self.assertEqual(full_article_conclusion(units,[],[],[])["status"],"partial")
        # A verified record's quotation cannot lend credit to an independently
        # modeled but structurally unchecked phrase.
        self.assertEqual(full_article_conclusion(units,mappings,records,mappings[:1])["status"],"partial")


    def test_extraction_review_distinguishes_structured_omission_from_projection_gap(self):
        from generation.build_norm_verify import full_article_conclusion
        quote = "甲应当办理事项，依法核查条件。"
        term = "依法核查条件"
        start = quote.index(term)
        units = {"0": quote, "1": quote}
        key = ["fixture", "v1", 1, 0, "1", quote]
        mappings = [{"key": key, "spans": [[0, len(quote)]], "mappedTerms": [term]}]
        verified = [{"key": key, "spans": [[0, start]]}]
        structured = {"kind": "duty", "who": "甲", "what": "办理事项", "cond": [],
                      "exc": [], "when": "", "amt": "", "scope": "", "refs": []}
        record = {"path": "1", "quote": quote, "verified": True, "structured": structured}
        result = full_article_conclusion(units, mappings, [record], verified)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["definiteOmissions"], [])
        finding, = result["normExtractionReview"]
        self.assertEqual(finding["category"], "normExtractionOmissionCandidate")
        self.assertEqual(finding["sourceTerm"], term)
        self.assertEqual(finding["status"], "requiresIndependentReview")
        self.assertEqual(finding["structuredFields"], structured)
        from generation.build_norm_verify import complete_article_errors
        article = dict(result, law="fixture", edition="v1", article=1, suffix=0, owners=["Fixture"])
        self.assertEqual(complete_article_errors([], [article], {"Fixture"}), [])
        self.assertNotEqual(complete_article_errors([dict(article,status="complete")], [article], {"Fixture"}), [])
        present = dict(record, structured=dict(structured, cond=[term]))
        result = full_article_conclusion(units, mappings, [present], verified)
        self.assertEqual(result["normExtractionReview"], [])
        self.assertEqual(result["mappedTermsPresentButUnchecked"], 1)
        paraphrase = dict(record, structured=dict(structured, cond=["遵循法定条件审查"]))
        result = full_article_conclusion(units, mappings, [paraphrase], verified)
        self.assertEqual(result["normExtractionReview"][0]["status"], "requiresIndependentReview")
        # Do not classify unmodeled text, absent structured records, wrong
        # locations or duplicate records as a particular extraction omission.
        for rs, ms in (([record], []), ([dict(record, structured=None)], mappings),
                       ([dict(record, path="2")], mappings), ([record, record], mappings)):
            self.assertEqual(full_article_conclusion(units, ms, rs, verified)["normExtractionReview"], [])

    def test_article_summary_never_counts_partial_old_or_duplicate_rows(self):
        from generation.build_norm_verify import summarize_article_conclusions
        catalog = [{"law_id":"fixture","sha256":"new","module":"Fixture.S"}]
        ok = {"law":"fixture","edition":"current","article":1,"suffix":0,"status":"complete",
              "snapshotSha256":"new","currentSnapshot":True}
        with patch("semantic_coverage._live_articles",return_value={"1","2","body"}):
            result = summarize_article_conclusions([ok,ok,dict(ok,article=2,status="partial"),
                dict(ok,article=2,snapshotSha256="old"),dict(ok,article=2,currentSnapshot=False)],catalog)
        self.assertEqual(result,{"covered":1,"total":2,"observedConclusions":5})

    def test_complete_official_article_excludes_next_section_heading(self):
        from generation.build_norm_verify import independently_pinned_units
        registrations = json.loads(REGISTRATIONS.read_text(encoding="utf-8"))
        source = next(s for s in registered_sources(registrations).values()
                      if s["law"] == "cn_01_001" and s.get("complete_text"))
        # The raw official file has the next printed heading immediately after art. 94.
        units = independently_pinned_units(source,94,0)
        self.assertEqual(set(units),{"0","1"})
        self.assertTrue(units["0"].endswith("负责。"))
        self.assertNotIn("第五节",units["0"])

    def test_complete_article_gate_blocks_partial_readable_and_confirmed_regression(self):
        from generation.build_norm_verify import complete_article_errors
        row = {"law":"fixture","edition":"v1","article":1,"suffix":0,"owners":["Fixture.A"],
               "status":"complete","material":10,"mapped":10,"extracted":10,"readableRecords":True}
        self.assertEqual(complete_article_errors([row],[row],{"Fixture.A"}),[])
        partial = dict(row,status="partial",mapped=9)
        self.assertEqual(complete_article_errors([], [partial], {"Fixture.A"}),[])
        definite = dict(partial,definiteOmissions=[{"path":"1","quote":"unmapped"}])
        self.assertEqual(complete_article_errors([], [definite], {"Fixture.A"})[0]["reason"],"definite omission")
        unknown = dict(row,status="sourceUnavailable",readableRecords=False)
        self.assertEqual(complete_article_errors([], [unknown], {"Fixture.A"}),[])
        self.assertEqual(complete_article_errors([row],[unknown],{"Fixture.A"})[0]["reason"],"confirmed coverage regressed")
        self.assertEqual(complete_article_errors([row],[],{"Fixture.A"})[0]["reason"],"confirmed coverage regressed")
        self.assertEqual(complete_article_errors([row],[],{"Fixture.B"}),[])
        # An infrastructure-only recheck must preserve completed articles,
        # not newly require an untouched old partial article.
        self.assertEqual(complete_article_errors([], [definite], {"Fixture.A"},set()),[])
        self.assertEqual(complete_article_errors([row], [partial], {"Fixture.A"},set())[0]["reason"],
                         "confirmed coverage regressed")

    def test_verified_printed_line_join_retains_exact_original_coordinates(self):
        from generation.build_norm_verify import full_article_conclusion
        quote = "甲，\n乙。"
        key = ["fixture","v1",1,0,"1",quote]
        mapping = dict(key=key,spans=[[0,len(quote)]],ambiguous=[])
        record = dict(path="1",quote="甲，乙。",verified=True)
        result = full_article_conclusion({"0":quote,"1":quote},[mapping],[record],[mapping])
        self.assertEqual(result["status"],"complete")
        self.assertEqual(result["extracted"],2)
        for other in [dict(record,verified=False),dict(record,quote="甲乙。")]:
            self.assertNotEqual(full_article_conclusion({"0":quote,"1":quote},[mapping],[other],[mapping])["status"],"complete")
        spaced = "甲， 乙。"
        mapping = dict(mapping,key=[*key[:-1],spaced])
        self.assertNotEqual(full_article_conclusion({"0":spaced,"1":spaced},[mapping],[record],[mapping])["status"],"complete")

    def test_incremental_source_gap_blocks_but_norm_defect_does_not_fake_coverage(self):
        from generation.build_norm_verify import complete_article_errors
        row = dict(law="fixture",edition="v1",article=1,suffix=0,owners=["Fixture.A"],
                   status="partial",material=10,mapped=7,extracted=7,readableRecords=True,
                   unmappedSourceSpans=[dict(start=7,end=10,text="necessary")],
                   ambiguousSourceSpans=[],unresolvedMappingLocation=False)
        self.assertEqual(complete_article_errors([], [row], {"Fixture.A"})[0]["reason"],
                         "definite source mapping gap")
        # An actual extraction omission does not excuse missing model mapping.
        self.assertTrue(complete_article_errors([], [dict(row,normExtractionReview=[{"status":"requiresIndependentReview"}])],{"Fixture.A"}))
        # All source words are mapped, but an extraction defect prevents
        # corroboration: report partial without pretending it is a model gap.
        defect = dict(row,mapped=10,unmappedSourceSpans=[])
        self.assertEqual(complete_article_errors([], [defect], {"Fixture.A"}),[])
        ambiguous = dict(row,ambiguousSourceSpans=[dict(start=7,end=10,text="necessary")])
        self.assertEqual(complete_article_errors([], [ambiguous], {"Fixture.A"}),[])
        partly_clear = dict(row,ambiguousSourceSpans=[dict(start=7,end=8,text="n")])
        self.assertEqual(complete_article_errors([], [partly_clear], {"Fixture.A"})[0]["sourceGaps"],
                         [dict(start=8,end=10,text="ec")])
        self.assertEqual(complete_article_errors([], [row], {"Fixture.A"}, set()),[])

    def test_article_gap_distinguishes_definite_omission_from_ambiguous_repeat(self):
        from generation.build_norm_verify import full_article_conclusion
        def mapping(quote,spans,ambiguous=()):
            return {"key":["fixture","v1",1,0,"1",quote],"spans":spans,
                    "ambiguous":list(ambiguous)}
        quote = "甲；乙。"
        result = full_article_conclusion({"0":quote,"1":quote},
            [mapping(quote,[[0,1]])],
            [{"path":"1","quote":"甲；","verified":True},{"path":"1","quote":"乙。","verified":False}],[])
        self.assertEqual([r["quote"] for r in result["definiteOmissions"]],["乙。"])
        quote = "甲；甲。"
        ambiguous = full_article_conclusion({"0":quote,"1":quote},
            [mapping(quote,[],[{"term":"甲","starts":[0,2]}])],
            [{"path":"1","quote":"甲；","verified":False},{"path":"1","quote":"甲。","verified":False}],[])
        self.assertEqual(ambiguous["status"],"partial")
        self.assertEqual(ambiguous["definiteOmissions"],[])
        self.assertEqual(len(ambiguous["ambiguousSourceSpans"]),2)

    def test_nested_role_terms_disambiguate_without_crediting_repeated_independent_sites(self):
        from generation.build_norm_verify import mapped_text_coverage
        one = mapped_text_coverage("主任、副主任",["主任","副主任"])
        self.assertEqual(one["spans"],[[0,2],[3,6]])
        self.assertEqual(one["ambiguous"],[])
        repeated = mapped_text_coverage("主任、副主任、主任",["主任","副主任"])
        self.assertEqual(repeated["spans"],[[3,6]])
        self.assertEqual(repeated["ambiguous"],[{"term":"主任","starts":[0,7]}])
        # Longer term must be registered; don't infer it from the printed word.
        self.assertTrue(mapped_text_coverage("主任、副主任",["主任"])["ambiguous"])

    def test_projection_inventory_detects_removal_without_hardcoded_law(self):
        from generation.build_norm_verify import missing_projection_inventory
        a = {"owner":"Fixture.A", "key":["fixture","v1",1,0,"1","text","T","enumeration"]}
        b = dict(a, owner="Fixture.B")
        renamed = dict(a, owner="Fixture.Renamed")
        self.assertEqual(missing_projection_inventory([a], [renamed], {"Fixture.A"}), [])
        self.assertEqual(len(missing_projection_inventory([a,b], [b], {"Fixture.A"})), 1)
        self.assertEqual(missing_projection_inventory([a], [], {"Fixture.Unchanged"}), [])
        wrong = dict(a,key=["fixture","v2",1,0,"1","text","T","enumeration"])
        self.assertEqual(len(missing_projection_inventory([a], [wrong], {"Fixture.A"})), 1)

    def test_article_coverage_selects_primary_changed_articles_and_exact_snapshot(self):
        from generation.build_norm_verify import render_article_coverage
        a = {"declaration": "Fixture.rule", "module":"CnLaw.Semantics.Shared.Fixture",
             "directModel":True, "registration":"registered", "law":"fixture", "edition":"v1",
             "article":1, "suffix":0, "supporting":[{"law":"fixture","edition":"v1","article":99}]}
        same = dict(a, declaration="Fixture.second", module="CnLaw.Semantics.Shared.Other")
        other = dict(a, declaration="Fixture.other", edition="v2")
        source = {"declaration":"Fixture.snapshot", "law":"fixture", "edition":"v1",
                  "effective":"2000-01-01","sha256":"1"*64,"items":"Fixture.N.items",
                  "statute":"Fixture.S.statute","fingerprint":"Fixture.S.sha256"}
        driver, modules, count = render_article_coverage([a,same,other], {}, {"Fixture.snapshot":source},
                                                        {a["module"]}, "code-revision")
        self.assertEqual(count,1)
        self.assertIn("RecordCoverageRow.reviewTarget?", driver)
        self.assertIn("code-revision", driver)
        self.assertIn("private def reportCase1 : IO Unit := do", driver)
        self.assertIn("def main : IO Unit := do\n  reportCase1", driver)
        self.assertIn("Fixture.rule.reading.source", driver)
        self.assertIn("Fixture.second.reading.source", driver)
        self.assertNotIn("Fixture.other.reading.source", driver)
        self.assertNotIn("99", driver)
        self.assertIn("CnLaw.Semantics.Shared.Other", modules)

    def test_required_projection_selection_is_incremental_and_not_a_legal_verdict(self):
        from generation.build_norm_verify import select_required_projections, render_required_projections
        a = {"function": "CnLawNormVerify.enumerationProjectionRegressions",
             "ownerImport": "CnLaw.Semantics.Shared.FixtureA",
             "arguments": [{"declaration": "Fixture.rule"}, {"declaration": "Fixture.projection"},
                           {"declaration": "Fixture.snapshot"}]}
        b = dict(a, ownerImport="CnLaw.Semantics.Shared.FixtureB")
        history = dict(a, function="CnLawNormVerify.historicalQuotationRegressions")
        selected = select_required_projections({"Fixture.Group": [a, b, history]},
                                               {a["ownerImport"]})
        self.assertEqual(selected, [a])
        self.assertEqual(select_required_projections({"Fixture.Group": [a]}, set()), [])
        source = {"declaration": "Fixture.snapshot", "law": "fixture", "edition": "v1",
                  "effective": "2000-01-01", "sha256": "1" * 64,
                  "items": "Fixture.N.items", "statute": "Fixture.S.statute",
                  "fingerprint": "Fixture.S.sha256"}
        driver = render_required_projections(selected, {"Fixture.snapshot": source})
        self.assertIn("import Fixture.N", driver)
        self.assertIn("snapshotMatchesSource Fixture.snapshot", driver)
        self.assertIn("#guard (fun results : List Bool => !results.isEmpty && results.all id)", driver)
        self.assertNotIn("FixtureB", driver)
        self.assertNotIn("historicalQuotationRegressions", driver)
        with self.assertRaisesRegex(ValueError, "Non-deterministic"):
            render_required_projections([history], {"Fixture.snapshot": source})

    def test_historical_text_exact_edition_digest_and_unique_registration(self):
        import hashlib
        import tempfile
        from generation import build_norm_verify as generator

        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            corpus = root / "corpus"
            corpus.mkdir()
            body = "第一条 测试甲。\n第二条 测试乙。\n".encode()
            (corpus / "edition.txt").write_bytes(body)
            row = {"law_id": "fixture", "edition": "v1", "kind": "consolidated_edition",
                   "file": "edition.txt", "body_sha256": hashlib.sha256(body).hexdigest()}
            manifest = corpus / "sources.json"
            manifest.write_text(json.dumps([row]))
            with patch.object(generator, "ROOT", root):
                generator.historical_text.cache_clear()
                self.addCleanup(generator.historical_text.cache_clear)
                self.assertEqual(generator.historical_text("fixture", "v1"),
                                 (body.decode(), "fixed official text"))
                self.assertIsNone(generator.historical_text("fixture", "v2"))
                manifest.write_text(json.dumps([row, row]))
                generator.historical_text.cache_clear()
                self.assertIsNone(generator.historical_text("fixture", "v1"))
                manifest.write_text(json.dumps([row]))
                (corpus / "edition.txt").write_bytes(b"wrong edition")
                generator.historical_text.cache_clear()
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    generator.historical_text("fixture", "v1")

    def test_historical_article_uses_printed_position_not_current_numbering(self):
        from generation.build_norm_verify import historical_article

        text = "第一条 第一款。\n第二款。\n第二条 别条。\n第三章 标题\n第三条 末条。"
        self.assertEqual(historical_article(text, 1),
                         ("第一条 ", "第一条 第一款。\n第二款。"))
        self.assertEqual(historical_article(text, 2), ("第二条 ", "第二条 别条。"))
        with self.assertRaisesRegex(ValueError, "not uniquely located"):
            historical_article(text, 4)
        with self.assertRaisesRegex(ValueError, "not uniquely located"):
            historical_article(text + "\n第一条 重复。", 1)

    def test_reviewed_source_projections_do_not_require_raw_source_declarations(self):
        from generation.build_norm_verify import render_witness_sources, render_argument, OUTPUT
        primary = {"model_source": "Fixture.binding"}
        support = {"supporting_model_source": {"model": "Fixture.bridge", "law": "fixture",
                    "edition": "v1", "article": 2, "suffix": 0, "path": "1.3"}}
        body = 'def x := source.quotation\n-- source\ndef y := "source"\ndef z := companion\n'
        rendered = render_witness_sources(body, {"source": primary, "companion": support}, OUTPUT)
        self.assertIn("(Fixture.binding.reading.source).quotation", rendered)
        self.assertIn("CnLaw.LegalModel.supportingSource Fixture.bridge", rendered)
        self.assertIn("-- source", rendered)
        self.assertIn('def y := "source"', rendered)
        self.assertIn('"1.3"', render_argument(support, OUTPUT))
        with self.assertRaisesRegex(ValueError, "Unused bound source projection"):
            render_witness_sources(body, {"missing": primary}, OUTPUT)

    def test_dotted_supporting_source_preserves_full_identity(self):
        from generation.build_norm_verify import render_argument, OUTPUT
        row = {"model": "Fixture.bridge", "law": "fixture", "edition": "v1",
               "article": "91.03", "suffix": 0, "path": "1"}
        self.assertIn('(.dotted 91 "03")', render_argument({"supporting_model_source": row}, OUTPUT))
        for malformed in (dict(row, suffix=3), dict(row, article="91.3.1"), dict(row, article="91.")):
            with self.assertRaises(ValueError):
                render_argument({"supporting_model_source": malformed}, OUTPUT)

    def test_reviewed_parent_scope_is_explicit_and_lexical(self):
        from generation.build_norm_verify import render_review_scope
        body = 'open NormSemanticsPilot (lookup)\n-- lookup\ndef x := lookup p snapshot\ndef y := xs.lookup key\ndef z := "lookup"\n'
        self.assertEqual(render_review_scope(body, False), body)
        rendered = render_review_scope(body, True)
        self.assertIn("open NormSemanticsPilot (lookupRecordedParent)", rendered)
        self.assertIn("def x := lookupRecordedParent p snapshot", rendered)
        self.assertIn("-- lookup", rendered)
        self.assertIn("def y := xs.lookup key", rendered)
        self.assertIn('def z := "lookup"', rendered)
        with self.assertRaisesRegex(ValueError, "does not call lookup"):
            render_review_scope('-- lookup\ndef y := xs.lookup key\n', True)

    def test_negation_boundaries(self):
        cases = [
            ("不", "满十日", "lt", "ge"),
            ("未", "满十日", "lt", "ge"),
            ("未", "达到十日", "lt", "ge"),
            ("不得", "超过十日", "le", "gt"),
            ("不", "少于十日", "ge", "lt"),
        ]
        for neg, positive, neg_op, pos_op in cases:
            with self.subTest(neg=neg, positive=positive):
                text = f"期限{neg}{positive}。"
                end = len(text) - 1
                clipped = 2 + len(neg)
                full = parse_diagnostic_span(text, 2, end)
                self.assertIsNotNone(full)
                self.assertEqual((full.op, full.span), (neg_op, (2, end)))
                self.assertIsNone(parse_diagnostic_span(text, clipped, end))
                self.assertEqual(parse_at(text, clipped, end).op, pos_op)
                with self.assertRaises(AssertionError):
                    anchor(text, positive)
                independent = f"期限：{positive}。"
                self.assertEqual(anchor(independent, positive).op, pos_op)

    def test_snapshot_registration_uses_actual_skeleton_dependency(self):
        regs = json.loads(REGISTRATIONS.read_text(encoding="utf-8"))
        source, other, *_ = regs["sources"]
        source["items"] = other["items"]
        with self.assertRaisesRegex(ValueError, "does not import the registered skeleton"):
            render(regs)

    def test_snapshot_registration_requires_owner_binding(self):
        regs = json.loads(REGISTRATIONS.read_text(encoding="utf-8"))
        source = regs["sources"][0]
        owner = next(g for g in regs["groups"] if g["module"] == source["owner"])
        owner["sources"].remove(source["declaration"])
        with self.assertRaisesRegex(ValueError, "Snapshot not registered by its owning module"):
            render(regs)

    def test_validity_snapshot_comes_from_pinned_catalogue(self):
        regs = json.loads(REGISTRATIONS.read_text(encoding="utf-8"))
        anchor = national_validity_anchors()[0]
        expanded = with_validity_snapshots(regs)
        source = next(s for s in expanded["sources"] if s["law"] == anchor["law_id"])
        self.assertEqual(source["edition"], anchor["edition"])
        self.assertNotIn(source, regs["sources"])
        self.assertIn(source["declaration"], registered_sources(expanded))
        with patch("build_norm_verify.norm_data_module", return_value=None):
            self.assertEqual(with_validity_snapshots(regs), regs)

    def test_unregistered_candidate_does_not_confirm_even_identical_key(self):
        regs = json.loads(REGISTRATIONS.read_text(encoding="utf-8"))
        index = load_national_index()
        source = next(s for s in regs["sources"] if s["law"] == "cn_01_001")
        meta = next(m for m in index if m["law_id"] == source["law"])
        claim = {"declaration": "Fixture.provisional", "registration": "pending", "law": source["law"],
                 "title": meta["title_zh"], "edition": source["edition"], "article": 34, "suffix": 0,
                 "paragraph": "1", "quotation": "fixture", "kind": "value"}
        found = registration_candidates(claim, index)
        self.assertEqual([r["law_id"] for r in found], [source["law"]])
        self.assertTrue(found[0]["norm_module"])
        with contextlib.redirect_stdout(io.StringIO()) as report:
            self.assertEqual(resolve_discovered([claim], registered_sources(regs), regs), {})
        self.assertIn("human confirmation required", report.getvalue())
        self.assertNotIn("MATCHED", report.getvalue())
        self.assertEqual(registration_candidates(dict(claim, title="未登记测试法"), index), [])
        with patch("build_norm_verify.norm_data_module", return_value=None):
            with contextlib.redirect_stdout(io.StringIO()) as report:
                self.assertEqual(resolve_discovered([dict(claim, registration="registered")], registered_sources(regs), regs), {})
            self.assertIn("Norm unavailable", report.getvalue())

    def test_same_source_requires_distinct_explicit_model_associations(self):
        regs = json.loads(REGISTRATIONS.read_text(encoding="utf-8"))
        anchor = {"registration": "pending", "law": "fixture", "title": "测试法",
                  "edition": "2000-01-01", "article": 1, "suffix": 0,
                  "paragraph": "1", "quotation": "fixture", "kind": "value"}
        first = dict(anchor, declaration="Fixture.first", models=["Fixture.ruleA"])
        second = dict(anchor, declaration="Fixture.second", models=["Fixture.ruleB"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(resolve_discovered([first, second], registered_sources(regs), regs), {})
            for models in (["Fixture.ruleA"], ["Fixture.ruleA", "Fixture.ruleB"], []):
                with self.subTest(models=models), self.assertRaisesRegex(ValueError, "Duplicate or overlapping"):
                    resolve_discovered([first, dict(second, models=models)], registered_sources(regs), regs)
            # Two different typed aspects may legitimately derive from one
            # legal model; same typed aspect still rejects overlap.
            a = dict(first, meaningType="List Seat")
            b = dict(second, meaningType="List NumberSpecified", models=["Fixture.ruleA"])
            self.assertEqual(resolve_discovered([a, b], registered_sources(regs), regs), {})
            with self.assertRaisesRegex(ValueError, "Duplicate or overlapping"):
                resolve_discovered([a, dict(b, meaningType="List Seat")], registered_sources(regs), regs)

    def test_parser_change_rechecks_confirmed_article_owners(self):
        import subprocess
        import tempfile
        from generation import build_norm_verify as verifier

        confirmed = "CnLaw.Semantics.Confirmed"
        partial = "CnLaw.Semantics.Partial"
        model_path = "CnLaw/Semantics/Partial.lean"
        previous = {"articles": [
            {"status": "complete", "owners": [confirmed]},
            {"status": "partial", "owners": [partial]},
        ]}
        baseline = subprocess.CompletedProcess([], 0, stdout=json.dumps(previous))
        cases = [
            (["README.md"], [], []),
            (["scripts/build_site.py"], [], []),
            (["scripts/parsers.py"], [], [confirmed]),
            (["scripts/generation/build_norm_verify.py"], [], [confirmed]),
            ([model_path], [partial], [partial]),
            ([model_path], [], [partial]),
            (["scripts/parsers.py", model_path], [partial], [confirmed, partial]),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for module in (confirmed, partial):
                path = root.joinpath(*module.split(".")).with_suffix(".lean")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("-- fixture\n", encoding="utf-8")
            for paths, changed, expected in cases:
                with self.subTest(paths=paths, changed=changed), \
                        patch.object(verifier, "ROOT", root), \
                        patch("verification.check_semantics_conformance.changed_modules", return_value=changed), \
                        patch.object(verifier.subprocess, "check_output", return_value=("\0".join(paths)+"\0").encode()), \
                        patch.object(verifier.subprocess, "run", return_value=baseline), \
                        patch.object(verifier, "with_validity_snapshots", return_value={}), \
                        patch.object(verifier, "registered_sources", return_value={}), \
                        patch.object(verifier, "discover_bindings", side_effect=StopIteration) as discover, \
                        contextlib.redirect_stdout(io.StringIO()):
                    if expected:
                        with self.assertRaises(StopIteration):
                            verifier.verify_complete_articles({}, "base")
                        discover.assert_called_once_with({}, extra_modules=expected)
                    else:
                        verifier.verify_complete_articles({}, "base")
                        discover.assert_not_called()

    def test_parser_recheck_preserves_partial_scope_and_blocks_regression(self):
        import subprocess
        import tempfile
        from generation import build_norm_verify as verifier

        owner = "CnLaw.Semantics.Confirmed"
        complete = dict(law="fixture", edition="v1", article=1, suffix=0, owners=[owner],
                        status="complete", material=10, mapped=10, extracted=10, readableRecords=True)
        partial = dict(complete, article=2, status="partial", mapped=7, extracted=7,
                       definiteOmissions=[{"path": "1", "quote": "unmapped"}])
        baseline = subprocess.CompletedProcess([], 0, stdout=json.dumps({"articles": [complete, partial]}))
        # Rechecking this owner also reports its old partial article. Only the
        # previously confirmed article becomes a regression obligation.
        for current, regressed in (([complete, partial], False),
                                   ([dict(complete, status="partial"), partial], True),
                                   ([partial], True)):
            with self.subTest(current=current), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                path = root.joinpath(*owner.split(".")).with_suffix(".lean")
                path.parent.mkdir(parents=True)
                path.write_text("-- fixture\n", encoding="utf-8")

                def report(_bindings, _discovered, _sources, _base, output, **kwargs):
                    self.assertEqual(kwargs["selected_modules"], {owner})
                    output.write_text(json.dumps({"articles": current}), encoding="utf-8")

                with patch.object(verifier, "ROOT", root), \
                        patch("verification.check_semantics_conformance.changed_modules", return_value=[]), \
                        patch.object(verifier.subprocess, "check_output", return_value=b"scripts/parsers.py\0"), \
                        patch.object(verifier.subprocess, "run", return_value=baseline), \
                        patch.object(verifier, "with_validity_snapshots", return_value={}), \
                        patch.object(verifier, "registered_sources", return_value={}), \
                        patch.object(verifier, "discover_bindings", return_value=[]) as discover, \
                        patch.object(verifier, "resolve_discovered", return_value={}), \
                        patch("verification.normverify_deferrals.approved_deferrals", return_value={}), \
                        patch.object(verifier, "report_article_coverage", side_effect=report) as coverage, \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    if regressed:
                        with self.assertRaisesRegex(SystemExit, "1 definite gaps/regressions"):
                            verifier.verify_complete_articles({}, "base")
                        self.assertIn('"reason": "confirmed coverage regressed"', output.getvalue())
                    else:
                        verifier.verify_complete_articles({}, "base")
                        self.assertNotIn("ERROR", output.getvalue())
                    discover.assert_called_once_with({}, extra_modules=[owner])
                    coverage.assert_called_once()

    def test_render_argument_uses_posix_separators_and_rejects_literal_backslashes(self):
        import os
        import tempfile
        from generation import build_norm_verify as verifier

        output = ROOT / "CnLaw/Generated/Constitution/NormVerify.lean"
        rendered = render_argument({"text": "corpus/civil_code_general.md"}, output)
        self.assertEqual(rendered, '(include_str "../../../corpus/civil_code_general.md")')
        self.assertNotIn("\\\\", rendered)

        # Verify Windows backslash separators normalize via PureWindowsPath on any host.
        self.assertEqual(
            normalize_include_relpath(r"..\..\..\corpus\civil_code_general.md", path_cls=pathlib.PureWindowsPath),
            "../../../corpus/civil_code_general.md",
        )
        with patch.object(verifier.os.path, "relpath", return_value=r"..\..\..\corpus\civil_code_general.md"), \
                patch.object(verifier, "Path", pathlib.PureWindowsPath):
            simulated = render_argument({"text": "corpus/civil_code_general.md"}, output)
        self.assertEqual(simulated, '(include_str "../../../corpus/civil_code_general.md")')
        self.assertNotIn("\\\\", simulated)

        # A literal backslash inside a POSIX filename component must never be rewritten
        # into a directory separator pointing at a different file.
        with self.assertRaisesRegex(ValueError, "literal backslash"):
            normalize_include_relpath(r"../../../corpus/foo\bar.md", path_cls=pathlib.PurePosixPath)
        with patch.object(verifier.os.path, "relpath", return_value=r"../../../corpus/foo\bar.md"), \
                patch.object(verifier, "Path", pathlib.PurePosixPath):
            with self.assertRaisesRegex(ValueError, "literal backslash"):
                render_argument({"text": "corpus/civil_code_general.md"}, output)

        if os.name == "posix":
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp).resolve()
                (root / "corpus/foo").mkdir(parents=True)
                (root / "corpus/foo/bar.md").write_text("nested\n", encoding="utf-8")
                (root / "corpus" / r"foo\bar.md").write_text("literal\n", encoding="utf-8")
                out = root / "CnLaw/Generated/Constitution/NormVerify.lean"
                with patch.object(verifier, "ROOT", root):
                    self.assertEqual(
                        render_argument({"text": "corpus/foo/bar.md"}, out),
                        '(include_str "../../../corpus/foo/bar.md")',
                    )
                    with self.assertRaisesRegex(ValueError, "literal backslash"):
                        render_argument({"text": r"corpus/foo\bar.md"}, out)
                    (root / "corpus" / r"foo\bar").mkdir()
                    with self.assertRaisesRegex(ValueError, "literal backslash"):
                        render_argument({"text": r"corpus/foo\bar/../foo/bar.md"}, out)

    def test_render_argument_keeps_validated_target_across_symlink_and_parent(self):
        import os
        import tempfile
        from generation import build_norm_verify as verifier

        if os.name != "posix":
            self.skipTest("POSIX directory symlink semantics")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp).resolve()
            corpus = root / "corpus"
            (corpus / "sub/nest").mkdir(parents=True)
            (corpus / "alias").symlink_to("sub/nest", target_is_directory=True)
            (corpus / "sub/x.md").write_text("validated\n", encoding="utf-8")
            (corpus / "x.md").write_text("decoy\n", encoding="utf-8")
            (root / "outside.md").write_text("outside\n", encoding="utf-8")
            out = root / "CnLaw/Generated/Constitution/NormVerify.lean"
            with patch.object(verifier, "ROOT", root):
                for source in ("corpus/alias/../x.md", "corpus/sub/nest/../x.md"):
                    with self.subTest(source=source):
                        self.assertEqual(
                            render_argument({"text": source}, out),
                            '(include_str "../../../corpus/sub/x.md")',
                        )
                for source in ("corpus/alias/../../../outside.md", "corpus/missing/../x.md"):
                    with self.subTest(source=source), self.assertRaisesRegex(ValueError, "invalid corpus"):
                        render_argument({"text": source}, out)

    def test_text_mapping_inventory_is_invariant_under_binding_order(self):
        from generation.build_norm_verify import text_mapping_inventory

        bindings = [
            {
                "directModel": True,
                "registration": "registered",
                "law": "cn_01_001",
                "edition": "2018-03-11",
                "article": 128,
                "suffix": 0,
                "paragraph": "1",
                "quotation": "中华人民共和国人民法院是国家的审判机关。",
                "module": "CnLaw.Semantics.Constitutional.Court.Demo",
                "declaration": "CnLaw.Semantics.Constitutional.Court.Demo.m1",
                "mappedText": [{"terms": ["人民法院"]}],
            },
            {
                "directModel": True,
                "registration": "registered",
                "law": "cn_01_001",
                "edition": "2018-03-11",
                "article": 2,
                "suffix": 0,
                "paragraph": "1",
                "quotation": "中华人民共和国的一切权力属于人民。",
                "module": "CnLaw.Semantics.Constitution.Art2",
                "declaration": "CnLaw.Semantics.Constitution.Art2.m2",
                "mappedText": [{"terms": ["人民"]}],
            },
            {
                "directModel": True,
                "registration": "registered",
                "law": "cn_01_001",
                "edition": "2018-03-11",
                "article": 128,
                "suffix": 0,
                "paragraph": "1",
                "quotation": "人民法院",
                "module": "CnLaw.Semantics.Administrative.Agency.Demo",
                "declaration": "CnLaw.Semantics.Administrative.Agency.Demo.m3",
                "mappedText": [{"terms": ["人民法院"]}],
            },
        ]
        forward = text_mapping_inventory(bindings, include_terms=True)
        reversed_order = text_mapping_inventory(list(reversed(bindings)), include_terms=True)
        rotated = text_mapping_inventory([bindings[2], bindings[0], bindings[1]], include_terms=True)
        self.assertEqual(forward, reversed_order)
        self.assertEqual(forward, rotated)
        self.assertEqual(
            [tuple(row["key"]) for row in forward],
            sorted(tuple(row["key"]) for row in forward),
        )
