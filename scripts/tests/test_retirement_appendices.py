"""Checks for merged table cells and appendix integrity independent of the manifest hash."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from corpus_sources import verify_official_corpus
from fetch_corpus import SPECS
from retirement_appendices import (
    AGE_COLUMNS, APPENDIX_START, CORPUS_ID, MINIMUM_COLUMNS, _Tables, _rows, _table_rows,
    extract_appendices, lean_appendix_checks,
)


class RetirementAppendicesTests(unittest.TestCase):
    def _source_html(self):
        def table(rows):
            return "<table>" + "".join(
                "<tr>" + "".join(f"<td>{value}</td>" for value in row) + "</tr>" for row in rows
            ) + "</table>"

        # Recreate the seven-table layout offline from the pinned Markdown.
        text = (ROOT / "corpus" / f"{CORPUS_ID}.md").read_text(encoding="utf-8")
        html = '<div class="printArea"><table></table>'
        for i, part in enumerate(text.split("## 附件")[1:], 1):
            html += f"<p>附件{i}:</p><p>{part.splitlines()[2]}</p>"
            if i == 4:
                html += table([MINIMUM_COLUMNS, *_table_rows(part, MINIMUM_COLUMNS)])
            else:
                rows = _table_rows(part, AGE_COLUMNS)
                paired = [a + b for a, b in zip(rows[::2], rows[1::2])]
                size = len(paired) if i == 2 else len(paired) // 2
                for start in range(0, len(paired), size):
                    html += table([AGE_COLUMNS * 2, *paired[start:start + size]])
        return html + "</div>", text[text.index(APPENDIX_START):]

    def test_table_boundary_matters_even_when_normalized_appendix_matches_pin(self):
        html, appendix = self._source_html()
        self.assertEqual(extract_appendices(html), appendix)

        # Move the closing tag before the last row, preserving all cell values.
        last = html.rindex("<tr>")
        orphan = html[:last] + "</table>" + html[last:].replace("</table>", "")
        with self.assertRaisesRegex(ValueError, "outside a retirement table"):
            extract_appendices(orphan)

    def test_inactive_table_cannot_supply_the_missing_official_appendix(self):
        html, _ = self._source_html()
        start = html.rindex("<table>")
        end = html.rindex("</table>") + len("</table>")
        for tag in ("template", "noscript"):
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, "table inventory"):
                extract_appendices(f"{html[:start]}<{tag}>{html[start:end]}</{tag}>{html[end:]}")
        row = html.rindex("<tr>")
        hidden = html[:row] + "<template>" + html[row:].replace("</tr>", "</tr></template>")
        with self.assertRaisesRegex(ValueError, "appendices drift"):
            extract_appendices(hidden)

    def test_inactive_markup_does_not_change_visible_table_or_cells(self):
        html, appendix = self._source_html()
        extra = '<template><div class="printArea"><table></table></div></template>'
        with self.subTest("inactive print area"):
            self.assertEqual(extract_appendices(extra + html), appendix)
        # Preserve visible text on both sides of an inactive subtree inside a cell.
        for markup in ("<script>0</script>", "<style>0</style>",
                       "<noscript>0</noscript>", "<template><template>0</template>1</template>"):
            with self.subTest(markup=markup):
                changed = html.replace("2025年</td>", f"20{markup}25年</td>", 1)
                self.assertNotEqual(changed, html)
                self.assertEqual(extract_appendices(changed), appendix)

    def test_adjacent_tables_and_optional_row_and_cell_end_tags(self):
        parser = _Tables()
        parser.feed('''<div class="printArea">
            <table><thead><tr><th>甲<th>乙</thead>
            <tbody><tr><td>一<td>二<tr><td>三<td>四</tbody></table>
            <table><tr><td><div>五</div></td></tr></table></div>
            <table><tr><td>旁栏</td></tr></table>''')
        parser.close()
        self.assertEqual([_rows(table) for table in parser.tables], [
            [("甲", "乙"), ("一", "二"), ("三", "四")], [("五",)],
        ])

    def test_rejects_orphan_rows_and_cells_instead_of_reusing_previous_table(self):
        for html in (
            "<tr><td>甲</td></tr>",
            "<table><tr><td>甲</td></tr></table><tr><td>乙</td></tr>",
            "<table><td>甲</td></table>",
            "<table><tr><td>甲</td></tr><td>乙</td></table>",
            "<table><thead><tr><th>甲</thead><th>乙</th></table>",
        ):
            with self.subTest(html=html), self.assertRaisesRegex(ValueError, "outside"):
                parser = _Tables()
                parser.feed(f'<div class="printArea">{html}</div>')
                parser.close()

    def test_rejects_ambiguous_table_boundaries(self):
        for html in (
            "<table><tr><td>甲<table></table></td></tr></table></div>",
            "<table><tr><th>甲</td></tr></table></div>",
            "<table><tr><td>甲</td></tr></div>",
            "<table><tr><td>甲",
        ):
            with self.subTest(html=html), self.assertRaisesRegex(ValueError, "retirement table"):
                parser = _Tables()
                parser.feed('<div class="printArea">' + html)
                parser.close()

    def test_expands_rowspans_and_drops_only_layout_blanks(self):
        parser = _Tables()
        parser.feed('''<div><table><tr><td>旁栏</td></tr></table></div>
            <div class="printArea"><table>
            <tr><td>1965年1月</td><td rowspan="2" colspan="2">60岁1个月</td>
                <td>2025年2月</td><td rowspan="2">1</td><td rowspan="2"></td></tr>
            <tr><td>1965年2月</td><td>2025年3月</td></tr>
            </table></div>''')
        self.assertEqual(len(parser.tables), 1)
        self.assertEqual(_rows(parser.tables[0]), [
            ("1965年1月", "60岁1个月", "2025年2月", "1"),
            ("1965年2月", "60岁1个月", "2025年3月", "1"),
        ])

    def test_rejects_overlapping_or_unfinished_spans(self):
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            _rows([[(1, 1, "A"), (2, 1, "B")], [(1, 2, "C")]])
        with self.assertRaisesRegex(ValueError, "last row"):
            _rows([[(2, 1, "A")]])

    def test_rehashed_appendix_drift_still_fails(self):
        corpus = ROOT / "corpus" / f"{CORPUS_ID}.md"
        manifest = json.loads((ROOT / "corpus/manifest.json").read_text(encoding="utf-8"))
        entry = next(row for row in manifest["corpora"] if row["id"] == CORPUS_ID)
        spec = next(row for row in SPECS if row.id == CORPUS_ID)
        original = corpus.read_bytes()
        for old, new in (("| 1969年9月 | 61岁3个月 | 2030年12月 | 15 |", "| 1969年9月 | 61岁3个月 | 2031年1月 | 15 |"),
                         ("## 附件1:", "## 附件0:")):
            with self.subTest(old=old), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "corpus").mkdir()
                changed = original.replace(old.encode(), new.encode(), 1)
                self.assertNotEqual(changed, original)
                (root / entry["local_file"]).write_bytes(changed)
                entry["sha256"] = hashlib.sha256(changed).hexdigest()
                with self.assertRaisesRegex(ValueError, "appendices drift|missing pinned official appendices"):
                    verify_official_corpus(root, manifest, [spec])

    def test_lean_input_checks_all_cohorts_and_years(self):
        text = (ROOT / "corpus" / f"{CORPUS_ID}.md").read_text(encoding="utf-8")
        checks = lean_appendix_checks(text)
        self.assertEqual(checks.count("\nexample : matchesRow "), 408)
        self.assertEqual(checks.count("\nexample : minimumMonths "), 15)
        self.assertEqual(checks.count("\nexample :"), 423)
        self.assertIn("statutoryMonth category birth = retirement ∧ birth + age = retirement ∧", checks)
        self.assertIn("statutoryIncrease category birth = delay", checks)
        self.assertIn("matchesRow .male60 23580 721 24301 1", checks)
        missing = text.replace("| 1965年1月 | 60岁1个月 | 2025年2月 | 1 |\n", "", 1)
        self.assertNotEqual(missing, text)
        with self.assertRaisesRegex(ValueError, "Missing or repeated retirement cohort"):
            lean_appendix_checks(missing)


if __name__ == "__main__":
    unittest.main()
