"""Read-only regressions for the committed catalog and in-memory counterexamples."""

from collections import Counter
from contextlib import contextmanager
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numeric_rule_trace as trace


class NumericRuleTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = json.loads(trace.INDEX.read_text(encoding="utf-8"))
        cls.sources = trace.load_sources(cls.index)
        cls.lines = trace.CATALOG.read_text(encoding="utf-8").splitlines()
        cls.rows = list(map(json.loads, cls.lines))
        cls.sample = [r for r in cls.rows if (r["law_id"], r["article"], r["para"], r["kind"])
                      == ("cn_03_002", "51", 1, "penalty")]
        cls.meta = next(m for m in cls.index["statutes"] if m["law_id"] == "cn_03_002")

    @contextmanager
    def statute_copy(self, law="cn_02_001"):
        meta = next(m for m in self.index["statutes"] if m["law_id"] == law)
        relative = Path(*meta["module"].split("."))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = (root / relative).with_suffix(".lean")
            module.parent.mkdir(parents=True)
            shutil.copyfile((trace.ROOT / relative).with_suffix(".lean"), module)
            if meta["sharded_parts"]:
                shutil.copytree(trace.ROOT / relative, root / relative)
            yield root, meta, module

    def query(self, *args, status=0):
        with patch.object(trace, "load_sources", return_value=self.sources), patch.object(sys, "stdout") as out:
            out.buffer = io.BytesIO()
            self.assertEqual(trace.main(args), status)
            return json.loads(out.buffer.getvalue())

    def test_repeated_scans_never_reuse_mutated_results_or_previous_file_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "Example.lean"
            source.write_text("def a := 1", encoding="utf-8")
            trace.source_lines(source).append("from a different shard")
            self.assertEqual(trace.source_lines(source), ["def a := 1"])
            source.write_text("def a := 2", encoding="utf-8")
            self.assertEqual(trace.source_lines(source), ["def a := 2"])
            source.write_text("/- not closed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unterminated"):
                trace.source_lines(source)

    def test_block_comment_cannot_replace_live_section_source_line(self):
        meta = next(m for m in self.index["statutes"] if m["law_id"] == "cn_02_001")
        rel = Path(*meta["module"].split(".")).with_suffix(".lean")
        source = (trace.ROOT / rel).read_text(encoding="utf-8")
        live = next(line for line in source.splitlines() if line.startswith("def s_82 "))
        stale = live.replace('.md", 1, 0,', '.md", 99, 0,')
        self.assertNotEqual(stale, live)
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / rel
            module.parent.mkdir(parents=True)
            for separator in (" ", "\n"):
                with self.subTest(separator=separator):
                    replacement = f"/-\n{stale}\n-/{separator}{live}"
                    module.write_text(source.replace(live, replacement), encoding="utf-8")
                    self.assertEqual(trace.read_sections(Path(tmp), meta)["82"], self.sources["cn_02_001"][3]["82"])

    def test_nested_and_trailing_comments_keep_live_section_literals(self):
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = next(line for line in source.splitlines() if line.startswith("def s_82 "))
            stale = live.replace('.md", 1, 0,', '.md", 99, 0,')
            expected = ({1, 2, 3}, meta["mirror_path"] + "/第082条.md", 1)
            for replacement in (
                f"/- outer /- inner -/\n{stale}\n-/ {live}",
                f"/- outer\n/- {stale} -/\n{stale}\n-/\t{live}",
                f"/-! {stale} -/{live}",
                f"-- {stale}\n{live} -- {stale}",
                f"{live} /- {stale} -/",
                f"{live} /- outer\n/- inner -/\n{stale}\n-/",
            ):
                with self.subTest(replacement=replacement):
                    module.write_text(source.replace(live, replacement), encoding="utf-8")
                    self.assertEqual(trace.read_sections(root, meta)["82"], expected)

    def test_commented_sections_cannot_fill_a_missing_article(self):
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = next(line for line in source.splitlines() if line.startswith("def s_82 "))
            for replacement in ("", f"-- {live}", f"/-\n{live}\n-/",
                                f"/- outer /- inner -/\n{live}\n-/"):
                with self.subTest(replacement=replacement):
                    module.write_text(source.replace(live, replacement), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "inconsistent section count"):
                        trace.read_sections(root, meta)

    def test_real_duplicates_include_declarations_after_generated_proofs(self):
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = next(line for line in source.splitlines() if line.startswith("def s_82 "))
            for modified in (source.replace(live, live + "\n" + live),
                             source.replace(live, live + "\n/- note -/ " + live),
                             source.replace(f"end {meta['module']}", live + f"\nend {meta['module']}")):
                with self.subTest(modified=modified[-200:]):
                    module.write_text(modified, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "ambiguous Sec"):
                        trace.read_sections(root, meta)

    def test_comment_boundaries_never_join_section_tokens(self):
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = next(line for line in source.splitlines() if line.startswith("def s_82 "))
            for old, new in (("def ", "de/- gap -/f "), ("s_82", "s_8/- gap -/2"),
                             (".inForce", ".in/- gap -/Force"), (", 1, 0,", ", 1/- gap -/0, 0,")):
                with self.subTest(new=new):
                    module.write_text(source.replace(live, live.replace(old, new)), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        trace.read_sections(root, meta)

    def test_string_contents_are_preserved_in_paths_metadata_and_other_definitions(self):
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = next(line for line in source.splitlines() if line.startswith("def s_82 "))
            mirror = "法律/保留--文本/-测试-/目录"
            title = '测试 "引号"、\\转义与-- /- -/ 标记'
            changed = dict(meta, mirror_path=mirror, title_zh=title)
            source = source.replace(meta["mirror_path"], mirror)
            source = source.replace(trace.lean_str(meta["title_zh"]), trace.lean_str(title))
            # The escaped newline stays inside one ordinary Lean string.
            note = trace.lean_str(live + "\nimport " + meta["module"] + ".Part999\n/- -- -/")
            module.write_text(source + f"\ndef note : String := {note}\n", encoding="utf-8")
            actual = trace.read_sections(root, changed)
            self.assertEqual(actual["82"], ({1, 2, 3}, mirror + "/第082条.md", 1))
            self.assertEqual(len(actual), 90)

    def test_non_generated_literals_cannot_supply_sections(self):
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = next(line for line in source.splitlines() if line.startswith("def s_82 "))
            for replacement in (
                f'def note := "\n{live}\n"',
                f'def note := "\\\n{live}\n"',
                f'def note := r"\n{live}\n"',
                f'def note := r#"\n{live}\n"#',
                f'def note := r###"\n{live}\n"###',
                'def marker : Char := \'"\'\n' + f'def note := r#"\n{live}\n"#',
                'def note := s!"{r#"\n' + live + '\n"#}"',
                'def note := m!"{r#"\n' + live + '\n"#}"',
                'def note := s! /- gap -/ "{r#"\n' + live + '\n"#}"',
            ):
                with self.subTest(replacement=replacement):
                    module.write_text(source.replace(live, replacement), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "unsupported generated (literal|string)"):
                        trace.read_sections(root, meta)

    def test_quotations_and_unclosed_strings_cannot_supply_evidence(self):
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = next(line for line in source.splitlines() if line.startswith("def s_82 "))
            for replacement in (f'def note := `(command|\n{live}\n)',
                                f'def «note\n{live}\n» : Nat := 0',
                                'def note : String := "unterminated'):
                with self.subTest(replacement=replacement):
                    module.write_text(source.replace(live, replacement), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "unsupported generated"):
                        trace.read_sections(root, meta)

    def test_only_live_header_imports_load_shards(self):
        with self.statute_copy("cn_08_001") as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = f"import {meta['module']}.Part001"
            stale = f"import {meta['module']}.Part999"
            for replacement in (
                f"/-\n{stale}\n-/ {live}",
                f"/- outer /- inner -/\n{stale}\n-/\t{live}",
                f"-- {stale}\n{live} -- {stale}",
                f"{live} /- trailing {stale} -/",
                live.replace("import ", "import/- gap -/"),
            ):
                with self.subTest(replacement=replacement):
                    module.write_text(source.replace(live, replacement), encoding="utf-8")
                    self.assertEqual(trace.read_sections(root, meta), self.sources[meta["law_id"]][3])
            # A real-looking import after the header must not create another shard.
            module.write_text(source + "\n" + stale + "\n", encoding="utf-8")
            self.assertEqual(trace.read_sections(root, meta), self.sources[meta["law_id"]][3])

    def test_missing_commented_or_misplaced_imports_do_not_load_orphan_shards(self):
        with self.statute_copy("cn_08_001") as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = f"import {meta['module']}.Part001"
            for replacement in ("", f"-- {live}", f"/-\n{live}\n-/",
                                f"/- outer /- inner -/\n{live}\n-/",
                                live.replace("Part001", "Part00/- gap -/1")):
                with self.subTest(replacement=replacement):
                    module.write_text(source.replace(live, replacement), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        trace.read_sections(root, meta)
            module.write_text(source.replace(live, "") + "\n" + live + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "inconsistent shard count"):
                trace.read_sections(root, meta)

    def test_shard_count_order_and_file_presence_remain_required(self):
        with self.statute_copy("cn_08_001") as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = f"import {meta['module']}.Part001"
            for replacement in (live.replace("Part001", "Part000"),
                                live.replace("Part001", "Part002"),
                                live.replace("Part001", "PartBackup.Part001"),
                                live.replace("Part001", "Part001.Part001"), live + "\n" + live):
                with self.subTest(replacement=replacement):
                    module.write_text(source.replace(live, replacement), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "unexpected shard|inconsistent shard count"):
                        trace.read_sections(root, meta)
            module.write_text(source, encoding="utf-8")
            (module.with_suffix("") / "Part001.lean").unlink()
            with self.assertRaises(FileNotFoundError):
                trace.read_sections(root, meta)

    def test_shard_sections_share_comment_missing_and_duplicate_checks(self):
        with self.statute_copy("cn_08_001") as (root, meta, module):
            part = module.with_suffix("") / "Part001.lean"
            source = part.read_text(encoding="utf-8")
            live = next(line for line in source.splitlines() if line.startswith("def s_1 "))
            stale = live.replace('.md", 1, 0,', '.md", 99, 0,')
            part.write_text(source.replace(live, f"/- outer /- inner -/\n{stale}\n-/ {live}"), encoding="utf-8")
            self.assertEqual(trace.read_sections(root, meta)["1"], ({1}, "法律/刑法/第001条.md", 1))
            for replacement, error in ((f"/-\n{live}\n-/", "inconsistent section count"),
                                       (live + "\n/- note -/ " + live, "ambiguous Sec")):
                with self.subTest(error=error):
                    part.write_text(source.replace(live, replacement), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, error):
                        trace.read_sections(root, meta)

    def test_comments_cannot_satisfy_metadata_or_snapshot_checks(self):
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            for prefix, field in (("def sha256 : String", "sha256"), ("  { id", "law_id"),
                                  ("    titleZh", "title_zh"), ("    effectiveDate", "effective_date"),
                                  ("    chinaLawPath", "mirror_path")):
                line = f"{prefix} := {trace.lean_str(meta[field])}"
                self.assertIn(line, source)
                with self.subTest(field=field):
                    module.write_text(source.replace(line, f"/-\n{line}\n-/"), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, f"inconsistent {field}"):
                        trace.read_sections(root, meta)
            module.write_text(source, encoding="utf-8")
            pins = root / "CnLawNational/S/Index.lean"
            original = (trace.ROOT / "CnLawNational/S/Index.lean").read_text(encoding="utf-8")
            for name in ("pinnedMirrorCommit", "asOfDate"):
                line = next(line for line in original.splitlines() if line.startswith(f"def {name} "))
                with self.subTest(pin=name):
                    pins.write_text(original.replace(line, f"/-\n{line}\n-/"), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "inconsistent national snapshot"):
                        trace.load_sources(dict(self.index, statutes=[meta]), root)

    def test_unterminated_comments_are_rejected_after_complete_evidence(self):
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            for suffix in ("\n/-", "\n/- outer /- inner -/"):
                with self.subTest(suffix=suffix):
                    module.write_text(source + suffix, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "unterminated block comment"):
                        trace.read_sections(root, meta)

    def test_real_catalog_does_not_silently_trace_to_the_commented_line(self):
        expected, errors = trace.trace(self.lines, self.sources)
        self.assertEqual(errors, [])
        self.assertEqual(len(expected), 6937)
        with self.statute_copy() as (root, meta, module):
            source = module.read_text(encoding="utf-8")
            live = next(line for line in source.splitlines() if line.startswith("def s_82 "))
            stale = live.replace('.md", 1, 0,', '.md", 99, 0,')
            module.write_text(source.replace(live, f"/-\n{stale}\n-/ {live}"), encoding="utf-8")
            old_meta, edition, as_of, _ = self.sources[meta["law_id"]]
            sources = dict(self.sources)
            sources[meta["law_id"]] = (old_meta, edition, as_of, trace.read_sections(root, meta))
            actual, errors = trace.trace(self.lines, sources)
            self.assertEqual(errors, [])
            target = [r for r in actual.values() if (r["rule"]["law_id"], r["rule"]["article"], r["rule"]["para"])
                      == ("cn_02_001", "82", 3)]
            self.assertTrue(target)
            self.assertEqual({r["source"]["article_line"] for r in target}, {1})
            self.assertEqual(actual, expected)

    def test_entire_catalog_matches_original_lines_in_either_order(self):
        forward, errors = trace.trace(self.lines, self.sources)
        self.assertEqual(errors, [])
        backward, errors = trace.trace(reversed(self.lines), self.sources)
        self.assertEqual(errors, [])
        self.assertEqual(len(forward), len(self.rows))
        self.assertEqual(forward.keys(), backward.keys())
        for key, record in forward.items():
            line, = record["catalog_lines"]
            self.assertEqual(record["rule"], self.rows[line - 1])
            self.assertEqual(backward[key], dict(record, catalog_lines=[len(self.lines) + 1 - line]))
        groups = Counter((r["law_id"], r["article"], r["para"], r["kind"]) for r in self.rows)
        multiple = [n for n in groups.values() if n > 1]
        self.assertEqual(self.query("--check"), dict(diagnostics=[], distinct_rules=len(forward),
                         multi_rule_groups=len(multiple), rules_in_multi_groups=sum(multiple)))

    def test_trademark_penalties_round_trip_with_full_content_and_edition(self):
        args = ("--law-id", "cn_03_002", "--article", "51", "--para", "1", "--kind", "penalty")
        hits = self.query(*args)["matches"]
        self.assertEqual(len({r["amt"] for r in self.sample}), 2)
        self.assertCountEqual([hit["rule"] for hit in hits], self.sample)
        self.assertEqual(len({hit["rule_id"] for hit in hits}), 2)
        for hit in hits:
            source = hit["source"]
            self.assertEqual(source["pinned_mirror_commit"], self.index["pinned_mirror_commit"])
            self.assertEqual(source["source_file"], "法律/商标法/第051条.md")
            self.assertEqual(source["article_line"], 1)
            for k in ("mirror_path", "module", "sha256", "effective_date"):
                self.assertEqual(source[k], self.meta[k])
            self.assertEqual(self.query("--rule-id", hit["rule_id"])["matches"], [hit])
        ambiguous = self.query(*args, "--unique", status=1)
        self.assertEqual(ambiguous["diagnostics"], [{"code": "ambiguous_position"}])
        self.assertEqual(ambiguous["matches"], hits)
        self.assertEqual(self.query("--rule-id", "0" * 64, status=1)["diagnostics"], [{"code": "not_found"}])

    def test_real_sharded_suffix_and_both_unnumbered_layouts(self):
        for law, article, ending in (("cn_08_001", "120_1", "/第120条之一.md"),
                                     ("cn_02_008", "0", "/全文.md"), ("cn_02_010", "0", "")):
            with self.subTest(law=law):
                hits = self.query("--law-id", law, "--article", article)["matches"]
                self.assertCountEqual([m["rule"] for m in hits],
                                      [r for r in self.rows if r["law_id"] == law and r["article"] == article])
                for hit in hits:
                    source = hit["source"]
                    self.assertEqual(source["source_file"], source["mirror_path"] + ending)

    def test_all_fields_and_version_contribute_to_identity(self):
        original = self.sample[0]
        edition, _ = trace.locate(original, self.sources)
        key = trace.rule_id(original, edition)
        changes = dict(who="A", what="B", quote=original["quote"] + "C", cond=["D"], exc=["E"],
                       amt="F", when="G", kind="duty")
        variants = [original, *(dict(original, **{k: v}) for k, v in changes.items())]
        records, errors = trace.trace(map(json.dumps, variants), self.sources)
        self.assertEqual(errors, [])
        self.assertEqual(len(records), len(variants))
        for field, value in (("sha256", "a" * 64), ("effective_date", "2000-01-01"),
                             ("pinned_mirror_commit", "b" * 40), ("mirror_path", "test")):
            self.assertNotEqual(trace.rule_id(original, dict(edition, **{field: value})), key)

    def test_duplicate_keeps_all_lines_despite_json_formatting(self):
        first, other = self.sample
        reordered = json.dumps(dict(reversed(first.items())), separators=(",", ":"), ensure_ascii=False)
        records, errors = trace.trace([json.dumps(first), json.dumps(other), reordered], self.sources)
        self.assertEqual(len(records), 2)
        duplicate, = errors
        self.assertEqual(duplicate["code"], "duplicate_rule")
        self.assertEqual(duplicate["catalog_lines"], [1, 3])
        self.assertEqual(records[duplicate["rule_id"]]["catalog_lines"], [1, 3])
        with patch.object(trace, "rule_id", return_value="collision"), self.assertRaisesRegex(ValueError, "ambiguous"):
            trace.trace(map(json.dumps, self.sample), self.sources)

    def test_optional_scope_preserves_full_rule_identity(self):
        legacy = dict(self.sample[0])
        legacy.pop("scope", None)
        edition, _ = trace.locate(legacy, self.sources)
        legacy_id = trace.rule_id(legacy, edition)
        variants = [legacy, *(dict(legacy, scope=s) for s in ("", "范围甲", "范围乙"))]
        lines = list(map(json.dumps, variants))
        reordered = json.dumps(dict(reversed(variants[2].items())), ensure_ascii=False)
        records, errors = trace.trace([*lines, reordered], self.sources)
        self.assertEqual(len(records), 4)
        self.assertEqual(records[legacy_id]["rule"], legacy)
        self.assertEqual(records[legacy_id]["catalog_lines"], [1])
        for i, rule in enumerate(variants, 1):
            key = trace.rule_id(rule, edition)
            self.assertEqual(records[key]["rule"], rule)
            self.assertEqual(records[key]["catalog_lines"], [3, 5] if i == 3 else [i])
        self.assertEqual(errors, [dict(code="duplicate_rule",
                                      rule_id=trace.rule_id(variants[2], edition), catalog_lines=[3, 5])])

    def test_scope_rejects_non_strings_and_other_unknown_fields(self):
        sample = self.sample[0]
        for value in (None, False, 1, 1.5, [], {}):
            with self.subTest(value=value):
                self.assertEqual(trace.trace([json.dumps(dict(sample, scope=value))], self.sources),
                                 ({}, [dict(code="invalid_string", field="scope", catalog_line=1)]))
        self.assertEqual(trace.trace([json.dumps(dict(sample, scope="", extra=1))], self.sources),
                         ({}, [dict(code="unknown_field", field="rule.extra", catalog_line=1)]))

    def test_missing_or_malformed_fields_and_unknown_sources_never_match(self):
        sample = self.sample[0]
        for field in sample.keys() - {"scope"}:
            bad = {k: v for k, v in sample.items() if k != field}
            self.assertEqual(trace.trace([json.dumps(bad)], self.sources),
                             ({}, [dict(code="missing_field", field=f"rule.{field}", catalog_line=1)]))
        cases = [
            (dict(para=True), "invalid_integer"), (dict(para=0), "invalid_integer"),
            (dict(para=2), "unknown_paragraph"), (dict(article="999999"), "unknown_article"),
            (dict(law_id="missing"), "unknown_source"), (dict(title_zh="wrong"), "source_mismatch"),
            (dict(department="wrong"), "source_mismatch"), (dict(quote=" "), "invalid_string"),
            (dict(amt=2.5), "invalid_string"), (dict(cond=[None]), "invalid_string"),
            (dict(exc=""), "expected_list"), (dict(kind="wrong"), "unknown_kind"),
            (dict(extra=1), "unknown_field"),
        ]
        lines = [json.dumps(dict(sample, **changes)) for changes, _ in cases]
        records, errors = trace.trace(lines + ['{"kind":"duty","kind":"right"}', "{", json.dumps(sample)], self.sources)
        self.assertEqual([e["code"] for e in errors], [code for _, code in cases] + ["duplicate_key", "invalid_json"])
        self.assertEqual(next(iter(records.values()))["catalog_lines"], [len(lines) + 3])
        self.assertEqual(trace.trace([], self.sources), ({}, [dict(code="empty_catalog")]))

    def test_catalog_batch_must_agree_with_the_skeleton_and_physical_row_count(self):
        coverage = json.loads(trace.COVERAGE.read_text(encoding="utf-8"))
        for field, value in (("pinned_mirror_commit", "a" * 40), ("as_of_date", "2000-01-01")):
            with self.assertRaisesRegex(ValueError, field):
                trace.trace_export(dict(self.index, **{field: value}), coverage, self.lines)
        with patch.object(trace, "load_sources", return_value=self.sources):
            _, errors = trace.trace_export(self.index, coverage, self.lines[:-1])
            self.assertEqual(errors, [dict(code="catalog_line_count_mismatch",
                                           actual=len(self.lines) - 1, expected=len(self.lines))])
            _, errors = trace.trace_export(self.index, coverage, [*self.lines[:-1], self.lines[0]])
            self.assertEqual([d["code"] for d in errors], ["duplicate_rule"])

    def test_unpinned_mismatched_and_ambiguous_evidence_is_rejected(self):
        index = dict(self.index, statutes=[self.meta])
        with self.assertRaisesRegex(ValueError, "ambiguous statute"):
            trace.load_sources(dict(index, statutes=[self.meta, self.meta]))
        with self.assertRaisesRegex(ValueError, "inconsistent national snapshot"):
            trace.load_sources(dict(index, pinned_mirror_commit="a" * 40))
        for change in (dict(sha256=""), dict(sha256="a" * 64), dict(effective_date="2020-02-30"),
                       dict(mirror_path="../test"), dict(mirror_path="other"), dict(module="unknown")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                trace.load_sources(dict(index, statutes=[dict(self.meta, **change)]))

    def test_source_file_and_paragraph_must_come_from_one_unambiguous_sec(self):
        statute = trace.ROOT.joinpath(*self.meta["module"].split(".")).with_suffix(".lean")
        text = statute.read_text(encoding="utf-8")
        sec = next(line for line in text.splitlines() if line.startswith("def s_51 "))
        for replacement in ("", sec + "\n" + sec, sec.replace("第051条.md", "第052条.md"),
                            sec.replace("法律/商标法/第051条.md", ""),
                            sec.replace('("1", .inForce)', '("1", .inForce), ("1", .inForce)')):
            with patch.object(Path, "read_text", return_value=text.replace(sec, replacement)):
                with self.assertRaises(ValueError):
                    trace.read_sections(trace.ROOT, self.meta)


if __name__ == "__main__":
    unittest.main()
