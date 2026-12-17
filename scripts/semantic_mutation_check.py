#!/usr/bin/env python3
"""Deterministic Lean 4 semantic proof mutation-testing engine & 8-department benchmark.

Responds directly to Discussion #1739 ("法律语义模型发生实质变化后，现有 Lean 证明能否发现？"):
mutates ONLY legal model definitions (`def` / `abbrev` bodies — NEVER `theorem` / `lemma` /
`example` statements, types, comments, or strings) using four structured legal-domain operator
families, compiles every mutant strictly in an isolated temporary copy with `lake env lean`,
and classifies each mutant honestly as:

  - KILLED   : The mutated model elaborates cleanly as an alternative legal rule, and existing
               Lean theorems (locally or in downstream importers) reject it.
  - SURVIVED : The mutated model and all checked proofs compile cleanly (weak-coverage alert).
  - INVALID  : The mutation fails syntax/elaboration/termination inside a definition or times out
               (excluded from the valid kill-rate denominator so kill rate is never inflated).

Usage:
  python3 scripts/semantic_mutation_check.py --check
  python3 scripts/semantic_mutation_check.py --file CnLaw/Semantics/Social/LaborContract/Basic.lean [--dry-run]
  python3 scripts/semantic_mutation_check.py --benchmark [--max-mutants-per-module 24] [--jobs 4] [--check-downstream] [--write]
"""

from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "results" / "semantic_mutation" / "benchmark.json"
OUT_REPORT = ROOT / "reports" / "semantic_mutation_benchmark.md"
SCHEMA_VERSION = "cnlaw.semantic_mutation_benchmark.v1"

OPERATOR_ORDER: tuple[str, ...] = (
    "comparison_flip",
    "threshold_perturb",
    "guard_branch_swap",
    "option_branch_omit",
)

OPERATOR_LABELS: dict[str, tuple[str, str]] = {
    "comparison_flip": ("边界比较符翻转 (`<`↔`≤` / `>`↔`≥`)", "Boundary comparison flip (`<`↔`≤` / `>`↔`≥`)"),
    "threshold_perturb": ("法定阈值扰动 (`+1` / `-1` / 比例偏移)", "Statutory threshold perturbation (`+1` / `-1` / rate shift)"),
    "guard_branch_swap": ("守卫与分支互换 (`&&`↔`||` / `∧`↔`∨` / `if` 翻转)", "Guard & branch swap (`&&`↔`||` / `∧`↔`∨` / `if` flip)"),
    "option_branch_omit": ("返回值/分支省略 (`some`→`none` / 枚举臂遗漏)", "Return-option / match-branch omission (`some`→`none` / arm drop)"),
}

VALID_STATUSES = frozenset({"KILLED", "SURVIVED", "INVALID"})
VALID_KILL_STAGES = frozenset({"local", "downstream", "none"})
LOCAL_INVALID_REASONS = frozenset({
    "timeout", "environment_error", "resource_limit", "def_elaboration_or_syntax_error",
    "unknown_compile_failure", "other_def_elaboration_error",
})
DOWNSTREAM_INVALID_REASONS = frozenset({
    "downstream_timeout", "downstream_environment_error", "downstream_resource_limit",
    "downstream_syntax_or_elab_error", "downstream_unknown_compile_failure", "downstream_incomplete",
})

MUTABLE_DECL_KINDS = frozenset({"def", "abbrev"})
PROOF_DECL_KINDS = frozenset({"theorem", "lemma", "example"})
OTHER_DECL_KINDS = frozenset(
    {"structure", "inductive", "class", "instance", "axiom", "opaque", "mutual"}
)
DIRECTIVE_KEYWORDS = frozenset(
    {
        "namespace",
        "end",
        "section",
        "open",
        "import",
        "variable",
        "universe",
        "set_option",
        "attribute",
        "run_cmd",
        "#eval",
        "#check",
        "#print",
        "#guard_msgs",
    }
)

_DECL_HEADER_RE = re.compile(
    r"^(?:@\[[^\]]*\]\s*)*"
    r"(?:(?:private|protected|noncomputable|partial|unsafe|scoped|local)\s+)*"
    r"(def|abbrev|theorem|lemma|example|structure|inductive|class|instance|axiom|opaque|mutual)\b"
    r"(?:\s+([A-Za-z_«][A-Za-z0-9_.'»]*))?"
)

_DIRECTIVE_RE = re.compile(
    r"^(namespace|end|section|open|import|variable|universe|set_option|attribute"
    r"|#eval|#check|#print|#guard_msgs)\b"
)

_STANDALONE_ATTR_RE = re.compile(r"^@\[[^\]]*\]\s*$")
_COMPARISON_RE = re.compile(r"(?<=\s)(<=|>=|<|≤|>|≥)(?=\s)")
_BOOL_CONN_RE = re.compile(r"(?<=\s)(&&|\|\||∧|∨)(?=\s)")
_INT_LITERAL_RE = re.compile(r"(?<![A-Za-z0-9_.])(\d+(?:_\d+)*)(?![A-Za-z0-9_])")
_SOME_RE = re.compile(r"(?<![A-Za-z0-9_.])some(?=[ \t]+)")
_LEAN_ERROR_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):\d+:\s*error(?:\([^\r\n)]+\))?:\s*(?P<message>.*)$"
)

_SYNTAX_INVALID_MARKERS = (
    "expected token",
    "unexpected token",
    "unexpected end of input",
    "unterminated",
    "unknown identifier",
    "unknown constant",
    "unknown namespace",
    "invalid syntax",
    "fail to show termination",
    "structural recursion cannot be used",
)

_ENVIRONMENT_ERROR_MARKERS = (
    "command not found", "no such file or directory", "permission denied",
    "object file", "does not exist", "unknown module prefix", "incompatible header", "failed to read file",
    "no default toolchain", "error: toolchain",
    "lean process failure (exit ",
)
_RESOURCE_LIMIT_MARKERS = (
    "(deterministic) timeout", "maximum number of heartbeats", "maximum recursion depth",
)

_NON_SEMANTIC_RETURN_RE = re.compile(r":\s*(?:String|IO(?:\s|$)|List\s+String)\b")
_ZERO_COMPARISON_LHS_RE = re.compile(r"(?<![:=!<>])(?:==|=|<|≤|>|≥)[ \t]*$")
_SIMPLE_CLOSED_RHS_RE = re.compile(
    r"^(?:true|false|none|\[\]|\d+(?:_\d+)*|\.[A-Za-z_][A-Za-z0-9_]*)$"
)


@dataclasses.dataclass(frozen=True)
class BenchmarkModuleSpec:
    dept_code: str
    dept_slug: str
    dept_zh: str
    dept_en: str
    module_rel: str
    statute_zh: str
    statute_en: str


BENCHMARK_MODULES: tuple[BenchmarkModuleSpec, ...] = (
    BenchmarkModuleSpec(
        dept_code="01",
        dept_slug="constitutional",
        dept_zh="宪法与宪法相关法",
        dept_en="Constitutional & Constitution-Related Law",
        module_rel="CnLaw/Semantics/Constitutional/Legislation/RecordReview.lean",
        statute_zh="《立法法》（2023修正）第110—120条备案审查程序",
        statute_en="Legislation Law (2023) Arts. 110–120 Filing & Review",
    ),
    BenchmarkModuleSpec(
        dept_code="02",
        dept_slug="civil-commercial",
        dept_zh="民法商法",
        dept_en="Civil & Commercial Law",
        module_rel="CnLaw/Semantics/CivilCommercial/Bankruptcy/Basic.lean",
        statute_zh="《企业破产法》别除权、清偿顺位瀑布与表决门槛",
        statute_en="Enterprise Bankruptcy Law Priorities & Voting Thresholds",
    ),
    BenchmarkModuleSpec(
        dept_code="03",
        dept_slug="administrative",
        dept_zh="行政法",
        dept_en="Administrative Law",
        module_rel="CnLaw/Semantics/Administrative/AdministrativePenalty/LateSurcharge.lean",
        statute_zh="《行政处罚法》（2021修订）第72条每日3%加处罚款与封顶",
        statute_en="Administrative Penalty Law (2021) Art. 72 Late Surcharge Cap",
    ),
    BenchmarkModuleSpec(
        dept_code="04",
        dept_slug="economic",
        dept_zh="经济法",
        dept_en="Economic Law",
        module_rel="CnLaw/Semantics/Economic/Taxation/IncomeTax.lean",
        statute_zh="《个人所得税法》（2018修正）专项附加扣除、综合所得与年终奖税率",
        statute_en="Individual Income Tax Law (2018) Deductions & Progressive Brackets",
    ),
    BenchmarkModuleSpec(
        dept_code="05",
        dept_slug="social",
        dept_zh="社会法",
        dept_en="Social Law",
        module_rel="CnLaw/Semantics/Social/LaborContract/Basic.lean",
        statute_zh="《劳动合同法》（2012修正）第19条试用期上限、第20条工资底线与第47条经济补偿",
        statute_en="Labor Contract Law (2012) Arts. 19, 20 & 47 Probation & Severance",
    ),
    BenchmarkModuleSpec(
        dept_code="06",
        dept_slug="ecology",
        dept_zh="生态环境法",
        dept_en="Ecological & Environmental Law",
        module_rel="CnLaw/Findings/NationalAudit/Ecological.lean",
        statute_zh="生态环境法部门（草原法、森林法、水土保持法、青藏高原生态保护法、能源法、野生动物保护法、生态环境法典）罚则核验",
        statute_en="Ecological & Environmental Statutes Penalty Audits",
    ),
    BenchmarkModuleSpec(
        dept_code="07",
        dept_slug="criminal",
        dept_zh="刑法",
        dept_en="Criminal Law",
        module_rel="CnLaw/Semantics/Criminal/Sentencing/SentenceMerge.lean",
        statute_zh="《刑法》第70、71条漏罪先并后减与新罪先减后并",
        statute_en="Criminal Law Arts. 70–71 Omitted & New Crime Sentence Merging",
    ),
    BenchmarkModuleSpec(
        dept_code="08",
        dept_slug="procedural",
        dept_zh="诉讼与非诉讼程序法",
        dept_en="Procedural & Non-Litigation Procedural Law",
        module_rel="CnLaw/Semantics/Procedural/CivilProcedure/AppealPeriods.lean",
        statute_zh="《民事诉讼法》（2023修正）第85、171条一审判决与裁定上诉期间",
        statute_en="Civil Procedure Law (2023) Arts. 85 & 171 Appeal Deadlines",
    ),
)


@dataclasses.dataclass(frozen=True)
class Declaration:
    kind: str
    name: str
    start_offset: int
    end_offset: int
    start_line: int
    end_line: int
    body_start_offset: int | None


@dataclasses.dataclass(frozen=True)
class MutantSpec:
    mutant_id: str
    fingerprint: str
    module_rel: str
    decl_name: str
    decl_start_line: int
    decl_end_line: int
    line: int
    operator: str
    sub_operator: str
    start_offset: int
    end_offset: int
    original: str
    replacement: str


def mask_lean_source(source: str) -> str:
    """Mask comments and string/char literals with spaces while preserving length & newlines."""
    chars = list(source)
    n = len(chars)
    i = 0
    block_depth = 0
    in_line_comment = False
    in_string = False

    while i < n:
        ch = chars[i]
        nxt = chars[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            else:
                chars[i] = " "
            i += 1
            continue

        if block_depth > 0:
            if ch == "/" and nxt == "-":
                chars[i] = " "
                chars[i + 1] = " "
                block_depth += 1
                i += 2
            elif ch == "-" and nxt == "/":
                chars[i] = " "
                chars[i + 1] = " "
                block_depth -= 1
                i += 2
            else:
                if ch != "\n":
                    chars[i] = " "
                i += 1
            continue

        if in_string:
            if ch == "\\" and i + 1 < n:
                chars[i] = " "
                if chars[i + 1] != "\n":
                    chars[i + 1] = " "
                i += 2
            elif ch == '"':
                chars[i] = " "
                in_string = False
                i += 1
            else:
                if ch != "\n":
                    chars[i] = " "
                i += 1
            continue

        if ch == "-" and nxt == "-":
            chars[i] = " "
            chars[i + 1] = " "
            in_line_comment = True
            i += 2
            continue

        if ch == "/" and nxt == "-":
            chars[i] = " "
            chars[i + 1] = " "
            block_depth = 1
            i += 2
            continue

        # Lean raw strings close at a quote followed by the opening hash count.
        # Backslashes are literal, even immediately before the closing quote.
        if ch == "r" and nxt in ('"', '#') and (
            i == 0 or not (source[i - 1].isalnum() or source[i - 1] in "_'!?")
        ):
            quote = i + 1
            while quote < n and source[quote] == '#':
                quote += 1
            if quote < n and source[quote] == '"':
                delimiter = '"' + source[i + 1:quote]
                close = source.find(delimiter, quote + 1)
                end = n if close < 0 else close + len(delimiter)
                while i < end:
                    if chars[i] != "\n":
                        chars[i] = " "
                    i += 1
                continue

        if ch == '"':
            chars[i] = " "
            in_string = True
            i += 1
            continue

        if ch == "'":
            prev = source[i - 1] if i > 0 else ""
            if not (prev.isalnum() or prev in ("_", "'")):
                # Lean character literal ('a' or '\n'); preserve prime identifiers like sv'.
                if i + 2 < n and source[i + 1] != "\\" and source[i + 1] != "\n" and source[i + 2] == "'":
                    chars[i] = chars[i + 1] = chars[i + 2] = " "
                    i += 3
                    continue
                if i + 3 < n and source[i + 1] == "\\" and source[i + 3] == "'":
                    chars[i] = chars[i + 1] = chars[i + 2] = chars[i + 3] = " "
                    i += 4
                    continue

        i += 1

    return "".join(chars)


def _line_starts(text: str) -> list[int]:
    starts = [0]
    idx = 0
    while True:
        pos = text.find("\n", idx)
        if pos == -1:
            break
        starts.append(pos + 1)
        idx = pos + 1
    return starts


def _offset_to_line(starts: list[int], offset: int) -> int:
    lo, hi = 0, len(starts) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if starts[mid] <= offset:
            lo = mid + 1
        else:
            hi = mid - 1
    return hi + 1  # 1-based


def _find_def_body_start(masked: str, start: int, end: int) -> int | None:
    """Return the offset immediately after top-level `:=` or at the first pattern-match `|`."""
    depth = 0
    i = start
    while i < end:
        ch = masked[i]
        if ch in "([{⟨":
            depth += 1
        elif ch in ")]}⟩":
            depth = max(0, depth - 1)
        elif depth == 0:
            if ch == ":" and i + 1 < end and masked[i + 1] == "=":
                return i + 2
            if ch == "\n":
                j = i + 1
                while j < end and masked[j] in " \t":
                    j += 1
                if j < end and masked[j] == "|":
                    return j
        i += 1
    return None


def parse_declarations(source: str, masked: str | None = None) -> list[Declaration]:
    """Parse column-0 declarations and indented proof boundaries with exact spans."""
    if masked is None:
        masked = mask_lean_source(source)
    starts = _line_starts(source)
    lines = masked.splitlines(keepends=True)

    raw_boundaries: list[tuple[int, int, str | None, str | None]] = []
    # Each entry: (start_offset, start_line_1based, kind_or_None_for_barrier, name_or_None)
    offset = 0
    for line_idx, line in enumerate(lines, start=1):
        header = line.lstrip()
        column_zero = bool(line and not line[0].isspace())
        m = _DECL_HEADER_RE.match(header)
        # Proof commands may be indented, but do not discover new mutable defs.
        if m and (
            column_zero
            or (
                m.group(1) in PROOF_DECL_KINDS
                and re.match(r"[\s:({\[⦃«]|$", header[m.end(1):])
            )
        ):
            kind = m.group(1)
            name = m.group(2) or f"<{kind}@L{line_idx}>"
            raw_boundaries.append((offset, line_idx, kind, name))
        elif (
            (m and re.match(r"[\s:({\[⦃«]|$", header[m.end(1):]))
            or (header.startswith("#") and not header.startswith(("#[", "#v[")))
            or re.match(r"run_cmd(?=$|[\s:({\[⦃«])", header)
            or (column_zero and _DIRECTIVE_RE.match(header))
            or _STANDALONE_ATTR_RE.match(header)
        ):
            # Commands such as #guard and indented non-proof declarations must not
            # be attributed to the preceding theorem, nor become mutation candidates.
            raw_boundaries.append((offset, line_idx, None, None))
        offset += len(line)

    declarations: list[Declaration] = []
    total_len = len(source)
    for idx, (start_off, start_line, kind, name) in enumerate(raw_boundaries):
        if kind is None or name is None:
            continue
        end_off = raw_boundaries[idx + 1][0] if idx + 1 < len(raw_boundaries) else total_len
        # Trim trailing whitespace/comments from end_line computation cleanly.
        trimmed_end = end_off
        while trimmed_end > start_off and masked[trimmed_end - 1].isspace():
            trimmed_end -= 1
        end_line = _offset_to_line(starts, max(start_off, trimmed_end - 1))
        body_start = _find_def_body_start(masked, start_off, end_off) if kind in MUTABLE_DECL_KINDS else None
        if body_start is not None:
            sig_masked = masked[start_off:body_start]
            if _NON_SEMANTIC_RETURN_RE.search(sig_masked):
                body_start = None
        declarations.append(
            Declaration(
                kind=kind,
                name=name,
                start_offset=start_off,
                end_offset=end_off,
                start_line=start_line,
                end_line=end_line,
                body_start_offset=body_start,
            )
        )
    return declarations


def _format_lean_int(value: int, original_token: str) -> str:
    if "_" in original_token and value >= 1000:
        return f"{value:_}"
    return str(value)


def _line_bounds(text: str, offset: int) -> tuple[int, int]:
    line_start = text.rfind("\n", 0, offset)
    line_start = 0 if line_start == -1 else line_start + 1
    line_end = text.find("\n", offset)
    line_end = len(text) if line_end == -1 else line_end
    return line_start, line_end


def _is_rate_context(masked_line: str, rel_start: int, rel_end: int, val: int) -> bool:
    """Detect percentage / rate literals like `(w * 80) / 100`, `3 * days * fineFen` with `100 *`."""
    if not (1 <= val < 100):
        return False
    if not re.search(r"(?<![A-Za-z0-9_])100(?![A-Za-z0-9_])", masked_line):
        return False
    left = masked_line[max(0, rel_start - 16) : rel_start]
    right = masked_line[rel_end : min(len(masked_line), rel_end + 16)]
    return ("*" in left or "*" in right or "/" in right)


def _find_balanced_if_swaps(
    source: str, masked: str, body_start: int, body_end: int
) -> list[tuple[int, int, str, str]]:
    """Find balanced `if <cond> then <A> else <B>` spans and produce safe branch-swapped replacements."""
    results: list[tuple[int, int, str, str]] = []
    # Tokenize keywords & brackets inside masked[body_start:body_end].
    tok_re = re.compile(r"\b(?:if|then|else|let|match|with)\b|[()\[\]{}⟨⟩,\n]")
    tokens = list(tok_re.finditer(masked, body_start, body_end))

    for idx, tok in enumerate(tokens):
        if tok.group(0) != "if":
            continue
        if_start = tok.start()
        if_line_start, _ = _line_bounds(masked, if_start)
        if_col = if_start - if_line_start
        # If preceded on the same line by `else `, use the line indentation for layout stopping.
        line_indent = len(masked[if_line_start:if_start]) - len(masked[if_line_start:if_start].lstrip(" \t"))

        # Find matching `then` and `else` at depth 0, if_depth 0.
        depth = 0
        if_depth = 0
        then_tok: re.Match[str] | None = None
        else_tok: re.Match[str] | None = None
        else_tok_idx = -1

        for j in range(idx + 1, len(tokens)):
            t = tokens[j]
            val = t.group(0)
            if val in "([{⟨":
                depth += 1
            elif val in ")]}⟩":
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0:
                if val == "if":
                    if_depth += 1
                elif val == "then" and if_depth == 0 and then_tok is None:
                    then_tok = t
                elif val == "else":
                    if if_depth > 0:
                        if_depth -= 1
                    elif then_tok is not None:
                        else_tok = t
                        else_tok_idx = j
                        break

        if then_tok is None or else_tok is None:
            continue

        then_raw = source[then_tok.end() : else_tok.start()]
        then_masked = masked[then_tok.end() : else_tok.start()]
        then_stripped = then_raw.strip()
        if not then_masked.strip():
            continue

        # Determine end of `else` branch cleanly.
        else_start = else_tok.end()
        # Skip leading spaces/newlines to see if else branch starts with `if` or is single-line.
        k = else_start
        while k < body_end and masked[k] in " \t":
            k += 1
        else_same_line = k < body_end and masked[k] != "\n"
        else_starts_with_compound = bool(
            re.match(r"(?:if|let|match)\b", masked[k:body_end].lstrip())
        )

        # Scan tokens after `else_tok` to find balanced `else_end`.
        depth = 0
        nested_if = 0
        else_end = body_end
        for j in range(else_tok_idx + 1, len(tokens)):
            t = tokens[j]
            val = t.group(0)
            if val in "([{⟨":
                depth += 1
            elif val in ")]}⟩":
                if depth == 0:
                    else_end = t.start()
                    break
                depth -= 1
            elif depth == 0:
                if val == ",":
                    else_end = t.start()
                    break
                if val == "if":
                    nested_if += 1
                elif val == "else":
                    if nested_if > 0:
                        nested_if -= 1
                    else:
                        else_end = t.start()
                        break
                elif val == "\n":
                    if nested_if > 0:
                        continue
                    # Inspect next non-blank line.
                    nxt_pos = t.end()
                    while nxt_pos < body_end and masked[nxt_pos] in " \t\n":
                        nxt_pos += 1
                    if nxt_pos >= body_end:
                        else_end = t.start()
                        break
                    nxt_line_start, _ = _line_bounds(masked, nxt_pos)
                    nxt_indent = nxt_pos - nxt_line_start
                    nxt_rest = masked[nxt_pos:body_end]
                    if else_same_line and not else_starts_with_compound:
                        # Single-line simple else expression stops at EOL unless continuation is indented deeper.
                        if nxt_indent <= max(line_indent, if_col) or nxt_rest.startswith(("|", "else", "let ", ")", "]", "}")):
                            else_end = t.start()
                            break
                    else:
                        if nxt_indent <= line_indent and not nxt_rest.startswith("else"):
                            else_end = t.start()
                            break
                        if nxt_rest.startswith("|") and nxt_indent <= if_col:
                            else_end = t.start()
                            break

        # Trim trailing whitespace/comments from else_end so the edit span is tight.
        while else_end > else_start and masked[else_end - 1].isspace():
            else_end -= 1
        # Also backtrack past trailing whitespace in source.
        while else_end > else_start and source[else_end - 1].isspace():
            else_end -= 1

        else_raw = source[else_start:else_end]
        else_masked = masked[else_start:else_end]
        else_stripped = else_raw.strip()
        if not else_masked.strip():
            continue
        if then_stripped == else_stripped:
            continue

        # Skip swaps if the `else` branch itself is a chained `else if` on a multi-line ladder
        # where swapping changes outer structure awkwardly; wait — wrapping in parens makes it valid!
        def _safe_branch(expr_text: str) -> str:
            s = expr_text.strip()
            if "\n" in s or re.match(r"^(?:if|let|match)\b", s):
                return f"({s})"
            return s

        cond_raw = source[if_start : then_tok.end()]
        original_span = source[if_start:else_end]
        replacement_span = f"{cond_raw} {_safe_branch(else_stripped)} else {_safe_branch(then_stripped)}"
        if original_span != replacement_span:
            results.append((if_start, else_end, original_span, replacement_span))

    return results


def _find_some_to_none_spans(
    source: str, masked: str, body_start: int, body_end: int
) -> list[tuple[int, int, str, str]]:
    """Find value-level `some <arg>` return expressions and replace them with `none`."""
    results: list[tuple[int, int, str, str]] = []
    for m in _SOME_RE.finditer(masked, body_start, body_end):
        start = m.start()
        line_start, line_end = _line_bounds(masked, start)
        line_prefix = masked[line_start:start]
        line_suffix = masked[m.end() : line_end]
        # Skip pattern-matching LHS like `| some s =>` or `| some sDay, some fDay =>`.
        if "|" in line_prefix and "=>" in line_suffix:
            continue
        if line_prefix.lstrip().startswith("|") and "=>" not in line_prefix:
            continue

        # Parse the argument immediately after `some `.
        arg_start = m.end()
        while arg_start < body_end and masked[arg_start] in " \t":
            arg_start += 1
        if arg_start >= body_end or masked[arg_start] == "\n":
            continue

        first_ch = masked[arg_start]
        arg_end = arg_start
        if first_ch in "([{⟨":
            close_map = {"(": ")", "[": "]", "{": "}", "⟨": "⟩"}
            stack = [close_map[first_ch]]
            pos = arg_start + 1
            while pos < body_end and stack:
                c = masked[pos]
                if c in close_map:
                    stack.append(close_map[c])
                elif c == stack[-1]:
                    stack.pop()
                pos += 1
            if stack:
                continue
            arg_end = pos
        else:
            atom = re.match(r"(?:\.?[A-Za-z_][A-Za-z0-9_.'₀-₉]*|\d+(?:_\d+)*)", masked[arg_start:body_end])
            if not atom:
                continue
            arg_end = arg_start + atom.end()

        original = source[start:arg_end]
        results.append((start, arg_end, original, "none"))
    return results


def _find_match_omissions(
    source: str, masked: str, decl: Declaration
) -> list[tuple[int, int, str, str, str]]:
    """Find `or_pattern_drop` and `match_arm_collapse` mutations inside a `def` body."""
    if decl.body_start_offset is None:
        return []
    body_start = decl.body_start_offset
    body_end = decl.end_offset
    results: list[tuple[int, int, str, str, str]] = []

    # 1. `or_pattern_drop`: multi-constructor patterns `| .a | .b => ...` when a wildcard `| _ =>` exists.
    body_line_start, _ = _line_bounds(masked, body_start)
    body_masked = masked[body_line_start:body_end]
    has_wildcard = bool(re.search(r"^\s*\|\s*_\s*=>", body_masked, re.MULTILINE))
    if has_wildcard:
        # Find spans starting with `|` and ending with `=>` (possibly across consecutive `|` lines).
        arm_re = re.compile(
            r"(?m)^([ \t]*\|[^\n]*?(?:\n[ \t]*\|[^\n]*?)*?)\s*=>"
        )
        for arm_m in arm_re.finditer(masked, body_line_start, body_end):
            if arm_m.end(1) <= body_start:
                continue
            pat_block = arm_m.group(1)
            pat_base = arm_m.start(1)
            # Extract individual `| <ctor>` tokens inside this pattern block.
            ctor_matches = list(
                re.finditer(r"(\|[ \t]*)(\.[A-Za-z_][A-Za-z0-9_]*)", pat_block)
            )
            if len(ctor_matches) < 2:
                continue
            # Ensure no other non-ctor text breaks the or-pattern list (skip tuples/binders).
            cleaned = re.sub(r"\|[ \t]*\.[A-Za-z_][A-Za-z0-9_]*", "", pat_block).strip()
            if cleaned:
                continue
            for cm_idx, cm in enumerate(ctor_matches):
                if cm_idx == 0:
                    # Drop the first constructor together with the following `|` so the leading `|` remains.
                    nxt = ctor_matches[1]
                    drop_start = pat_base + cm.start(2)
                    drop_end = pat_base + nxt.start(2)
                    orig = source[drop_start:drop_end]
                    results.append((drop_start, drop_end, orig, "", "or_pattern_drop"))
                else:
                    drop_start = pat_base + cm.start(1)
                    drop_end = pat_base + cm.end(2)
                    orig = source[drop_start:drop_end]
                    results.append((drop_start, drop_end, orig, "", "or_pattern_drop"))

    # 2. `match_arm_collapse`: for top-level pattern-match `def`s (body starts with `|`).
    if body_start < body_end and masked[body_start] == "|":
        body_line_start, _ = _line_bounds(masked, body_start)
        arm_indent = body_start - body_line_start
        # Collect top-level arms at exact `arm_indent`.
        arm_starts: list[int] = []
        pos = body_start
        while pos < body_end:
            ls, le = _line_bounds(masked, pos)
            line_m = masked[ls:le]
            if (
                len(line_m) > arm_indent
                and line_m[:arm_indent].strip() == ""
                and line_m[arm_indent] == "|"
                and "=>" in line_m[arm_indent:]
            ):
                arm_starts.append(ls + arm_indent)
            pos = le + 1

        arms: list[tuple[int, int, str, str, int, int]] = []
        # (arm_start, arm_end, pat_str, rhs_str, rhs_start, rhs_end)
        for idx, a_start in enumerate(arm_starts):
            a_end = arm_starts[idx + 1] if idx + 1 < len(arm_starts) else body_end
            arrow = masked.find("=>", a_start, a_end)
            if arrow == -1:
                continue
            pat_str = masked[a_start:arrow].strip()
            rhs_start = arrow + 2
            while rhs_start < a_end and masked[rhs_start] in " \t\n":
                rhs_start += 1
            rhs_end = a_end
            while rhs_end > rhs_start and masked[rhs_end - 1].isspace():
                rhs_end -= 1
            while rhs_end > rhs_start and source[rhs_end - 1].isspace():
                rhs_end -= 1
            if rhs_end <= rhs_start:
                continue
            rhs_str = source[rhs_start:rhs_end].strip()
            arms.append((a_start, a_end, pat_str, rhs_str, rhs_start, rhs_end))

        if len(arms) >= 2:
            # Choose a closed fallback RHS (preferring wildcard `| _ => <closed>`, else shortest closed RHS).
            fallback_rhs: str | None = None
            for _, _, pat_str, rhs_str, _, _ in arms:
                if re.fullmatch(r"\|\s*_", pat_str) and _SIMPLE_CLOSED_RHS_RE.fullmatch(rhs_str):
                    fallback_rhs = rhs_str
                    break
            if fallback_rhs is None:
                closed_candidates = [
                    rhs_str for _, _, _, rhs_str, _, _ in arms if _SIMPLE_CLOSED_RHS_RE.fullmatch(rhs_str)
                ]
                if closed_candidates:
                    # Deterministically prefer `0` or `false` or `none` if present, else shortest then lex.
                    priority = {"none": 0, "false": 1, "0": 2}
                    closed_candidates.sort(key=lambda s: (priority.get(s, 3), len(s), s))
                    fallback_rhs = closed_candidates[0]

            if fallback_rhs is not None:
                for _, _, pat_str, rhs_str, rhs_start, rhs_end in arms:
                    if re.fullmatch(r"\|\s*_", pat_str):
                        continue
                    if rhs_str == fallback_rhs:
                        continue
                    results.append((rhs_start, rhs_end, source[rhs_start:rhs_end], fallback_rhs, "match_arm_collapse"))

    return results


def _make_fingerprint(
    module_rel: str,
    decl_name: str,
    operator: str,
    sub_operator: str,
    start_offset: int,
    original: str,
    replacement: str,
) -> str:
    h = hashlib.sha256()
    for part in (module_rel, decl_name, operator, sub_operator, str(start_offset), original, replacement):
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:12]


def generate_mutants_for_source(
    source: str,
    module_rel: str,
    *,
    id_prefix: str = "M",
) -> tuple[list[Declaration], list[MutantSpec]]:
    """Generate all deterministic legal-domain mutants strictly inside `def`/`abbrev` bodies."""
    masked = mask_lean_source(source)
    starts = _line_starts(source)
    declarations = parse_declarations(source, masked)

    candidates: list[MutantSpec] = []
    seen_edits: set[tuple[int, int, str]] = set()

    def add_mutant(
        decl: Declaration,
        operator: str,
        sub_operator: str,
        start_off: int,
        end_off: int,
        original: str,
        replacement: str,
    ) -> None:
        if original == replacement:
            return
        key = (start_off, end_off, replacement)
        if key in seen_edits:
            return
        seen_edits.add(key)
        line = _offset_to_line(starts, start_off)
        fp = _make_fingerprint(
            module_rel, decl.name, operator, sub_operator, start_off, original, replacement
        )
        candidates.append(
            MutantSpec(
                mutant_id=f"{id_prefix}-{len(candidates) + 1:03d}",
                fingerprint=fp,
                module_rel=module_rel,
                decl_name=decl.name,
                decl_start_line=decl.start_line,
                decl_end_line=decl.end_line,
                line=line,
                operator=operator,
                sub_operator=sub_operator,
                start_offset=start_off,
                end_offset=end_off,
                original=original,
                replacement=replacement,
            )
        )

    comp_map = {
        "<": ("≤", "lt_to_le"),
        "≤": ("<", "le_to_lt"),
        "<=": ("<", "le_to_lt"),
        ">": ("≥", "gt_to_ge"),
        "≥": (">", "ge_to_gt"),
        ">=": (">", "ge_to_gt"),
    }
    conn_map = {
        "&&": ("||", "and_to_or"),
        "||": ("&&", "or_to_and"),
        "∧": ("∨", "prop_and_to_or"),
        "∨": ("∧", "prop_or_to_and"),
    }

    for decl in declarations:
        if decl.kind not in MUTABLE_DECL_KINDS or decl.body_start_offset is None:
            continue
        b_start = decl.body_start_offset
        b_end = decl.end_offset

        # 1. comparison_flip
        for m in _COMPARISON_RE.finditer(masked, b_start, b_end):
            tok = m.group(1)
            repl, sub_op = comp_map[tok]
            add_mutant(decl, "comparison_flip", sub_op, m.start(1), m.end(1), tok, repl)

        # 2. threshold_perturb
        for m in _INT_LITERAL_RE.finditer(masked, b_start, b_end):
            tok = m.group(1)
            val = int(tok.replace("_", ""))
            ls, le = _line_bounds(masked, m.start(1))
            line_m = masked[ls:le]
            rel_s = m.start(1) - ls
            rel_e = m.end(1) - ls
            if val == 0:
                if _ZERO_COMPARISON_LHS_RE.search(line_m[:rel_s]):
                    add_mutant(decl, "threshold_perturb", "zero_to_one", m.start(1), m.end(1), tok, "1")
            elif _is_rate_context(line_m, rel_s, rel_e, val):
                shifted = val + 5 if (val >= 10 and val + 5 <= 99) else (val - 5 if val >= 10 else val + 1)
                add_mutant(
                    decl,
                    "threshold_perturb",
                    "pct_shift",
                    m.start(1),
                    m.end(1),
                    tok,
                    _format_lean_int(shifted, tok),
                )
            else:
                add_mutant(
                    decl,
                    "threshold_perturb",
                    "threshold_inc",
                    m.start(1),
                    m.end(1),
                    tok,
                    _format_lean_int(val + 1, tok),
                )
                if val >= 2:
                    add_mutant(
                        decl,
                        "threshold_perturb",
                        "threshold_dec",
                        m.start(1),
                        m.end(1),
                        tok,
                        _format_lean_int(val - 1, tok),
                    )

        # 3. guard_branch_swap
        for m in _BOOL_CONN_RE.finditer(masked, b_start, b_end):
            tok = m.group(1)
            repl, sub_op = conn_map[tok]
            add_mutant(decl, "guard_branch_swap", sub_op, m.start(1), m.end(1), tok, repl)

        for s_off, e_off, orig, repl in _find_balanced_if_swaps(source, masked, b_start, b_end):
            add_mutant(decl, "guard_branch_swap", "if_branch_swap", s_off, e_off, orig, repl)

        # 4. option_branch_omit
        for s_off, e_off, orig, repl in _find_some_to_none_spans(source, masked, b_start, b_end):
            add_mutant(decl, "option_branch_omit", "some_to_none", s_off, e_off, orig, repl)

        for s_off, e_off, orig, repl, sub_op in _find_match_omissions(source, masked, decl):
            add_mutant(decl, "option_branch_omit", sub_op, s_off, e_off, orig, repl)

    return declarations, candidates


def select_stratified_mutants(
    candidates: list[MutantSpec],
    max_mutants: int,
    *,
    id_prefix: str = "M",
) -> list[MutantSpec]:
    """Deterministically select up to `max_mutants` via stratified round-robin over operators & defs."""
    if max_mutants <= 0 or len(candidates) <= max_mutants:
        chosen = list(candidates)
    else:
        # Group by operator -> decl_name -> list[MutantSpec] preserving source order.
        by_op: dict[str, list[list[MutantSpec]]] = {}
        for op in OPERATOR_ORDER:
            decl_buckets: dict[str, list[MutantSpec]] = {}
            for cand in candidates:
                if cand.operator == op:
                    decl_buckets.setdefault(cand.decl_name, []).append(cand)
            if decl_buckets:
                by_op[op] = list(decl_buckets.values())

        # Flatten each operator's queue by round-robin across declarations.
        op_queues: dict[str, list[MutantSpec]] = {}
        for op, buckets in by_op.items():
            q: list[MutantSpec] = []
            max_len = max(len(b) for b in buckets)
            for round_idx in range(max_len):
                for bucket in buckets:
                    if round_idx < len(bucket):
                        q.append(bucket[round_idx])
            op_queues[op] = q

        chosen = []
        active_ops = [op for op in OPERATOR_ORDER if op_queues.get(op)]
        cursors = {op: 0 for op in active_ops}
        while len(chosen) < max_mutants and active_ops:
            next_active: list[str] = []
            for op in active_ops:
                if len(chosen) >= max_mutants:
                    break
                cur = cursors[op]
                if cur < len(op_queues[op]):
                    chosen.append(op_queues[op][cur])
                    cursors[op] = cur + 1
                    if cursors[op] < len(op_queues[op]):
                        next_active.append(op)
            active_ops = next_active

        # Re-sort chosen mutants in canonical source order for clean deterministic reporting.
        chosen.sort(key=lambda m: (m.line, m.start_offset, OPERATOR_ORDER.index(m.operator), m.sub_operator))

    return [
        dataclasses.replace(m, mutant_id=f"{id_prefix}-{idx:02d}")
        for idx, m in enumerate(chosen, start=1)
    ]


def apply_mutant(source: str, mutant: MutantSpec) -> str:
    """Return mutated source text (pure function; never modifies files on disk)."""
    actual = source[mutant.start_offset : mutant.end_offset]
    if actual != mutant.original:
        raise ValueError(
            f"Mutant span mismatch at {mutant.module_rel}:{mutant.line}: "
            f"expected {mutant.original!r}, found {actual!r}"
        )
    return source[: mutant.start_offset] + mutant.replacement + source[mutant.end_offset :]


def _module_name_from_rel(module_rel: str) -> str:
    return module_rel[:-5].replace("/", ".") if module_rel.endswith(".lean") else module_rel.replace("/", ".")


def discover_direct_importers(module_rel: str, root: Path = ROOT) -> list[str]:
    """Find directly compilable consumers, excluding aggregate roots and source fragments.

    CnLaw/CnLawNormVerify are Lake libraries; scripts/judgments contains standalone
    witnesses. Compiling a witness checks its proofs but does not execute its `main`.
    Keep the former Semantics/Findings order, then append the additional consumers.
    """
    mod_name = _module_name_from_rel(module_rel)
    importers: list[str] = []
    for sub in ("CnLaw", "CnLawNormVerify", "scripts/judgments"):
        base = root / sub
        for path in sorted(base.rglob("*.lean")):
            rel = path.relative_to(root).as_posix()
            if rel == module_rel or any(
                part.startswith(".") or part == "__pycache__" for part in path.relative_to(base).parts
            ):
                continue
            if _directly_imports(path.read_text(encoding="utf-8"), mod_name):
                importers.append(rel)
    return sorted(importers, key=lambda rel: (
        0 if rel.startswith("CnLaw/Semantics/") else 1 if rel.startswith("CnLaw/Findings/") else 2,
        rel,
    ))


def direct_imports(source: str) -> set[str]:
    masked = mask_lean_source(source)
    return {
        name
        for match in re.finditer(r"^[ \t]*import\s+([^\n]+)", masked, re.MULTILINE)
        for name in match.group(1).split()
    }


def _directly_imports(source: str, module_name: str) -> bool:
    # Masking only replaces characters with whitespace. A missing literal
    # cannot become an import, but every hit still needs the full lexer.
    return module_name in source and module_name in direct_imports(source)


def _downstream_unchecked_sources(module_rel: str, root: Path) -> list[str]:
    # This file is generator input: snapshots/imports are supplied by the generated
    # CnLaw/Generated/*/NormVerify.lean entries, which are discovered above.
    rel = "scripts/norm_verify_witnesses.lean"
    path = root / rel
    if path.is_file() and _directly_imports(path.read_text(encoding="utf-8"), _module_name_from_rel(module_rel)):
        return [rel]
    return []


def _to_wsl_path(path: Path) -> str:
    resolved = path.resolve()
    if os.name != "nt":
        return resolved.as_posix()
    return "/mnt/" + resolved.drive[0].lower() + resolved.as_posix()[2:]


def _lean_shell_cmd(inner: str, root: Path = ROOT) -> list[str]:
    if os.name == "nt":
        wsl_root = _to_wsl_path(root)
        return [
            "wsl",
            "--exec",
            "bash",
            "-lc",
            f'export PATH="$HOME/.elan/bin:$PATH"; cd {shlex.quote(wsl_root)} && {inner}',
        ]
    return [
        "bash",
        "-lc",
        f'export PATH="$HOME/.elan/bin:$PATH"; cd {shlex.quote(str(root))} && {inner}',
    ]


def get_lean_version(root: Path = ROOT) -> str:
    proc = subprocess.run(
        _lean_shell_cmd("lean --version", root=root),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to query lean --version: {proc.stdout.strip()}")
    return proc.stdout.strip().splitlines()[0]


def get_git_head(root: Path = ROOT) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--short=12", "HEAD"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    # Fallback for WSL reading a Windows-created git worktree `.git` pointer file.
    dot_git = root / ".git"
    if dot_git.is_file():
        line = dot_git.read_text(encoding="utf-8", errors="replace").strip()
        if line.startswith("gitdir:"):
            raw_dir = line.split(":", 1)[1].strip()
            m = re.match(r"^([A-Za-z]):[\\/](.*)$", raw_dir)
            if m and os.name != "nt":
                git_dir = Path(f"/mnt/{m.group(1).lower()}/{m.group(2).replace(chr(92), '/')}")
            else:
                git_dir = Path(raw_dir)
            head_file = git_dir / "HEAD"
            if head_file.is_file():
                head_ref = head_file.read_text(encoding="utf-8", errors="replace").strip()
                if head_ref.startswith("ref:"):
                    ref_name = head_ref.split(":", 1)[1].strip()
                    commondir_file = git_dir / "commondir"
                    base_dir = (git_dir / commondir_file.read_text(encoding="utf-8").strip()).resolve() if commondir_file.is_file() else git_dir
                    ref_path = base_dir / ref_name
                    if ref_path.is_file():
                        return ref_path.read_text(encoding="utf-8").strip()[:12]
                    packed = base_dir / "packed-refs"
                    if packed.is_file():
                        for pline in packed.read_text(encoding="utf-8", errors="replace").splitlines():
                            if pline.endswith(" " + ref_name):
                                return pline.split()[0][:12]
                elif re.fullmatch(r"[0-9a-fA-F]{12,40}", head_ref):
                    return head_ref[:12]
    return "unknown"


def _populate_olean_symlink_overlay(
    lake_lean_lib: Path,
    olean_root: Path,
    override_rel: str,
) -> None:
    """Create a read-only symlink mirror of `.lake/build/lib/lean` excluding `override_rel`."""
    if not lake_lean_lib.exists():
        return
    override_stem = Path(override_rel).with_suffix("").as_posix()
    for src in lake_lean_lib.rglob("*"):
        rel = src.relative_to(lake_lean_lib)
        dst = olean_root / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
            continue
        rel_posix = rel.as_posix()
        # Skip the overridden module's own .olean/.ilean/.olean.* artifacts so Lean loads the mutant.
        if rel_posix == override_stem + ".olean" or rel_posix.startswith(override_stem + ".olean.") or rel_posix == override_stem + ".ilean":
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            os.symlink(src.resolve(), dst)


def _run_isolated_lean_compile(
    source_text: str,
    *,
    root: Path = ROOT,
    timeout_sec: int = 90,
    module_rel: str | None = None,
    downstream_rels: list[str] | None = None,
) -> tuple[int, str, str | None, str, list[str]]:
    """Compile `source_text` strictly in an ephemeral temp directory (zero repo writes).

    Returns:
        (local_rc, local_output, killed_downstream_rel, downstream_output, downstream_checked)
    """
    downstream_rels = downstream_rels or []
    rel_clean = Path(module_rel).as_posix() if module_rel else "Mutant.lean"
    olean_rel = Path(rel_clean).with_suffix(".olean").as_posix()

    if os.name != "nt":
        with tempfile.TemporaryDirectory(prefix="cnlaw_mut_") as td:
            td_path = Path(td)
            src_root = td_path / "src"
            mutant_file = src_root / rel_clean
            mutant_file.parent.mkdir(parents=True, exist_ok=True)
            mutant_file.write_text(source_text, encoding="utf-8", newline="\n")

            olean_root = td_path / "olean"
            olean_out = olean_root / olean_rel
            if downstream_rels and module_rel:
                _populate_olean_symlink_overlay(
                    root / ".lake" / "build" / "lib" / "lean",
                    olean_root,
                    olean_rel,
                )
                olean_out.parent.mkdir(parents=True, exist_ok=True)
                local_cmd = (
                    f"lake env lean --root={shlex.quote(str(src_root))} "
                    f"-o {shlex.quote(str(olean_out))} {shlex.quote(str(mutant_file))}"
                )
            else:
                local_cmd = f"lake env lean {shlex.quote(str(mutant_file))}"

            try:
                proc = subprocess.run(
                    _lean_shell_cmd(local_cmd, root=root),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout_sec,
                )
            except subprocess.TimeoutExpired:
                return 124, "timeout", None, "", []

            if proc.returncode != 0 or not downstream_rels or not module_rel:
                return proc.returncode, proc.stdout, None, "", []

            checked: list[str] = []
            for ds_rel in downstream_rels:
                checked.append(ds_rel)
                # Prepend isolated temp olean_root INSIDE `lake env` so Lean resolves the mutated
                # module's .olean + symlinked sibling .oleans ahead of .lake/build without touching repo.
                ds_cmd = (
                    "lake env sh -c 'LEAN_PATH=\"$1:$LEAN_PATH\" exec lean \"$2\"' _ "
                    f"{shlex.quote(str(olean_root))} {shlex.quote(ds_rel)}"
                )
                try:
                    ds_proc = subprocess.run(
                        _lean_shell_cmd(ds_cmd, root=root),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=timeout_sec,
                    )
                except subprocess.TimeoutExpired:
                    return 0, proc.stdout, ds_rel, "timeout", checked
                if ds_proc.returncode != 0:
                    ds_output = ds_proc.stdout
                    if ds_proc.returncode != 1:
                        ds_output = f"Lean process failure (exit {ds_proc.returncode})\n{ds_output}"
                    return 0, proc.stdout, ds_rel, ds_output, checked
            return 0, proc.stdout, None, "", checked

    # Windows host delegating to WSL temp directory cleanly via stdin.
    if not downstream_rels or not module_rel:
        shell_script = (
            'td=$(mktemp -d /tmp/cnlaw_mut_XXXXXX); '
            'trap "rm -rf \\"$td\\"" EXIT; '
            'cat > "$td/Mutant.lean"; '
            'lake env lean "$td/Mutant.lean"'
        )
        try:
            proc = subprocess.run(
                _lean_shell_cmd(shell_script, root=root),
                input=source_text,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_sec,
            )
        except subprocess.TimeoutExpired:
            return 124, "timeout", None, "", []
        return proc.returncode, proc.stdout, None, "", []

    ds_arg = " ".join(shlex.quote(d) for d in downstream_rels)
    override_stem = Path(olean_rel).with_suffix("").as_posix()
    wsl_script = (
        'set -u; '
        'td=$(mktemp -d /tmp/cnlaw_mut_XXXXXX); '
        'trap "rm -rf \\"$td\\"" EXIT; '
        f'mkdir -p "$(dirname "$td/src/{rel_clean}")" "$td/olean"; '
        f'if [ -d ".lake/build/lib/lean" ]; then cp -rs "$PWD/.lake/build/lib/lean/." "$td/olean/"; fi; '
        f'rm -f "$td/olean/{override_stem}.olean" "$td/olean/{override_stem}.olean."* "$td/olean/{override_stem}.ilean"; '
        f'mkdir -p "$(dirname "$td/olean/{olean_rel}")"; '
        f'cat > "$td/src/{rel_clean}"; '
        f'local_out=$(lake env lean --root="$td/src" -o "$td/olean/{olean_rel}" "$td/src/{rel_clean}" 2>&1); rc=$?; '
        'if [ "$rc" -ne 0 ]; then printf "%s\\n" "$local_out"; exit "$rc"; fi; '
        f'for ds in {ds_arg}; do '
        '  echo "__CNLAW_DS_CHECK__:$ds"; '
        '  ds_out=$(lake env sh -c \'LEAN_PATH="$1:$LEAN_PATH" exec lean "$2"\' _ "$td/olean" "$ds" 2>&1); drc=$?; '
        '  if [ "$drc" -ne 0 ]; then echo "__CNLAW_DS_FAIL__:$ds"; '
        '    if [ "$drc" -ne 1 ]; then echo "Lean process failure (exit $drc)"; fi; '
        '    printf "%s\\n" "$ds_out"; exit 0; fi; '
        'done; exit 0'
    )
    timed_out = False
    try:
        proc = subprocess.run(
            _lean_shell_cmd(wsl_script, root=root),
            input=source_text,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec * (1 + len(downstream_rels)),
        )
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        output = exc.output or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
    else:
        if proc.returncode != 0:
            return proc.returncode, proc.stdout, None, "", []
        output = proc.stdout
    checked = []
    ds_killed: str | None = None
    ds_lines: list[str] = []
    collecting = False
    for line in output.splitlines():
        if line.startswith("__CNLAW_DS_CHECK__:"):
            checked.append(line.split(":", 1)[1])
        elif line.startswith("__CNLAW_DS_FAIL__:"):
            ds_killed = line.split(":", 1)[1]
            collecting = True
        elif collecting:
            ds_lines.append(line)
    if timed_out:
        if checked:
            return 0, "", checked[-1], "timeout", checked
        return 124, "timeout", None, "", []
    return 0, "", ds_killed, "\n".join(ds_lines), checked


def classify_compile_result(
    returncode: int,
    output: str,
    mutant: MutantSpec,
    declarations: list[Declaration],
    line_delta: int = 0,
    killed_downstream_rel: str | None = None,
    downstream_output: str = "",
    downstream_declarations: list[Declaration] | None = None,
    *,
    allow_stdin: bool = True,
) -> tuple[str, str, str, list[str], str]:
    """Classify Lean compile output into (status, kill_stage, reason_category, killed_by_decls, excerpt).

    Standalone callers also compile the mutant via lean --stdin. File-compiling
    callers must disable that source; downstream diagnostics are always file-only.
    """
    if returncode == 124:
        return "INVALID", "none", "timeout", [], "timeout"
    if returncode not in (0, 1):
        return "INVALID", "none", "environment_error", [], _first_error_excerpt(output)

    if returncode == 0:
        if killed_downstream_rel is not None:
            if downstream_output.strip() == "timeout":
                return "INVALID", "none", "downstream_timeout", [], "downstream timeout"
            excerpt = _first_error_excerpt(downstream_output)
            lower = downstream_output.lower()
            if any(marker in lower for marker in _ENVIRONMENT_ERROR_MARKERS):
                return "INVALID", "none", "downstream_environment_error", [], excerpt
            if any(marker in lower for marker in _RESOURCE_LIMIT_MARKERS):
                return "INVALID", "none", "downstream_resource_limit", [], excerpt
            if any(marker in lower for marker in _SYNTAX_INVALID_MARKERS):
                return "INVALID", "none", "downstream_syntax_or_elab_error", [], excerpt
            diagnostics = [m for line in downstream_output.splitlines()
                           if (m := _LEAN_ERROR_RE.match(line.strip()))]
            if not diagnostics or downstream_declarations is None:
                return "INVALID", "none", "downstream_unknown_compile_failure", [], excerpt
            killed_by: list[str] = []
            for diagnostic in diagnostics:
                path = diagnostic.group("file").replace("\\", "/")
                if ("<" in path or ">" in path or
                        (path != killed_downstream_rel and not path.endswith("/" + killed_downstream_rel))):
                    return "INVALID", "none", "downstream_unknown_compile_failure", [], excerpt
                owner = _find_decl_for_line(downstream_declarations, int(diagnostic.group("line")))
                if owner is None or owner.kind not in PROOF_DECL_KINDS:
                    return "INVALID", "none", "downstream_syntax_or_elab_error", [], excerpt
                if owner.name not in killed_by:
                    killed_by.append(owner.name)
            return "KILLED", "downstream", "downstream_proof_rejected", killed_by, excerpt
        return "SURVIVED", "none", "all_theorems_passed", [], ""

    # Parse all structured `<file>:<line>:<col>: error: <msg>` diagnostics.
    errors: list[tuple[int, str]] = []
    stdin_source: bool | None = None
    for raw_line in output.splitlines():
        m = _LEAN_ERROR_RE.match(raw_line.strip())
        if m:
            path = m.group("file").replace("\\", "/")
            is_stdin = path == "<stdin>"
            if is_stdin:
                valid_source = allow_stdin
            else:
                valid_source = "<" not in path and ">" not in path and any(
                    path == rel or path.endswith("/" + rel) for rel in (mutant.module_rel, "Mutant.lean")
                )
            if not valid_source or (stdin_source is not None and stdin_source != is_stdin):
                return "INVALID", "none", "unknown_compile_failure", [], _first_error_excerpt(output)
            stdin_source = is_stdin
            errors.append((int(m.group("line")), m.group("message").strip()))

    excerpt = errors[0][1] if errors else _first_error_excerpt(output)
    lower_all = output.lower()
    if any(marker in lower_all for marker in _ENVIRONMENT_ERROR_MARKERS):
        return "INVALID", "none", "environment_error", [], excerpt
    if any(marker in lower_all for marker in _RESOURCE_LIMIT_MARKERS):
        return "INVALID", "none", "resource_limit", [], excerpt
    if any(marker in lower_all for marker in _SYNTAX_INVALID_MARKERS):
        return "INVALID", "none", "def_elaboration_or_syntax_error", [], excerpt

    if not errors:
        return "INVALID", "none", "unknown_compile_failure", [], excerpt

    mut_decl_start = mutant.decl_start_line
    mut_decl_end = mutant.decl_end_line + line_delta

    # If any error occurs inside the mutated `def` itself, the mutant is not a valid alternative model.
    for err_line, _ in errors:
        if mut_decl_start <= err_line <= mut_decl_end:
            return "INVALID", "none", "def_elaboration_or_syntax_error", [], excerpt

    # Map every remaining error line to its enclosing declaration (adjusting lines after the mutant).
    killed_by: list[str] = []
    non_proof_error = False
    for err_line, _ in errors:
        orig_line = err_line - line_delta if err_line > mut_decl_end else err_line
        owner = _find_decl_for_line(declarations, orig_line)
        if owner is not None and owner.kind in PROOF_DECL_KINDS:
            if owner.name not in killed_by:
                killed_by.append(owner.name)
        else:
            non_proof_error = True

    if killed_by and not non_proof_error:
        return "KILLED", "local", "proof_rejected", killed_by, excerpt
    if killed_by and non_proof_error:
        # Another def failed to elaborate alongside theorems; treat conservatively as INVALID
        # so type-broken mutants never inflate kill rate.
        return "INVALID", "none", "other_def_elaboration_error", killed_by, excerpt
    return "INVALID", "none", "other_def_elaboration_error", [], excerpt


def _find_decl_for_line(declarations: list[Declaration], line: int) -> Declaration | None:
    for decl in declarations:
        if decl.start_line <= line <= decl.end_line:
            return decl
    return None


def _first_error_excerpt(output: str) -> str:
    for raw_line in output.splitlines():
        s = raw_line.strip()
        m = _LEAN_ERROR_RE.match(s)
        if m:
            return m.group("message").strip()[:180]
    for raw_line in output.splitlines():
        s = raw_line.strip()
        if s:
            return s[:180]
    return ""


def _evaluate_one_mutant(
    source: str,
    mutant: MutantSpec,
    declarations: list[Declaration],
    *,
    root: Path,
    timeout_sec: int,
    downstream_rels: list[str],
) -> dict[str, Any]:
    mutated_source = apply_mutant(source, mutant)
    line_delta = mutant.replacement.count("\n") - mutant.original.count("\n")
    t0 = time.perf_counter()
    rc, out, ds_killed_rel, ds_out, ds_checked = _run_isolated_lean_compile(
        mutated_source,
        root=root,
        timeout_sec=timeout_sec,
        module_rel=mutant.module_rel,
        downstream_rels=downstream_rels,
    )
    elapsed_ms = int(round((time.perf_counter() - t0) * 1000))
    ds_path = root / ds_killed_rel if ds_killed_rel is not None else None
    ds_declarations = (
        parse_declarations(ds_path.read_text(encoding="utf-8"))
        if ds_path is not None and ds_path.is_file() else None
    )
    status, kill_stage, reason_cat, killed_by, excerpt = classify_compile_result(
        rc,
        out,
        mutant,
        declarations,
        line_delta=line_delta,
        killed_downstream_rel=ds_killed_rel,
        downstream_output=ds_out,
        downstream_declarations=ds_declarations,
        allow_stdin=False,
    )
    if status == "SURVIVED" and ds_checked != downstream_rels:
        status, reason_cat = "INVALID", "downstream_incomplete"
        excerpt = "Downstream checks did not complete the planned importers"
    return {
        "mutant_id": mutant.mutant_id,
        "fingerprint": mutant.fingerprint,
        "decl_name": mutant.decl_name,
        "line": mutant.line,
        "operator": mutant.operator,
        "sub_operator": mutant.sub_operator,
        "original": _compact_snippet(mutant.original),
        "replacement": _compact_snippet(mutant.replacement),
        "status": status,
        "kill_stage": kill_stage,
        "reason_category": reason_cat,
        "killed_by_declarations": killed_by,
        "killed_by_module": ds_killed_rel if status == "KILLED" and kill_stage == "downstream" else None,
        "downstream_checked": ds_checked,
        "diagnostic_excerpt": excerpt,
        "compile_ms": elapsed_ms,
    }


def _compact_snippet(text: str, limit: int = 120) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 1] + "…"


def _summarize_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    killed = sum(1 for r in records if r["status"] == "KILLED")
    killed_local = sum(1 for r in records if r["status"] == "KILLED" and r["kill_stage"] == "local")
    killed_downstream = sum(1 for r in records if r["status"] == "KILLED" and r["kill_stage"] == "downstream")
    survived = sum(1 for r in records if r["status"] == "SURVIVED")
    invalid = sum(1 for r in records if r["status"] == "INVALID")
    valid_total = killed + survived
    total = len(records)
    kill_rate = round(killed / valid_total, 4) if valid_total > 0 else 0.0
    return {
        "total": total,
        "valid_total": valid_total,
        "killed": killed,
        "killed_local": killed_local,
        "killed_downstream": killed_downstream,
        "survived": survived,
        "invalid": invalid,
        "kill_rate": kill_rate,
    }


def run_module_mutation(
    module_rel: str,
    *,
    root: Path = ROOT,
    id_prefix: str = "M",
    max_mutants: int = 24,
    jobs: int = 4,
    timeout_sec: int = 90,
    check_downstream: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    path = root / module_rel
    raw_bytes = path.read_bytes()
    source = raw_bytes.decode("utf-8")
    mod_sha = hashlib.sha256(raw_bytes).hexdigest()

    declarations, all_candidates = generate_mutants_for_source(source, module_rel, id_prefix=id_prefix)
    selected = select_stratified_mutants(all_candidates, max_mutants, id_prefix=id_prefix)
    mutable_defs = sum(1 for d in declarations if d.kind in MUTABLE_DECL_KINDS and d.body_start_offset is not None)
    proof_decls = sum(1 for d in declarations if d.kind in PROOF_DECL_KINDS)
    downstream_rels = discover_direct_importers(module_rel, root=root) if check_downstream else []
    unchecked_sources = _downstream_unchecked_sources(module_rel, root) if check_downstream else []

    if dry_run:
        return {
            "module_rel": module_rel,
            "module_sha256": mod_sha,
            "mutable_defs_count": mutable_defs,
            "proof_decls_count": proof_decls,
            "candidates_generated": len(all_candidates),
            "downstream_importers": downstream_rels,
            "downstream_unchecked_sources": unchecked_sources,
            "selected_mutants": [dataclasses.asdict(m) for m in selected],
        }

    # Verify the same local module/overlay and the complete downstream plan first.
    t0 = time.perf_counter()
    base_rc, base_out, base_ds, base_ds_out, base_checked = _run_isolated_lean_compile(
        source, root=root, timeout_sec=timeout_sec, module_rel=module_rel, downstream_rels=downstream_rels,
    )
    base_ms = int(round((time.perf_counter() - t0) * 1000))
    if base_rc != 0 or base_ds is not None or base_checked != downstream_rels:
        detail = base_ds_out if base_ds is not None else base_out
        raise RuntimeError(
            f"Unmutated baseline failed for {base_ds or module_rel}:\n"
            f"{detail or 'Incomplete downstream baseline checks'}"
        )

    results_by_id: dict[str, dict[str, Any]] = {}
    if jobs <= 1 or len(selected) <= 1:
        for mutant in selected:
            rec = _evaluate_one_mutant(
                source,
                mutant,
                declarations,
                root=root,
                timeout_sec=timeout_sec,
                downstream_rels=downstream_rels,
            )
            results_by_id[mutant.mutant_id] = rec
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = {
                pool.submit(
                    _evaluate_one_mutant,
                    source,
                    mutant,
                    declarations,
                    root=root,
                    timeout_sec=timeout_sec,
                    downstream_rels=downstream_rels,
                ): mutant.mutant_id
                for mutant in selected
            }
            for fut in concurrent.futures.as_completed(futs):
                rec = fut.result()
                results_by_id[rec["mutant_id"]] = rec

    ordered_results = [results_by_id[m.mutant_id] for m in selected]
    return {
        "module_rel": module_rel,
        "module_sha256": mod_sha,
        "baseline_ok": True,
        "baseline_compile_ms": base_ms,
        "baseline_downstream_checked": base_checked,
        "mutable_defs_count": mutable_defs,
        "proof_decls_count": proof_decls,
        "candidates_generated": len(all_candidates),
        "downstream_importers": downstream_rels,
        "downstream_unchecked_sources": unchecked_sources,
        "summary": _summarize_records(ordered_results),
        "mutants": ordered_results,
    }


def run_benchmark(
    *,
    root: Path = ROOT,
    max_mutants_per_module: int = 24,
    jobs: int = 4,
    timeout_sec: int = 90,
    check_downstream: bool = True,
) -> dict[str, Any]:
    lean_version = get_lean_version(root=root)
    git_head = get_git_head(root=root)

    module_entries: list[dict[str, Any]] = []
    all_records: list[dict[str, Any]] = []
    total_candidates = 0

    for spec in BENCHMARK_MODULES:
        print(
            f"[benchmark] {spec.dept_code} {spec.dept_zh} ({spec.module_rel}) ...",
            flush=True,
        )
        res = run_module_mutation(
            spec.module_rel,
            root=root,
            id_prefix=spec.dept_slug,
            max_mutants=max_mutants_per_module,
            jobs=jobs,
            timeout_sec=timeout_sec,
            check_downstream=check_downstream,
        )
        entry = {
            "dept_code": spec.dept_code,
            "dept_slug": spec.dept_slug,
            "dept_zh": spec.dept_zh,
            "dept_en": spec.dept_en,
            "statute_zh": spec.statute_zh,
            "statute_en": spec.statute_en,
            **res,
        }
        module_entries.append(entry)
        all_records.extend(res["mutants"])
        total_candidates += res["candidates_generated"]
        s = res["summary"]
        print(
            f"  -> killed={s['killed']}/{s['valid_total']} "
            f"(local={s['killed_local']}, downstream={s['killed_downstream']}, "
            f"survived={s['survived']}, invalid={s['invalid']}, "
            f"kill_rate={s['kill_rate'] * 100:.1f}%)",
            flush=True,
        )

    overall = _summarize_records(all_records)
    by_operator: dict[str, dict[str, Any]] = {}
    for op in OPERATOR_ORDER:
        op_recs = [r for r in all_records if r["operator"] == op]
        by_operator[op] = _summarize_records(op_recs)

    return {
        "schema_version": SCHEMA_VERSION,
        "lean_version": lean_version,
        "git_head": git_head,
        "selection_policy": {
            "strategy": "stratified_deterministic",
            "max_mutants_per_module": max_mutants_per_module,
            "check_downstream": check_downstream,
        },
        "summary": {
            "departments_covered": len(module_entries),
            "modules_benchmarked": len(module_entries),
            "candidates_generated": total_candidates,
            **overall,
            "by_operator": by_operator,
        },
        "modules": module_entries,
    }


def _recommend_for_survivor(module_rel: str, mutant: dict[str, Any]) -> str:
    op = mutant["operator"]
    sub = mutant["sub_operator"]
    decl = mutant["decl_name"]
    if op == "comparison_flip":
        return (
            f"为 `{decl}` 补充紧贴临界点两侧的独立具体边界锚定理（`decide` 精确等式或临界点双向不等式），"
            f"显式锁定 `{mutant['original']}` 而非 `{mutant['replacement']}` 的法条边界。"
        )
    if op == "threshold_perturb":
        if sub == "pct_shift":
            return (
                f"为 `{decl}` 补充非零输入下的精确比例/费率计算锚定理（避免仅验证 0 或封顶区），"
                f"锁定法定系数 `{mutant['original']}`。"
            )
        return (
            f"为 `{decl}` 补充直接命中阈值 `{mutant['original']}` 及相邻整数点的具体边界见证定理，"
            f"防止常量偏移后定理仍空洞或绕过该分支通过。"
        )
    if op == "guard_branch_swap":
        if sub in ("and_to_or", "or_to_and", "prop_and_to_or", "prop_or_to_and"):
            return (
                f"为 `{decl}` 补充单变量对照测试定理（仅翻转单个合取/析取条件、保持其余条件不变），"
                f"独立区分 `{mutant['original']}` 与 `{mutant['replacement']}` 的真值表行为。"
            )
        return (
            f"为 `{decl}` 补充 `then` 与 `else` 两条分支的非退化具体输出定理，确保条件翻转必然导致证明失败。"
        )
    if sub == "some_to_none":
        return (
            f"为 `{decl}` 补充有效输入返回 `some _` 的存在性/精确值定理，防止 `Option` 分支静默退化为 `none`。"
        )
    if sub == "or_pattern_drop":
        return (
            f"为 `{decl}` 的枚举清单补充逐项主体/类型覆盖定理（对每一项法定枚举值分别锚定输出），"
            f"防止删除单个法定主体或文书类型后无人察觉。"
        )
    return (
        f"为 `{decl}` 的各个 `match` 分支补充独立输出锚定理，避免分支塌缩至默认返回值后仍通过编译。"
    )


def _escape_md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_benchmark_report(payload: dict[str, Any]) -> str:
    """Deterministically render `reports/semantic_mutation_benchmark.md` from `benchmark.json`."""
    summary = payload["summary"]
    modules = payload["modules"]
    policy = payload["selection_policy"]
    by_op = summary["by_operator"]

    valid_total = summary["valid_total"]
    killed = summary["killed"]
    killed_local = summary["killed_local"]
    killed_downstream = summary["killed_downstream"]
    survived = summary["survived"]
    invalid = summary["invalid"]
    total = summary["total"]
    kill_pct = summary["kill_rate"] * 100.0

    lines: list[str] = [
        "# Lean 4 法律语义证明变异测试基准报告（8 大法律部门实测）",
        "",
        "> 本报告由 [`scripts/semantic_mutation_check.py`](../scripts/semantic_mutation_check.py) "
        "基于真实 [`results/semantic_mutation/benchmark.json`](../results/semantic_mutation/benchmark.json) "
        "确定性渲染，直接回应社区 [Discussion #1739](https://github.com/lean-cn-law/lean-cn-law/discussions/1739)"
        "（`@zaenzhang`）：**「法律语义模型发生实质变化后，现有 Lean 证明能否发现？」**",
        "",
        "## 一、核心结论总览",
        "",
        f"- **实测工具链**：`{payload['lean_version']}`（基准提交 `{payload['git_head']}`）",
        f"- **覆盖范围**：中国现行法律体系全部 **{summary['departments_covered']} 大法律部门**（{summary['modules_benchmarked']} 个代表性旗舰模块）",
        f"- **抽样与隔离策略**：确定性分层轮询抽样（每模块上限 `{policy['max_mutants_per_module']}` 个，从 {summary['candidates_generated']} 个候选中确定性选取 {total} 个单点模型变异）；"
        f"全过程仅在独立临时目录编译，零仓库原地修改；下游依赖复编检验：`{'开启' if policy['check_downstream'] else '关闭'}`。",
        f"- **总体变异击杀率（Kill Rate）**：**`{killed} / {valid_total}`（`{kill_pct:.1f}%`）**",
        f"  - `KILLED`：**{killed}**（本模块定理击杀 **{killed_local}** + 下游模块定理击杀 **{killed_downstream}**）",
        f"  - `SURVIVED`（弱证明覆盖预警）：**{survived}**",
        f"  - `INVALID`（模型自身语法/类型/终止性失败，已从有效分母剔除以免虚增击杀率）：**{invalid}**",
        "",
        "## 二、8 大法律部门分部门击杀率明细",
        "",
        "| 编号 | 法律部门 | 旗舰模块 | 候选数 | 实测有效变异 | KILLED（本模块 / 下游） | SURVIVED | INVALID | 击杀率 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]

    for mod in modules:
        ms = mod["summary"]
        mod_rel = mod["module_rel"]
        mod_short = mod_rel.split("/")[-1]
        pct = ms["kill_rate"] * 100.0
        lines.append(
            f"| {mod['dept_code']} | {mod['dept_zh']} | "
            f"[`{mod_short}`](../{mod_rel}) | "
            f"{mod['candidates_generated']} | {ms['valid_total']} | "
            f"**{ms['killed']}** ({ms['killed_local']} / {ms['killed_downstream']}) | "
            f"{ms['survived']} | {ms['invalid']} | **{pct:.1f}%** |"
        )

    lines.extend(
        [
            f"| — | **合计（8 部门）** | **{summary['modules_benchmarked']} 个旗舰模块** | "
            f"**{summary['candidates_generated']}** | **{valid_total}** | "
            f"**{killed}** ({killed_local} / {killed_downstream}) | "
            f"**{survived}** | **{invalid}** | **{kill_pct:.1f}%** |",
            "",
            "## 三、按四类法律语义变异算子统计",
            "",
            "| 变异算子家族 | 算子说明 | 有效变异数 | KILLED | SURVIVED | INVALID | 击杀率 |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )

    for op in OPERATOR_ORDER:
        os_stat = by_op[op]
        zh_label, _ = OPERATOR_LABELS[op]
        op_pct = os_stat["kill_rate"] * 100.0
        lines.append(
            f"| `{op}` | {zh_label} | {os_stat['valid_total']} | "
            f"**{os_stat['killed']}** | {os_stat['survived']} | {os_stat['invalid']} | **{op_pct:.1f}%** |"
        )

    # Collect all surviving mutants with actionable recommendations.
    survivors: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for mod in modules:
        for mut in mod["mutants"]:
            if mut["status"] == "SURVIVED":
                survivors.append((mod, mut))

    lines.extend(
        [
            "",
            f"## 四、幸存变异清单与针对性加固建议（共 {len(survivors)} 项）",
            "",
        ]
    )

    if not survivors:
        lines.append("本次 8 部门实测的所有有效变异均已被现有 Lean 4 定理成功拦截（零幸存）。")
    else:
        lines.extend(
            [
                "以下有效变异在修改法定模型定义后，原模块及已检查的直接下游模块中的全部 Lean 定理仍编译通过。"
                "需要注意：**幸存变异不代表上游现行法模型写错，而是精确暴露出「哪一处法律边界/条件尚未被独立锚定理锁死」**。",
                "",
                "| 编号 | 部门与模块 | 定义函数（行号） | 算子 | 语义变动 | 下游检查 | 建议补充的证明加固措施 |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        for mod, mut in survivors:
            mod_rel = mod["module_rel"]
            mod_short = mod_rel.split("/")[-1]
            orig_cell = _escape_md_cell(mut["original"])
            repl_cell = _escape_md_cell(mut["replacement"])
            diff_str = f"`{orig_cell}` → `(省略)`" if not repl_cell else f"`{orig_cell}` → `{repl_cell}`"
            ds_list = mut.get("downstream_checked") or []
            ds_note = f"{len(ds_list)} 个下游均通过" if ds_list else "无直接下游"
            rec = _recommend_for_survivor(mod_rel, mut)
            lines.append(
                f"| `{mut['mutant_id']}` | {mod['dept_zh']} · [`{mod_short}`](../{mod_rel}#L{mut['line']}) | "
                f"`{mut['decl_name']}` (L{mut['line']}) | `{mut['operator']}` / `{mut['sub_operator']}` | "
                f"{diff_str} | {ds_note} | {_escape_md_cell(rec)} |"
            )

    # Downstream kills callout if any.
    ds_kills = [
        (mod, mut)
        for mod in modules
        for mut in mod["mutants"]
        if mut["status"] == "KILLED" and mut["kill_stage"] == "downstream"
    ]
    if ds_kills:
        lines.extend(
            [
                "",
                f"### 跨模块下游拦截记录（{len(ds_kills)} 项）",
                "",
                "以下变异在本模块内幸存，但在临时 `.olean` 隔离复编直接下游模块时被下游定理成功拦截：",
                "",
            ]
        )
        for mod, mut in ds_kills:
            lines.append(
                f"- `{mut['mutant_id']}` (`{mod['module_rel']}:{mut['line']}` `{mut['decl_name']}`: "
                f"`{mut['original']}` → `{mut['replacement']}`) → 被下游模块 `{mut['killed_by_module']}` 拦截"
            )

    lines.extend(
        [
            "",
            "## 五、分类纪律与复现命令",
            "",
            "1. **只变模型、不动定理**：词法与作用域隔离确保仅对顶层 `def` / `abbrev` 的定义体（`:=` 或首条模式匹配 `|` 之后）施加单点变异，绝不改动 `theorem` / `lemma` / `example` 声明、类型签名、注释或字符串。",
            "2. **严格剔除 `INVALID`**：若变异导致被修改的 `def` 自身语法错误、类型失配或递归终止失败，一律归入 `INVALID` 并移出有效分母 `valid_total = KILLED + SURVIVED`，杜绝用无效编译错误虚增击杀率。",
            "3. **零污染临时编译**：所有变异文件与下游 `.olean` 仅写入系统临时目录，仓库源码与 `.lake/build` 零改动。",
            "4. **离线同步核验与单文件试跑**：",
            "",
            "```sh",
            "# 离线逐字节核验 benchmark.json 与本报告一致",
            "python3 scripts/semantic_mutation_check.py --check",
            "",
            "# 对任意单个 Lean 语义模块执行干跑预览或真实变异测试",
            "python3 scripts/semantic_mutation_check.py --file CnLaw/Semantics/Social/LaborContract/Basic.lean --dry-run",
            "python3 scripts/semantic_mutation_check.py --file CnLaw/Semantics/Social/LaborContract/Basic.lean --check-downstream",
            "",
            "# 重跑完整 8 部门实测基准并刷新产物",
            "python3 scripts/semantic_mutation_check.py --benchmark --max-mutants-per-module 24 --jobs 4 --check-downstream --write",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def _check_utf8_lf_trailing_newline(path: Path, label: str) -> tuple[str | None, list[str]]:
    errors: list[str] = []
    if not path.exists():
        return None, [f"Missing required artifact: {label}"]
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"{label} must be UTF-8 (no BOM)")
    if b"\r\n" in raw or b"\r" in raw:
        errors.append(f"{label} must use LF line endings")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, [f"Invalid UTF-8 in {label}"]
    if not text.endswith("\n"):
        errors.append(f"{label} must end with trailing newline")
    return text, errors


def _validate_summary_block(block: Any, label: str, errors: list[str]) -> None:
    if not isinstance(block, dict):
        errors.append(f"{label} must be an object")
        return
    int_fields = ("total", "valid_total", "killed", "killed_local", "killed_downstream", "survived", "invalid")
    for field in int_fields:
        val = block.get(field)
        if not isinstance(val, int) or isinstance(val, bool) or val < 0:
            errors.append(f"{label}.{field} must be a non-negative integer")
    kr = block.get("kill_rate")
    if not isinstance(kr, (int, float)) or isinstance(kr, bool) or not (0.0 <= float(kr) <= 1.0):
        errors.append(f"{label}.kill_rate must be a number in [0, 1]")
    if errors:
        return
    if block["valid_total"] != block["killed"] + block["survived"]:
        errors.append(f"{label}.valid_total must equal killed + survived")
    if block["total"] != block["valid_total"] + block["invalid"]:
        errors.append(f"{label}.total must equal valid_total + invalid")
    if block["killed"] != block["killed_local"] + block["killed_downstream"]:
        errors.append(f"{label}.killed must equal killed_local + killed_downstream")
    expected_kr = round(block["killed"] / block["valid_total"], 4) if block["valid_total"] > 0 else 0.0
    if abs(float(kr) - expected_kr) > 1e-9:
        errors.append(f"{label}.kill_rate ({kr}) does not match expected {expected_kr}")


def _validate_evidence_list(value: Any, label: str, errors: list[str]) -> bool:
    if not isinstance(value, list) or any(not isinstance(v, str) or not v.strip() for v in value):
        errors.append(f"{label} must be a list of non-empty strings")
        return False
    if len(value) != len(set(value)):
        errors.append(f"{label} must not contain duplicates")
        return False
    return True


def _validate_mutant_evidence(
    mut: dict[str, Any], plan: list[str], label: str, errors: list[str],
) -> None:
    """Check the recorded execution trace, not today's possibly expanded import graph."""
    declarations = mut.get("killed_by_declarations")
    checked = mut.get("downstream_checked")
    valid_declarations = _validate_evidence_list(declarations, f"{label}.killed_by_declarations", errors)
    valid_checked = _validate_evidence_list(checked, f"{label}.downstream_checked", errors)
    if not valid_declarations or not valid_checked:
        return
    status, stage, reason = mut.get("status"), mut.get("kill_stage"), mut.get("reason_category")
    killed_module = mut.get("killed_by_module")
    if checked != plan[:len(checked)]:
        errors.append(f"{label}.downstream_checked must be an ordered prefix of downstream_importers")
    if status != "KILLED" and stage != "none":
        errors.append(f"{label}.kill_stage must be none for {status}")
    if (status, stage) != ("KILLED", "downstream") and killed_module is not None:
        errors.append(f"{label}.killed_by_module must be null outside a downstream kill")

    if status == "KILLED":
        if stage == "local":
            if reason != "proof_rejected" or not declarations or checked:
                errors.append(f"{label}: local KILLED requires proof_rejected, declarations and no downstream checks")
        elif stage == "downstream":
            # Older v1 records did not retain downstream declaration names.
            if reason != "downstream_proof_rejected" or not checked or killed_module != checked[-1]:
                errors.append(f"{label}: downstream KILLED requires proof rejection in the last checked module")
        else:
            errors.append(f"{label}: KILLED requires local or downstream kill_stage")
    elif status == "SURVIVED":
        if reason != "all_theorems_passed" or declarations:
            errors.append(f"{label}: SURVIVED requires all_theorems_passed and no killing declarations")
        if checked != plan:
            errors.append(f"{label}: SURVIVED requires the complete downstream_importers plan")
    elif status == "INVALID":
        if not isinstance(reason, str) or reason not in LOCAL_INVALID_REASONS | DOWNSTREAM_INVALID_REASONS:
            errors.append(f"{label}.reason_category is not an INVALID reason")
        elif reason in LOCAL_INVALID_REASONS and checked:
            errors.append(f"{label}: local INVALID cannot have downstream checks")
        elif reason == "downstream_incomplete":
            if len(checked) >= len(plan):
                errors.append(f"{label}: downstream_incomplete requires an unfinished plan")
        elif reason in DOWNSTREAM_INVALID_REASONS and not checked:
            errors.append(f"{label}: downstream INVALID requires an attempted downstream check")
        # Existing local mixed def/proof failures retain partial declaration evidence,
        # but are excluded from the valid denominator and never assigned a kill stage.
        if declarations and reason != "other_def_elaboration_error":
            errors.append(f"{label}: INVALID reason does not support killing declarations")


def validate_benchmark_payload(payload: Any) -> list[str]:
    """Validate schema, invariants, and 8-department completeness of `benchmark.json`."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["benchmark.json must contain a JSON object"]

    if payload.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"benchmark.json schema_version must be {SCHEMA_VERSION!r}")
    for key in ("lean_version", "git_head"):
        if not isinstance(payload.get(key), str) or not payload[key].strip():
            errors.append(f"benchmark.json missing non-empty string field '{key}'")

    policy = payload.get("selection_policy")
    if not isinstance(policy, dict):
        errors.append("benchmark.json missing object field 'selection_policy'")
    else:
        if not isinstance(policy.get("strategy"), str) or not policy["strategy"]:
            errors.append("selection_policy.strategy must be a non-empty string")
        if not isinstance(policy.get("max_mutants_per_module"), int) or isinstance(policy.get("max_mutants_per_module"), bool):
            errors.append("selection_policy.max_mutants_per_module must be an integer")
        if not isinstance(policy.get("check_downstream"), bool):
            errors.append("selection_policy.check_downstream must be a boolean")

    summary = payload.get("summary")
    modules = payload.get("modules")
    if not isinstance(summary, dict):
        errors.append("benchmark.json missing object field 'summary'")
    if not isinstance(modules, list) or not modules:
        errors.append("benchmark.json missing non-empty array 'modules'")
    if errors:
        return errors

    _validate_summary_block(summary, "summary", errors)
    for k in ("departments_covered", "modules_benchmarked", "candidates_generated"):
        v = summary.get(k)
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            errors.append(f"summary.{k} must be a non-negative integer")

    by_op = summary.get("by_operator")
    if not isinstance(by_op, dict):
        errors.append("summary.by_operator must be an object")
    else:
        for op in OPERATOR_ORDER:
            if op not in by_op:
                errors.append(f"summary.by_operator missing operator '{op}'")
            else:
                _validate_summary_block(by_op[op], f"summary.by_operator.{op}", errors)

    seen_depts: set[str] = set()
    seen_ids: set[str] = set()
    all_mutants: list[dict[str, Any]] = []
    total_candidates = 0

    for idx, mod in enumerate(modules):
        label = f"modules[{idx}]"
        if not isinstance(mod, dict):
            errors.append(f"{label} must be an object")
            continue
        for str_key in ("dept_code", "dept_slug", "dept_zh", "dept_en", "module_rel", "statute_zh", "statute_en", "module_sha256"):
            if not isinstance(mod.get(str_key), str) or not mod[str_key]:
                errors.append(f"{label}.{str_key} must be a non-empty string")
        if isinstance(mod.get("dept_slug"), str):
            if mod["dept_slug"] in seen_depts:
                errors.append(f"Duplicate department slug in modules: {mod['dept_slug']}")
            seen_depts.add(mod["dept_slug"])
        if not isinstance(mod.get("baseline_ok"), bool) or not mod["baseline_ok"]:
            errors.append(f"{label}.baseline_ok must be true")
        for int_key in ("baseline_compile_ms", "mutable_defs_count", "proof_decls_count", "candidates_generated"):
            v = mod.get(int_key)
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                errors.append(f"{label}.{int_key} must be a non-negative integer")
        if isinstance(mod.get("candidates_generated"), int):
            total_candidates += mod["candidates_generated"]
        plan = mod.get("downstream_importers")
        plan_valid = _validate_evidence_list(plan, f"{label}.downstream_importers", errors)
        if plan_valid:
            if not policy["check_downstream"] and plan:
                errors.append(f"{label}.downstream_importers must be empty when check_downstream is false")
            # This evidence is recorded by new runs; do not invent it for historical v1 data.
            if "baseline_downstream_checked" in mod and mod["baseline_downstream_checked"] != plan:
                errors.append(f"{label}.baseline_downstream_checked must match downstream_importers")

        ms = mod.get("summary")
        _validate_summary_block(ms, f"{label}.summary", errors)
        muts = mod.get("mutants")
        if not isinstance(muts, list):
            errors.append(f"{label}.mutants must be a list")
            continue

        for m_idx, mut in enumerate(muts):
            ml = f"{label}.mutants[{m_idx}]"
            if not isinstance(mut, dict):
                errors.append(f"{ml} must be an object")
                continue
            mid = mut.get("mutant_id")
            if not isinstance(mid, str) or not mid:
                errors.append(f"{ml}.mutant_id must be a non-empty string")
            elif mid in seen_ids:
                errors.append(f"Duplicate mutant_id: {mid}")
            else:
                seen_ids.add(mid)
            if mut.get("operator") not in OPERATOR_ORDER:
                errors.append(f"{ml}.operator invalid: {mut.get('operator')!r}")
            if not isinstance(mut.get("status"), str) or mut["status"] not in VALID_STATUSES:
                errors.append(f"{ml}.status invalid: {mut.get('status')!r}")
            if not isinstance(mut.get("kill_stage"), str) or mut["kill_stage"] not in VALID_KILL_STAGES:
                errors.append(f"{ml}.kill_stage invalid: {mut.get('kill_stage')!r}")
            for req in ("fingerprint", "decl_name", "sub_operator", "original", "replacement", "reason_category"):
                if not isinstance(mut.get(req), str):
                    errors.append(f"{ml}.{req} must be a string")
            if not isinstance(mut.get("line"), int) or isinstance(mut.get("line"), bool) or mut["line"] <= 0:
                errors.append(f"{ml}.line must be a positive integer")
            if plan_valid:
                _validate_mutant_evidence(mut, plan, ml, errors)
                if (
                    "baseline_downstream_checked" in mod
                    and (mut.get("status"), mut.get("kill_stage")) == ("KILLED", "downstream")
                    and not mut.get("killed_by_declarations")
                ):
                    errors.append(
                        f"{ml}.killed_by_declarations must be non-empty when baseline_downstream_checked is recorded"
                    )

        if isinstance(ms, dict) and not errors:
            recomputed = _summarize_records(muts)
            if recomputed != ms:
                errors.append(f"{label}.summary does not match its mutants list")
        all_mutants.extend(m for m in muts if isinstance(m, dict))

    if errors:
        return errors

    expected_depts = {spec.dept_slug for spec in BENCHMARK_MODULES}
    if seen_depts != expected_depts:
        missing = sorted(expected_depts - seen_depts)
        extra = sorted(seen_depts - expected_depts)
        errors.append(f"Department coverage mismatch (missing={missing}, extra={extra})")
    if summary["departments_covered"] != len(seen_depts) or summary["modules_benchmarked"] != len(modules):
        errors.append("summary department/module counts do not match modules list")
    if summary["candidates_generated"] != total_candidates:
        errors.append("summary.candidates_generated does not match sum of module candidates_generated")

    recomputed_all = _summarize_records(all_mutants)
    for k, v in recomputed_all.items():
        if summary[k] != v:
            errors.append(f"summary.{k} ({summary[k]}) does not match aggregate ({v})")

    for op in OPERATOR_ORDER:
        recomputed_op = _summarize_records([m for m in all_mutants if m["operator"] == op])
        if by_op[op] != recomputed_op:
            errors.append(f"summary.by_operator.{op} does not match aggregate mutants")

    return errors


def check_committed_outputs(
    json_path: Path | None = None,
    report_path: Path | None = None,
) -> list[str]:
    """Offline byte-exact check of `benchmark.json` and `reports/semantic_mutation_benchmark.md`."""
    json_file = OUT_JSON if json_path is None else json_path
    report_file = OUT_REPORT if report_path is None else report_path

    json_text, json_errs = _check_utf8_lf_trailing_newline(json_file, json_file.name)
    if json_errs or json_text is None:
        return json_errs

    try:
        payload = json.loads(json_text)
    except json.JSONDecodeError as exc:
        return [f"Invalid {json_file.name}: {exc}"]

    schema_errs = validate_benchmark_payload(payload)
    if schema_errs:
        return schema_errs

    report_text, report_errs = _check_utf8_lf_trailing_newline(report_file, report_file.name)
    if report_errs or report_text is None:
        return report_errs

    expected_report = render_benchmark_report(payload)
    if report_text != expected_report:
        return [f"{report_file.name} is out of sync with {json_file.name}"]

    return []


def write_benchmark_outputs(
    payload: dict[str, Any],
    *,
    json_path: Path | None = None,
    report_path: Path | None = None,
) -> None:
    json_file = OUT_JSON if json_path is None else json_path
    report_file = OUT_REPORT if report_path is None else report_path
    json_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.parent.mkdir(parents=True, exist_ok=True)
    json_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    report_file.write_text(
        render_benchmark_report(payload),
        encoding="utf-8",
        newline="\n",
    )


def _display_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic Lean 4 semantic proof mutation-testing framework & 8-department benchmark."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check",
        action="store_true",
        help="Offline verification: validate benchmark.json schema & byte-exact sync with reports/semantic_mutation_benchmark.md.",
    )
    mode.add_argument(
        "--file",
        type=str,
        help="Run semantic mutation testing on a single Lean module (repo-relative path).",
    )
    mode.add_argument(
        "--benchmark",
        action="store_true",
        help="Run real Lean 4.36.0 mutation benchmark across all 8 flagship department modules.",
    )
    parser.add_argument(
        "--max-mutants-per-module",
        type=int,
        default=24,
        help="Stratified deterministic cap per module (0 = exhaustive). Default: 24.",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=4,
        help="Parallel isolated Lean worker threads. Default: 4.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=90,
        help="Per-mutant Lean compile timeout in seconds. Default: 90.",
    )
    parser.add_argument(
        "--check-downstream",
        action="store_true",
        help="Precheck direct consumers, then recompile against isolated mutant .olean. Includes CnLaw, "
             "CnLawNormVerify and scripts/judgments; compilation only, without executing witness main.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="With --file: list deterministic generated mutants without invoking Lean.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="With --benchmark: write results/semantic_mutation/benchmark.json and reports/semantic_mutation_benchmark.md.",
    )
    parser.add_argument(
        "--json-out",
        type=str,
        default=None,
        help="Optional path to write JSON output for --file or --benchmark.",
    )
    args = parser.parse_args(argv)

    if args.check:
        errors = check_committed_outputs()
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        print(
            f"Verified {_display_path(OUT_JSON)} and "
            f"{_display_path(OUT_REPORT)} are valid and byte-for-byte in sync."
        )
        return 0

    if args.file:
        rel = Path(args.file).as_posix()
        res = run_module_mutation(
            rel,
            root=ROOT,
            max_mutants=args.max_mutants_per_module,
            jobs=args.jobs,
            timeout_sec=args.timeout,
            check_downstream=args.check_downstream,
            dry_run=args.dry_run,
        )
        if args.json_out:
            out_p = Path(args.json_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        if args.check_downstream:
            print(f"Direct downstream plan ({len(res['downstream_importers'])}; compile only, no witness main execution):")
            for ds_rel in res["downstream_importers"]:
                print(f"  {ds_rel}")
            for rel_source in res["downstream_unchecked_sources"]:
                print(f"  Not compiled independently: {rel_source} (generator input; check generated NormVerify entries)")
        if args.dry_run:
            print(
                f"{rel}: {res['mutable_defs_count']} mutable defs, {res['proof_decls_count']} proof decls, "
                f"{res['candidates_generated']} candidates ({len(res['selected_mutants'])} selected)"
            )
            for m in res["selected_mutants"]:
                print(
                    f"  {m['mutant_id']} L{m['line']} {m['decl_name']} "
                    f"[{m['operator']}/{m['sub_operator']}]: {m['original']!r} -> {m['replacement']!r}"
                )
        else:
            s = res["summary"]
            print(
                f"{rel}: killed={s['killed']}/{s['valid_total']} ({s['kill_rate'] * 100:.1f}%), "
                f"local={s['killed_local']}, downstream={s['killed_downstream']}, "
                f"survived={s['survived']}, invalid={s['invalid']}"
            )
        return 0

    payload = run_benchmark(
        root=ROOT,
        max_mutants_per_module=args.max_mutants_per_module,
        jobs=args.jobs,
        timeout_sec=args.timeout,
        check_downstream=args.check_downstream,
    )
    if args.write:
        write_benchmark_outputs(payload)
        print(f"Wrote {_display_path(OUT_JSON)} and {_display_path(OUT_REPORT)}.")
    elif args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    else:
        s = payload["summary"]
        print(
            f"8-department summary: killed={s['killed']}/{s['valid_total']} "
            f"({s['kill_rate'] * 100:.1f}%), survived={s['survived']}, invalid={s['invalid']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
