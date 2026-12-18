"""Edition-scoped article order. Official inputs are labels only, never invented clauses."""
import json
from pathlib import Path
import unicodedata
import unittest

from citation_index import ARTICLE_KEY_RE, query, render_citation_index
from parsers import (ArticleId, ArticleMap, Coverage, article_label, article_parts, lean_article_id,
                     extract_refs_for_corpus, parse_article_label, parse_single_markdown)


def dot(digits):
    return ArticleId(91, dot=str(digits))


def parse(corpus, text, evidence=None, scope="A", reason="未核验覆盖"):
    rows = parse_single_markdown(corpus, Path("labels.md"), "labels.md", source_bytes=text.encode())
    return ArticleMap(rows, scope, evidence, reason)


# MOT Order 2022 No. 3, effective 2022-07-01, chapter A. Headings only.
# https://xxgk.mot.gov.cn/2020/gz/202201/t20220129_3639033.html
R4 = "CCAR-91-R4"
HEADINGS = "第91.1条\n第91.3条\n第91.5条"
CHECKED = Coverage(R4, "A", (dot(1), dot(3), dot(5)), frozenset({dot(2), dot(4)}))

# Synthetic only. Neither this reserved position nor these references occur in R4.
SYNTHETIC = "第91.1条 甲\n第91.2条 保留\n第91.3条 前条。本规则第91.1条。本规则第91.2条。"
OLD = Coverage("old", "A", (dot(1), dot(3)))
NEW = Coverage("new", "A", (dot(1), dot(2), dot(3)))


# Historical CCAR-91-R3, MOT Order 2018 No. 40, pp. 1–3, items II–IV.
# https://www.caac.gov.cn/PHONE/XXGK_17/XXGK/MHGZ/201812/P020181219501148553221.pdf
# Selected addresses on either side of the change, no adjacency evidence.
BEFORE = "pre-R3"
AFTER = "CCAR-91-R3"
AMENDMENT = {
    BEFORE: parse(BEFORE, "第91.703条\n第91.707条", scope="selection"),
    AFTER: parse(AFTER, unicodedata.normalize("NFKC", "第９１．４００条\n第９１．７０３条\n第９１．７０７条"),
                 scope="selection"),
}


class ArticleOrderTests(unittest.TestCase):
    def test_identity_display_and_reverse_lookup(self):
        span = parse(R4, HEADINGS, CHECKED)
        self.assertEqual(list(span), list(CHECKED.headings))
        self.assertEqual([a.header_raw for a in span.values()], HEADINGS.splitlines())
        self.assertEqual([article_label(k) for k in span], HEADINGS.splitlines())
        self.assertEqual(span.predecessors(R4), {dot(3): dot(1), dot(5): dot(3)})
        self.assertEqual(span.lookup(R4, dot(2)), "unused")
        self.assertEqual(span.lookup(R4, dot(6)), "unknown")
        self.assertNotEqual(dot(3), parse_article_label("第九十一条之三"))
        self.assertNotEqual(dot("30"), dot(3))
        self.assertEqual(str(parse_article_label("第91.03条")), "91.03")
        with self.assertRaises(ValueError):
            article_parts(dot(3))
        for bad in ("第91.3条之一", "第91.条", "第91.3.1条"):
            with self.assertRaises(ValueError):
                parse_article_label(bad)
        index = json.loads(render_citation_index([{"id": R4, "title_zh": "一般运行和飞行规则"}],
                                                 {R4: span}, [], set()))
        for key in ("91.1", "91.3", "91.5"):
            self.assertTrue(ARTICLE_KEY_RE.fullmatch(key))
            self.assertTrue(query(index, R4, key, None)["target"]["known"])
        self.assertNotIn("91.2", index["corpora"][R4]["articles"])

    def test_reservation_and_missing_evidence(self):
        span = parse("new", SYNTHETIC, NEW)
        self.assertEqual(span.lookup("new", dot(2)), "reserved")
        self.assertEqual(span.predecessors("new")[dot(3)], dot(2))
        self.assertEqual(span.predecessors("new", live_only=True)[dot(3)], dot(1))
        refs = extract_refs_for_corpus({"new": span})
        self.assertEqual([(r.target_article, r.resolved) for r in refs],
                         [(dot(1), True), (dot(2), False), (dot(2), False)])
        index = json.loads(render_citation_index([{"id": "new", "title_zh": "测试"}],
                                                 {"new": span}, refs, set()))
        reserved = query(index, "new", "91.2", None)
        self.assertTrue(reserved["target"]["known"])
        self.assertEqual(index["corpora"]["new"]["articles"]["91.2"], [])
        self.assertEqual({r["status"] for r in reserved["references"]}, {"unresolved"})
        for incomplete, reason in (
            (parse("new", SYNTHETIC), "未核验"),
            (parse("new", SYNTHETIC, reason="扫描缺页"), "扫描缺页"),
            (parse("new", SYNTHETIC, NEW, scope="B"), "作用域"),
            (parse("new", SYNTHETIC, OLD), "版本"),
            (parse("new", SYNTHETIC.replace("第91.2条 保留\n", ""), NEW), "解析缺口"),
        ):
            ref = next(r for r in extract_refs_for_corpus({"new": incomplete}) if r.words == "前条")
            self.assertFalse(ref.resolved)
            self.assertEqual(ref.target_article, 0)
            self.assertIn(reason, ref.resolution_note)
        self.assertEqual(incomplete.lookup("new", dot(2)), "gap")
        self.assertEqual(parse(R4, HEADINGS).predecessors(R4), {})
        self.assertFalse(extract_refs_for_corpus({"x": parse("x", "第一条 甲\n第二条 前条。")})[0].resolved)

    def test_inactive_body_is_not_a_live_predecessor(self):
        evidence = Coverage("new", "A", NEW.headings, inactive=frozenset({dot(2)}))
        span = parse("new", SYNTHETIC.replace("保留", "乙"), evidence)
        self.assertEqual(span.predecessors("new")[dot(3)], dot(2))
        self.assertEqual(span.predecessors("new", live_only=True)[dot(3)], dot(1))

        ref = next(r for r in extract_refs_for_corpus({"new": span}) if r.words == "前条")
        self.assertEqual((ref.target_article, ref.resolved), (dot(2), False))

    def test_unverified_ranges_do_not_abort_extraction(self):
        for phrase in ("本规则第91.1条至第91.5条", "本法第一条至第91.3条"):
            span = parse("old", f"第91.1条 甲\n第91.3条 {phrase}。前条。", OLD)
            diagnosis, previous = extract_refs_for_corpus({"old": span})
            self.assertFalse(diagnosis.resolved)
            self.assertIn("点号区间待核", diagnosis.resolution_note)
            self.assertEqual((previous.target_article, previous.resolved), (dot(1), True))

    def test_amendment_boundary(self):
        index = json.loads(render_citation_index(
            [{"id": c, "title_zh": "一般运行和飞行规则"} for c in AMENDMENT], AMENDMENT, [], set()))
        for corpus, span in AMENDMENT.items():
            self.assertEqual(span.predecessors(corpus), {})
            for address in ("91.703", "91.707"):
                self.assertTrue(query(index, corpus, address, None)["target"]["known"])
        with self.assertRaisesRegex(ValueError, "unknown target"):
            query(index, BEFORE, "91.400", None)
        self.assertTrue(query(index, AFTER, "91.400", None)["target"]["known"])

    def test_insertion_changes_only_the_new_snapshot(self):
        old = parse("old", "第91.1条 甲\n第91.3条 前条。", OLD)
        new = parse("new", "第91.1条 甲\n第91.2条 乙\n第91.3条 前条。", NEW)
        refs = extract_refs_for_corpus({"old": old, "new": new})
        self.assertEqual([(r.target_law_id, r.target_article, r.resolved) for r in refs],
                         [("old", dot(1), True), ("new", dot(2), True)])
        self.assertNotIn(dot(2), old)


def lean_article_order_checks():
    """Compare the kernel against the importer's results, including negative cases."""
    def key(n):
        return lean_article_id(n)

    lines = ["import CnLaw.Kernel.Index", "import CnLaw.Kernel.LawSource", "open CnLaw"]
    # Cross the actual importer -> skeleton formatter -> unified article
    # identity -> law source/position boundary on the official R4 headings.
    # The sample is not a full corpus or a verified normative snapshot.
    from build_national_skeleton import format_sec_def
    for row in parse(R4, HEADINGS, CHECKED).values():
        lines.append(format_sec_def("ccar-r4-heading-fixture", row))
    lines.append("""
example : s_91_dot_3.articleId = ArticleId.dotted 91 "3" := by decide
example : s_91_dot_3.articleId ≠ ArticleId.inserted 91 3 := by decide
example : s_91_dot_3.articleId ≠ ArticleId.dotted 91 "03" := by decide
example : ArticleId.key (.dotted 91 "400") = "91.400" := by decide
example : (⟨91, 0⟩ : ArticleId) = ArticleId.ordinary 91 := by decide
example : (⟨91, 3⟩ : ArticleId) = ArticleId.inserted 91 3 := by decide
example : (96 : ArticleId) = ArticleId.ordinary 96 := rfl
example : ArticleId.body = (⟨0, 0⟩ : ArticleId) := by decide
example : ArticleId.followedBy (.dotted 91 "1") (.dotted 91 "3") = false := by decide
example :
    let source : LawSource.SourceText :=
      ⟨⟨.pending "CCAR-91-R4" "一般运行和飞行规则", "2022-07-01",
         .dotted 91 "3", "0"⟩, "第91.3条"⟩
    let p : TextPosition := ⟨"ccar-r4-heading-fixture", "test-digest", s_91_dot_3.articleId, []⟩
    (LawSource.PositionedSource.mk p source).addressMatches = true ∧
      p.datedTarget? (fun _ => some "test-digest") = none ∧
      (LawSource.PositionedSource.mk { p with article := .inserted 91 3 } source).addressMatches = false := by decide
""")
    # Two observation days only. The start of this sample is not an enactment date.
    for name, span in AMENDMENT.items():
        rows = ", ".join(f"({key(n)}, .unknown)" for n in span)
        ident = "beforeChange" if name == BEFORE else "afterChange"
        lines.append(f'def {ident} : ArticleSpan := ⟨"{name}", "selection", [{rows}]⟩')
    lines.append("""
def selectedOn (day : Edition.Day) (id : ArticleId) : Option Status :=
  let samples : List Edition.Version := [
    ⟨"CCAR-91", beforeChange.corpus, "", 20181231, some (20190101, .superseded)⟩,
    ⟨"CCAR-91", afterChange.corpus, "", 20190101, none⟩]
  match Edition.lookup samples "CCAR-91" day with
  | .unique v => ([beforeChange, afterChange].find? (·.corpus == v.corpusId)).bind (·.status? id)
  | _ => none

example : selectedOn 20181231 (.dotted 91 "400") = none := by decide
example : selectedOn 20190101 (.dotted 91 "400") = some .unknown := by decide
""")
    for day in (20181231, 20190101):
        for addr in ("703", "707"):
            lines.append(f'example : selectedOn {day} (.dotted 91 "{addr}") = some .unknown := by decide')
    for i, (corpus, span) in enumerate([
        (R4, parse(R4, HEADINGS, CHECKED)),
        (R4, parse(R4, HEADINGS)),
        (R4, parse(R4, HEADINGS, CHECKED, scope="B")),
        ("old", parse("old", "第91.1条 甲\n第91.3条 乙", OLD)),
        ("new", parse("new", SYNTHETIC, NEW)),
        ("new", parse("new", SYNTHETIC.replace("保留", "乙"),
                      Coverage("new", "A", NEW.headings, inactive=frozenset({dot(2)})))),
        ("new", parse("new", SYNTHETIC.replace("第91.2条 保留\n", ""), NEW)),
        ("mixed", parse("mixed", "第九十一条 甲\n第九十一条之三 乙\n第91.3条 丙",
                        Coverage("mixed", "A", (91, ArticleId(91, 3), dot(3))))),
    ]):
        rows = []
        for n, a in span.items():
            status = "reserved" if a.reserved else "inForce" if a.paragraphs else "unknown"
            if span.coverage and n in span.coverage.inactive:
                status = "repealed"
            rows.append(f"({key(n)}, .{status})")
        lines.append(f'def s{i} : ArticleSpan := ⟨"{corpus}", "{span.scope}", [{", ".join(rows)}]⟩')
        evidence = "none"
        if c := span.coverage:
            ids = ", ".join(map(key, c.headings))
            evidence = f'(some ("{c.corpus}", "{c.scope}", [{ids}]))'
        # Both modes query the same span. A conjunction lets the kernel
        # reduce its ordering and coverage data once per fixture.
        checks = []
        for live in (False, True):
            previous = span.predecessors(corpus, live_only=live)
            for n in span:
                expected = f"some {key(previous[n])}" if n in previous else "none"
                checks.append(f"(s{i}.previous? {evidence} {key(n)} {str(live).lower()} = {expected})")
        lines.append("example :\n    " + " ∧\n    ".join(checks) + " := by decide +kernel")
    return "\n".join(lines) + "\n"
