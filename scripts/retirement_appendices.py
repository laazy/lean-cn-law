"""Reflow a government HTML reprint of the four retirement tables without changing cells."""

from __future__ import annotations

import hashlib
import re
from html.parser import HTMLParser

from court_sources import IGNORED, official_paragraphs

CORPUS_ID = "gradual_retirement_decision"
SOURCE_URL = "https://www.guide.gov.cn/zwgk/fdzdgknr/flfg/gjfg/content_400014140"
BODY_SELECTOR = "class:printArea"
APPENDIX_START = "## 附件1:\n"
BODY_SHA256 = "42f80c26b4c38e85afd38978f2a38b2df16dc1288b8b92cdb98b824ee9a46a51"
AGE_COLUMNS = ("出生时间", "改革后法定退休年龄", "改革后退休时间", "延迟月数")
MINIMUM_COLUMNS = ("年　份", "当年最低缴费年限")
CATEGORIES = ("male60", "female55", "female50")
FIRST_YEARS = (1965, 1970, 1975)
ROW_COUNTS = (144, 144, 120)
YM = re.compile(r"([0-9]{4})年([0-9]{1,2})月")


class _Tables(HTMLParser):
    """Read cells inside the reprint's print body, retaining both kinds of span."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.ignored: list[str] = []
        self.tables: list[list[list[tuple[int, int, str]]]] = []
        self.active: str | None = None  # innermost open table, tr, td or th
        self.cell: list[str] = []
        self.span = (1, 1)

    def _finish_cell(self) -> None:
        if self.active in ("td", "th"):
            self.tables[-1][-1].append((*self.span, "".join(self.cell).strip()))
            self.cell.clear()
            self.active = "tr"

    def _finish_row(self) -> None:
        # HTML may omit cell and row end tags before the next sibling or
        # the end of the containing row, section or table.
        self._finish_cell()
        if self.active == "tr":
            self.active = "table"

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        # Match official_paragraphs even before entering printArea. A template
        # can contain a complete copy of the page or just a row of a table.
        if tag in IGNORED:
            self.ignored.append(tag)
            return
        if self.ignored:
            return
        attrs = dict(attributes)
        if tag == "div":
            if self.depth or "printArea" in (attrs.get("class") or "").split():
                self.depth += 1
        if not self.depth:
            return
        if tag == "table":
            if self.active is not None:
                raise ValueError("Nested retirement table")
            self.tables.append([])
            self.active = "table"
        elif tag in ("tr", "thead", "tbody", "tfoot"):
            if self.active is None:
                raise ValueError(f"<{tag}> outside a retirement table")
            self._finish_row()
            if tag == "tr":
                self.tables[-1].append([])
                self.active = "tr"
        elif tag in ("td", "th"):
            self._finish_cell()
            if self.active != "tr":
                raise ValueError(f"<{tag}> outside a retirement table row")
            self.active = tag
            self.span = tuple(int(attrs.get(name) or 1) for name in ("rowspan", "colspan"))
            if not all(1 <= n <= 24 for n in self.span):
                raise ValueError(f"Invalid retirement table span: {self.span}")

    def handle_endtag(self, tag: str) -> None:
        if self.ignored:
            if tag == self.ignored[-1]:
                self.ignored.pop()
            return
        if not self.depth:
            return
        if tag in ("td", "th"):
            if self.active != tag:
                raise ValueError(f"Unexpected </{tag}> in retirement table")
            self._finish_cell()
        elif tag in ("tr", "thead", "tbody", "tfoot", "table"):
            if self.active is None or (tag == "tr" and self.active == "table"):
                raise ValueError(f"Unexpected </{tag}> in retirement table")
            self._finish_row()
            if tag == "table":
                self.active = None
        elif tag == "div":
            self.depth -= 1
            if not self.depth and self.active is not None:
                raise ValueError("Unclosed retirement table at end of print area")

    def handle_data(self, data: str) -> None:
        if self.active in ("td", "th") and not self.ignored:
            self.cell.append(data)

    def close(self) -> None:
        super().close()
        if self.active is not None:
            raise ValueError("Unclosed retirement table at end of input")


def _rows(table: list[list[tuple[int, int, str]]]) -> list[tuple[str, ...]]:
    # Keep one value per visual cell, carrying the original age/delay values
    # down merged rows and removing only blank cells used for page layout.
    carried: dict[int, tuple[int, int, str]] = {}
    result = []
    for i, row in enumerate(table):
        carried = {c: entry for c, entry in carried.items() if i < entry[0]}
        col = 0
        for height, width, value in row:
            while col in carried:
                col += 1
            for c in range(col, col + width):
                if c in carried:
                    raise ValueError("Overlapping retirement table spans")
                carried[c] = (i + height, col, value)
            col += width
        result.append(tuple(value for c, (_, first, value) in sorted(carried.items())
                            if c == first and value))
    if any(entry[0] > len(table) for entry in carried.values()):
        raise ValueError("Retirement table rowspan runs past its last row")
    return result


def _month(value: str) -> int:
    match = YM.fullmatch(value)
    if not match or not 1 <= int(match[2]) <= 12:
        raise ValueError(f"Invalid retirement table year/month: {value!r}")
    return 12 * int(match[1]) + int(match[2]) - 1


def _age_rows(tables: list, step: str) -> list[tuple[str, ...]]:
    result = []
    for table in tables:
        for row in _rows(table):
            if not row or row == (step, step) or row == AGE_COLUMNS * 2:
                continue
            if len(row) != 8:
                raise ValueError(f"Unexpected retirement age table row: {row!r}")
            result.extend((row[:4], row[4:]))
    return sorted(result, key=lambda row: _month(row[0]))


def _markdown_table(columns: tuple[str, ...], rows: list[tuple[str, ...]]) -> str:
    return "\n".join("| " + " | ".join(row) + " |" for row in (columns, ("---",) * len(columns), *rows))


def extract_appendices(html: str) -> str:
    paragraphs = official_paragraphs(html, BODY_SELECTOR)
    parser = _Tables()
    parser.feed(html)
    parser.close()
    # The first table is reprint metadata, not part of the NPC decision.
    if parser.depth or len(parser.tables) != 7:
        raise ValueError("Unexpected retirement appendix table inventory")
    _, *age_tables, minimum_table = parser.tables
    out = []
    for i, tables in enumerate((age_tables[:2], age_tables[2:3], age_tables[3:]), 1):
        mark = f"附件{i}:"
        step = f"延迟法定退休年龄每{2 if i == 3 else 4}个月延迟1个月"
        at = paragraphs.index(mark)
        out.extend((f"## {mark}", paragraphs[at + 1], step,
                    _markdown_table(AGE_COLUMNS, _age_rows(tables, step))))
    at = paragraphs.index("附件4:")
    minimum_rows = _rows(minimum_table)
    if not minimum_rows or minimum_rows[0] != MINIMUM_COLUMNS:
        raise ValueError("Unexpected retirement minimum contribution columns")
    out.extend(("## 附件4:", paragraphs[at + 1], _markdown_table(MINIMUM_COLUMNS, minimum_rows[1:])))
    appendix = "\n\n".join(out) + "\n"
    verify_appendix_pin(appendix)
    return appendix


def verify_appendix_pin(appendix: str) -> None:
    digest = hashlib.sha256(appendix.encode("utf-8")).hexdigest()
    if digest != BODY_SHA256:
        raise ValueError(f"Official retirement appendices drift at {SOURCE_URL}: {digest}")


def _table_rows(section: str, columns: tuple[str, ...]) -> list[list[str]]:
    rows = [line[2:-2].split(" | ") for line in section.splitlines()
            if line.startswith("| ") and line.endswith(" |")]
    if rows[:2] != [list(columns), ["---"] * len(columns)] or any(len(row) != len(columns) for row in rows):
        raise ValueError("Unexpected retirement appendix columns")
    return rows[2:]


def lean_appendix_checks(corpus: str) -> str:
    """Check every original birth/age/retirement/delay cell and all 15 minimums in Lean."""
    sections = re.split(r"^## 附件[1-4]:$", corpus, flags=re.MULTILINE)
    if len(sections) != 5:
        raise ValueError("Missing retirement appendices")
    # Elaborate the three equalities once. Keep one kernel-checked example
    # per original row so a failing cohort still has its own source line.
    checks = [
        "import CnLaw.Semantics.Social.Pension.FlexibleRetirement",
        "open CnLaw.Semantics.FlexibleRetirement",
        "private abbrev matchesRow (category : Category) (birth age retirement delay : Nat) : Prop :=",
        "  statutoryMonth category birth = retirement ∧ birth + age = retirement ∧",
        "  statutoryIncrease category birth = delay",
    ]
    for section, category, first, count in zip(sections[1:4], CATEGORIES, FIRST_YEARS, ROW_COUNTS):
        rows = _table_rows(section, AGE_COLUMNS)
        if [_month(r[0]) for r in rows] != list(range(12 * first, 12 * first + count)):
            raise ValueError(f"Missing or repeated retirement cohort: {category}")
        for birth, age, retirement, delay in rows:
            age_match = re.fullmatch(r"([0-9]+)岁(?:([0-9]+)个月)?", age)
            if not age_match or not re.fullmatch(r"[0-9]+", delay):
                raise ValueError(f"Invalid retirement age or delay: {age!r}, {delay!r}")
            months = 12 * int(age_match[1]) + int(age_match[2] or 0)
            b, r = _month(birth), _month(retirement)
            checks.append(f"example : matchesRow .{category} {b} {months} {r} {delay} := by decide +kernel")
    rows = _table_rows(sections[4], MINIMUM_COLUMNS)
    if [r[0] for r in rows] != [f"{y}年" for y in range(2025, 2040)]:
        raise ValueError("Incomplete retirement minimum contribution schedule")
    for y, (_, value) in enumerate(rows, 2025):
        match = re.fullmatch(r"([0-9]+)年(?:[+＋]([0-9]+)个月)?", value)
        if not match:
            raise ValueError(f"Invalid retirement contribution minimum: {value!r}")
        months = 12 * int(match[1]) + int(match[2] or 0)
        checks.append(f"example : minimumMonths {y} = {months} := by decide")
    return "\n".join(checks) + "\n"
