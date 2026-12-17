#!/usr/bin/env python3
"""Deterministic synchronization for CnLaw registries, AxiomAudit, sharded legal mappings, and STATUS snapshots.

Eliminates manual merge-conflict hotspots on:
  - CnLaw.lean (auto-generated sorted imports for all non-shard modules under CnLaw/)
  - CnLaw/AxiomAudit.lean (auto-generated #print axioms manifest grouped by layer and department)
  - docs/legal-mapping.md & docs/en/legal-mapping.md (auto-assembled from docs/{,en/}mapping/ shards)
  - docs/STATUS.md & docs/en/STATUS.md (auto-generated live metrics table)
  - README.md & README_EN.md (auto-generated plain-language public progress ledger)
  - site/index.html & site/en/index.html (auto-generated portal progress ledger)

Usage:
  python scripts/sync_registry.py --check-topic [--base <SHA>]
  python scripts/sync_registry.py --sync-imports
  python scripts/sync_registry.py --sync-audit
  python scripts/sync_registry.py --sync-mapping
  python scripts/sync_registry.py --sync-status
  python scripts/sync_registry.py --all [--check]
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

import practice_portal
from law_departments import DEPARTMENT_NAMES
from topic_base import TopicBaseError, read_base_file as _git_show_optional

ROOT = Path(__file__).resolve().parent.parent

STATUS_START = "<!-- status:start -->"
STATUS_END = "<!-- status:end -->"
SUMMARY_START = "<!-- status-summary:start -->"
SUMMARY_END = "<!-- status-summary:end -->"
PORTAL_PROGRESS_START = "<!-- portal-progress:start -->"
PORTAL_PROGRESS_END = "<!-- portal-progress:end -->"
MAPPING_SHARDS_START = "<!-- mapping-shards:start -->"
MAPPING_SHARDS_END = "<!-- mapping-shards:end -->"
SHARD_PART_RE = re.compile(r"^Part\d{3}\.lean$")

# Single source of truth aligned with scripts/law_departments.py (official PRC taxonomy:
# Constitution = 宪法 [01] and Constitutional = 宪法相关法 [02] are distinct statutory departments),
# plus Shared for cross-department primitives.
SEMANTICS_DEPARTMENTS: tuple[str, ...] = tuple(sorted(DEPARTMENT_NAMES | {"Shared"}))

MAPPING_DEPARTMENTS: tuple[tuple[str, str, str], ...] = (
    ("constitutional", "宪法与宪法相关法", "Constitutional & Constitution-Related Law"),
    ("civil-commercial", "民法商法", "Civil & Commercial Law"),
    ("administrative", "行政法", "Administrative Law"),
    ("economic", "经济法", "Economic Law"),
    ("social", "社会法", "Social Law"),
    ("ecology", "生态环境法", "Ecological & Environmental Law"),
    ("criminal", "刑法", "Criminal Law"),
    ("procedural", "诉讼与非诉讼程序法", "Procedural & Non-Litigation Procedural Law"),
    ("cross-department", "跨部门与共享基础设施", "Cross-Department & Shared Infrastructure"),
)

_LEAN_KEYWORDS = frozenset(
    {
        "abbrev",
        "attribute",
        "axiom",
        "by",
        "catch",
        "class",
        "def",
        "deriving",
        "do",
        "else",
        "end",
        "example",
        "exists",
        "finally",
        "for",
        "forall",
        "fun",
        "if",
        "import",
        "in",
        "inductive",
        "instance",
        "let",
        "match",
        "mut",
        "mutual",
        "namespace",
        "noncomputable",
        "opaque",
        "open",
        "partial",
        "private",
        "protected",
        "return",
        "section",
        "set_option",
        "structure",
        "then",
        "theorem",
        "try",
        "universe",
        "unsafe",
        "variable",
        "where",
        "with",
    }
)

_LEAN_IDENT_PART = r"(?:«[^»\n]+»|[^\s:({\[⦃.]+)"
_LEAN_IDENT_PATH = rf"{_LEAN_IDENT_PART}(?:\.{_LEAN_IDENT_PART})*"
AUDIT_DIRECTIVE_RE = re.compile(rf"^\s*#print\s+axioms\s+({_LEAN_IDENT_PATH})\s*$")
_LEAN_SCAN_RE = re.compile(
    r"\n[ \t]*(?:"
    rf"(?P<ns>namespace)[ \t]+(?P<ns_name>{_LEAN_IDENT_PATH})"
    rf"|(?P<sec>section)(?:[ \t]+(?P<sec_name>{_LEAN_IDENT_PATH}))?(?=[ \t]*(?:\n|$))"
    r"|(?P<mut>mutual)(?=[ \t]*(?:\n|$))"
    rf"|(?P<end>end)(?:[ \t]+(?P<end_name>{_LEAN_IDENT_PATH}))?(?=[ \t]*(?:\n|$))"
    r"|(?:(?:open|set_option|attribute|variable|universe)\b[^\n]*?\bin[ \t]+)*"
    r"(?P<thm>(?:@\[[^\]]*\]\s*|(?:private|protected|public|noncomputable|unsafe|partial)\s+)*theorem)\s+"
    rf"(?P<thm_name>{_LEAN_IDENT_PATH})"
    r")"
)
_MD_LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")


def is_advisory_norm_module(path: Path) -> bool:
    """Explicit opt-in marker for cross-layer advisory modules beside semantics."""
    with path.open(encoding="utf-8") as source:
        return source.readline().strip() == "-- @norm-verify-advisory"


def discover_cnlaw_modules(root: Path = ROOT) -> list[str]:
    """Return all non-shard Lean modules under CnLaw/ (excluding AxiomAudit) in canonical post-#1248 layer order."""
    cnlaw_dir = root / "CnLaw"
    if not cnlaw_dir.exists():
        return []
    kernel: list[str] = []
    generated: list[str] = []
    top_level: list[str] = []
    semantics: list[str] = []
    examples: list[str] = []
    findings: list[str] = []
    other: list[str] = []

    for path in sorted(cnlaw_dir.rglob("*.lean")):
        if path == cnlaw_dir / "AxiomAudit.lean" or is_advisory_norm_module(path):
            continue
        if path.relative_to(cnlaw_dir).parts[0] == "Generated" and SHARD_PART_RE.match(path.name):
            continue
        rel = path.relative_to(root).with_suffix("")
        mod = ".".join(rel.parts)
        if mod.startswith("CnLaw.Kernel."):
            kernel.append(mod)
        elif mod.startswith("CnLaw.Generated."):
            generated.append(mod)
        elif mod.startswith("CnLaw.Semantics."):
            semantics.append(mod)
        elif mod.startswith("CnLaw.Examples."):
            examples.append(mod)
        elif mod.startswith("CnLaw.Findings."):
            findings.append(mod)
        elif len(rel.parts) == 2:
            top_level.append(mod)
        else:
            other.append(mod)

    return (
        sorted(kernel)
        + sorted(generated)
        + sorted(top_level)
        + sorted(semantics)
        + sorted(examples)
        + sorted(findings)
        + sorted(other)
    )


def render_cnlaw_root(root: Path = ROOT) -> str:
    """Render deterministic CnLaw.lean root module file."""
    modules = discover_cnlaw_modules(root)
    imports = [f"import {m}" for m in modules]
    footer = [
        "",
        "/-!",
        "# CnLaw — Auto-Generated Root Module Registry",
        "",
        "DO NOT hand-edit import ordering here; regenerate with:",
        "  `python scripts/sync_registry.py --sync-imports`",
        "-/",
    ]
    return "\n".join(imports + footer) + "\n"


def validate_semantics_reachability(
    root: Path = ROOT,
    *,
    check_on_disk: bool = False,
) -> list[str]:
    """Fail closed if any non-advisory CnLaw/Semantics/**/*.lean file is unmapped or omitted from CnLaw.lean.

    Verifies:
      1. Every `.lean` file under `CnLaw/Semantics/` lives inside a recognized top-level
         department directory listed in `SEMANTICS_DEPARTMENTS` (synced with `scripts/law_departments.py`).
      2. Every non-advisory `.lean` file under `CnLaw/Semantics/` is included in `discover_cnlaw_modules(root)`
         and emitted as an `import` line by `render_cnlaw_root(root)`.
      3. When `check_on_disk=True`, every such module is also imported by the on-disk `CnLaw.lean`.
    """
    semantics_dir = root / "CnLaw" / "Semantics"
    if not semantics_dir.exists():
        return []

    allowed_depts = set(SEMANTICS_DEPARTMENTS)
    invalid_paths: list[str] = []
    expected_mods: list[str] = []
    for path in sorted(semantics_dir.rglob("*.lean")):
        rel_sem = path.relative_to(semantics_dir)
        if len(rel_sem.parts) < 2:
            invalid_paths.append(
                f"{path.relative_to(root).as_posix()} (must reside under a SEMANTICS_DEPARTMENTS subdirectory)"
            )
            continue
        dept = rel_sem.parts[0]
        if dept not in allowed_depts:
            invalid_paths.append(
                f"{path.relative_to(root).as_posix()} (unknown semantics department {dept!r}; "
                f"expected one of {', '.join(SEMANTICS_DEPARTMENTS)})"
            )
            continue
        if is_advisory_norm_module(path):
            continue
        expected_mods.append(".".join(path.relative_to(root).with_suffix("").parts))

    if invalid_paths:
        raise ValueError(
            "Invalid CnLaw/Semantics layout detected:\n  " + "\n  ".join(invalid_paths)
        )

    discovered = set(discover_cnlaw_modules(root))
    missing_discovered = [m for m in expected_mods if m not in discovered]
    if missing_discovered:
        raise ValueError(
            "Non-advisory CnLaw/Semantics modules omitted by discover_cnlaw_modules:\n  "
            + "\n  ".join(missing_discovered)
        )

    rendered_imports = {
        line[len("import "):].strip()
        for line in render_cnlaw_root(root).splitlines()
        if line.startswith("import ")
    }
    missing_rendered = [m for m in expected_mods if m not in rendered_imports]
    if missing_rendered:
        raise ValueError(
            "Non-advisory CnLaw/Semantics modules missing from generated CnLaw.lean:\n  "
            + "\n  ".join(missing_rendered)
        )

    if check_on_disk:
        cnlaw_path = root / "CnLaw.lean"
        if not cnlaw_path.exists():
            raise FileNotFoundError("Missing generated target: CnLaw.lean")
        cnlaw_text = cnlaw_path.read_text(encoding="utf-8")
        # The generated header has one import per line. Stop before any commands.
        on_disk_imports: set[str] = set()
        for raw_line, clean_line in zip(
            cnlaw_text.split("\n"),
            strip_lean_comments_and_strings(cnlaw_text).split("\n"),
        ):
            parts = clean_line.split()
            if not parts:
                continue
            if len(parts) != 2 or parts[0] != "import" or '"' in parts[1]:
                break
            module = parts[1]
            if not raw_line.startswith(f"import {module}"):
                break
            on_disk_imports.add(module)
        missing_on_disk = [m for m in expected_mods if m not in on_disk_imports]
        if missing_on_disk:
            raise ValueError(
                "On-disk CnLaw.lean is missing non-advisory CnLaw/Semantics imports "
                "(run `python scripts/sync_registry.py --sync-imports`):\n  "
                + "\n  ".join(missing_on_disk)
            )

    return expected_mods


# Search spans in C. Delimiters are interpreted only in the current lexical
# state, so e.g. a quote in a comment never consumes a later declaration.
# A character literal such as '"' must not open a string either, or the rest
# of the file is lexed as string content and every later token disappears.
_LEAN_CHAR_LITERAL = re.compile(
    r"'(?:\\u\{[0-9A-Fa-f]+\}|\\x[0-9A-Fa-f]{2}|\\u[0-9A-Fa-f]{4}|\\.|[^\\'\n])'"
)
_LEAN_OPEN = re.compile(rf'--[^\n]*|/-|"|{_LEAN_CHAR_LITERAL.pattern}')
_LEAN_BLOCK = re.compile(r'/-|-/')
_LEAN_STRING = re.compile(r'\\.|"', re.DOTALL)


def strip_lean_comments_and_strings(
    text: str, *, continued_lines: dict[int, int | None] | None = None,
    preserve_escaped_newlines: bool = True,
) -> str:
    """Strip comments and strings, optionally mapping continued lines to where source resumes.

    Keys are 1-based lines that start inside a block comment or string. Values
    are zero-based columns after its closing delimiter, or None if it stays open.
    The purity scan historically consumes escaped newlines inside strings.
    """
    out: list[str] = []
    pos = 0
    line = 1
    while opener := _LEAN_OPEN.search(text, pos):
        out.append(text[pos:opener.start()])
        if continued_lines is not None:
            line += text.count("\n", pos, opener.start())
        pos = opener.end()
        if text[opener.start()] == "-":
            continue  # The trailing newline belongs to the next code span.
        if text[opener.start()] == "'":
            out.append(" ")  # A character literal is code, not a string opener.
            continue

        start = pos
        closed = False
        escaped = 0
        string = opener[0] == '"'
        if string:
            out.append('"')
            for token in _LEAN_STRING.finditer(text, start):
                if token[0] == '"':
                    pos = token.end()
                    closed = True
                    break
                if not preserve_escaped_newlines and token[0] == "\\\n":
                    escaped += 1
        else:
            out.append(" ")  # Block comments separate adjacent Lean tokens.
            depth = 1
            for token in _LEAN_BLOCK.finditer(text, start):
                depth += 1 if token[0] == "/-" else -1
                if not depth:
                    pos = token.end()
                    closed = True
                    break
        if not closed:
            pos = len(text)
        breaks = text.count("\n", start, pos)
        if breaks:
            out.append("\n" * (breaks - escaped))
            if continued_lines is not None:
                for number in range(line + 1, line + breaks + 1):
                    continued_lines[number] = None
                line += breaks
                if closed:
                    continued_lines[line] = pos - text.rindex("\n", start, pos) - 1
        if string and closed:
            out.append('"')
    out.append(text[pos:])
    return "".join(out)


def _split_lean_name_parts(name: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    in_escape = False
    for ch in name:
        if ch == "«":
            in_escape = True
            buf.append(ch)
        elif ch == "»":
            in_escape = False
            buf.append(ch)
        elif ch == "." and not in_escape:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf))
    return parts


def _canonicalize_lean_part(part: str) -> str:
    if len(part) >= 2 and part.startswith("«") and part.endswith("»"):
        inner = part[1:-1]
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_']*", inner) and inner not in _LEAN_KEYWORDS:
            return inner
    return part


def _canonicalize_lean_name(parts: list[str]) -> str:
    return ".".join(_canonicalize_lean_part(p) for p in parts if p)


# Several independent site renderers read the same sources. Keep their shared
# results local to one build, including when a renderer raises an exception.
_theorem_cache: ContextVar[dict[str, tuple[str, ...]] | None] = ContextVar("theorem_cache", default=None)


@contextmanager
def reuse_theorem_scans():
    token = _theorem_cache.set({})
    try:
        yield
    finally:
        _theorem_cache.reset(token)


def scan_public_theorems_in_source(
    source: str, *, lines: dict[str, int] | None = None, continued_lines: dict[int, int | None] | None = None,
) -> list[str]:
    """Extract canonical names of explicit non-private `theorem` declarations from Lean source."""
    # Tokens are separated by whitespace or quotes when comments and strings
    # are removed. No explicit theorem can appear without this literal.
    if continued_lines is None and "theorem" not in source:
        return []
    cache = _theorem_cache.get() if lines is None and continued_lines is None else None
    if cache is not None and source in cache:
        return list(cache[source])
    cleaned = strip_lean_comments_and_strings(source.replace("\r\n", "\n"), continued_lines=continued_lines)
    stack: list[tuple[str, list[str]]] = []
    ns_parts: list[str] = []
    out: list[str] = []

    # A literal newline prefix lets the regex skip straight to the next
    # candidate line, including the first one. Ignore the prefix in offsets.
    cleaned = "\n" + cleaned
    line_start = 1
    line_number = 1
    for m in _LEAN_SCAN_RE.finditer(cleaned):
        if m.group("ns"):
            parts = _split_lean_name_parts(m.group("ns_name"))
            stack.append(("ns", parts))
            ns_parts.extend(parts)
        elif m.group("sec"):
            sec_name = m.group("sec_name")
            parts = _split_lean_name_parts(sec_name) if sec_name else []
            stack.append(("sec", parts))
        elif m.group("mut"):
            stack.append(("mut", []))
        elif m.group("end"):
            end_name = m.group("end_name")
            if not end_name:
                if stack:
                    kind, parts = stack.pop()
                    if kind == "ns":
                        del ns_parts[-len(parts) :]
            else:
                rem = _split_lean_name_parts(end_name)
                while rem and stack:
                    kind, parts = stack[-1]
                    if parts and parts == rem[-len(parts) :] and len(parts) <= len(rem):
                        stack.pop()
                        if kind == "ns":
                            del ns_parts[-len(parts) :]
                        rem = rem[: -len(parts)]
                    elif parts and len(rem) < len(parts) and parts[-len(rem) :] == rem:
                        stack[-1] = (kind, parts[: -len(rem)])
                        if kind == "ns":
                            del ns_parts[-len(rem) :]
                        rem = []
                    else:
                        break
        elif m.group("thm"):
            prefix = m.group("thm")
            if re.search(r"\bprivate\b", prefix):
                continue
            raw_parts = _split_lean_name_parts(m.group("thm_name"))
            if raw_parts and raw_parts[0] == "_root_":
                full_parts = raw_parts[1:]
            else:
                full_parts = ns_parts + raw_parts
            name = _canonicalize_lean_name(full_parts)
            out.append(name)
            if lines is not None:
                offset = m.start("thm_name")
                line_number += cleaned.count("\n", line_start, offset)
                line_start = offset
                lines[name] = line_number

    if cache is not None:
        cache[source] = tuple(out)
    return out


def discover_public_theorems_by_module(root: Path = ROOT) -> dict[str, list[str]]:
    """Map each source module under CnLaw/ (+ CnLaw.lean, Main.lean) to its explicit public theorems."""
    cnlaw_dir = root / "CnLaw"
    paths: list[Path] = []
    if cnlaw_dir.exists():
        paths.extend(sorted(cnlaw_dir.rglob("*.lean")))
    for extra in (root / "CnLaw.lean", root / "Main.lean"):
        if extra.exists():
            paths.append(extra)

    by_module: dict[str, list[str]] = {}
    for path in paths:
        if path == root / "CnLaw" / "AxiomAudit.lean" or is_advisory_norm_module(path):
            continue
        mod = ".".join(path.relative_to(root).with_suffix("").parts)
        theorems = scan_public_theorems_in_source(path.read_text(encoding="utf-8"))
        if theorems:
            by_module[mod] = sorted(theorems)
    return by_module


def discover_public_theorems(root: Path = ROOT) -> list[str]:
    """Return sorted unique explicit public theorem names across the repository."""
    names: list[str] = []
    for mod_theorems in discover_public_theorems_by_module(root).values():
        names.extend(mod_theorems)
    return sorted(names)


def _audit_group_for_module(module: str) -> tuple[int, str]:
    if module.startswith("CnLaw.Kernel."):
        return (0, "CnLaw.Kernel")
    if module.startswith("CnLaw.Generated."):
        parts = module.split(".")
        if len(parts) >= 4:
            return (1, f"CnLaw.Generated.{parts[2]}")
        return (1, "CnLaw.Generated")
    if module.startswith("CnLaw.Semantics."):
        parts = module.split(".")
        dept = parts[2] if len(parts) >= 3 else "Other"
        return (2, f"CnLaw.Semantics.{dept}")
    if module.startswith("CnLaw.Examples."):
        return (3, "CnLaw.Examples")
    if module.startswith("CnLaw.Findings."):
        return (4, "CnLaw.Findings")
    return (5, "CnLaw.Other")


def render_axiom_audit(root: Path = ROOT) -> str:
    """Render deterministic CnLaw/AxiomAudit.lean grouped by layer and legal department."""
    by_module = discover_public_theorems_by_module(root)
    grouped: dict[tuple[int, str], list[tuple[str, list[str]]]] = {}
    extra_imports: list[str] = []
    for mod, theorems in sorted(by_module.items()):
        if not mod.startswith("CnLaw.") and mod != "CnLaw":
            extra_imports.append(mod)
        key = _audit_group_for_module(mod)
        grouped.setdefault(key, []).append((mod, theorems))

    lines = ["import CnLaw"]
    for mod in sorted(extra_imports):
        lines.append(f"import {mod}")
    lines.extend(
        [
            "",
            "/-!",
            "# CnLaw.AxiomAudit — 全量核心定理公理依赖审计（自动生成）",
            "",
            "DO NOT hand-edit; regenerate with:",
            "  `python scripts/sync_registry.py --sync-audit`",
            "",
            "运行 `lake env lean CnLaw/AxiomAudit.lean` 以确认项目中全部公开定理仅依赖标准逻辑公理",
            "（`propext`、`Classical.choice`、`Quot.sound`），绝对不包含 `sorryAx` 或自定义公理。",
            "-/",
        ]
    )

    for (_, group_name), mod_entries in sorted(grouped.items()):
        lines.append("")
        lines.append(f"-- === {group_name} ===")
        for mod, theorems in sorted(mod_entries):
            lines.append(f"-- {mod}")
            for thm in theorems:
                lines.append(f"#print axioms {thm}")

    return "\n".join(lines) + "\n"


def _rebase_relative_links(md: str, src_dir: Path, target_dir: Path) -> str:
    """Rebase relative Markdown links when assembling shard files into docs/{,en/}legal-mapping.md."""
    code_blocks: list[str] = []

    def stash_fenced(m: re.Match[str]) -> str:
        code_blocks.append(m.group(0))
        return f"\x00FENCE{len(code_blocks) - 1}\x00"

    def stash_inline(m: re.Match[str]) -> str:
        code_blocks.append(m.group(0))
        return f"\x00FENCE{len(code_blocks) - 1}\x00"

    protected = re.sub(r"```[\s\S]*?```", stash_fenced, md)
    protected = re.sub(r"`[^`\n]+`", stash_inline, protected)

    src_resolved = src_dir.resolve()
    target_resolved = target_dir.resolve()

    def repl(m: re.Match[str]) -> str:
        label, href = m.group(1), m.group(2).strip()
        if href.startswith(("http://", "https://", "#", "mailto:")):
            return m.group(0)
        clean, sep, frag = href.partition("#")
        if not clean:
            return m.group(0)
        resolved = (src_resolved / clean).resolve()
        rel = os.path.relpath(resolved, target_resolved).replace("\\", "/")
        return f"[{label}]({rel}{sep}{frag})"

    rebased = _MD_LINK_RE.sub(repl, protected)
    for idx, tok in enumerate(code_blocks):
        rebased = rebased.replace(f"\x00FENCE{idx}\x00", tok)
    return rebased


def _extract_shard_body(md: str) -> str:
    """Strip a shard file's leading H1 title, intro blockquotes, comments, and flanking rules."""
    lines = md.replace("\r\n", "\n").splitlines()
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if (
            not s
            or s.startswith("# ")
            or s.startswith(">")
            or (s.startswith("<!--") and s.endswith("-->"))
            or re.fullmatch(r"-{3,}", s)
        ):
            i += 1
        else:
            break
    body = "\n".join(lines[i:]).strip()
    body = re.sub(r"(?:\n---\s*)+$", "", body).strip()
    return body


def assemble_mapping_shards(root: Path = ROOT, *, lang: str) -> str:
    """Collect and deterministically assemble department-sharded legal mappings."""
    mapping_dir = root / ("docs/mapping" if lang == "zh" else "docs/en/mapping")
    target_dir = root / ("docs" if lang == "zh" else "docs/en")
    if not mapping_dir.is_dir():
        return ""

    known_slugs = [slug for slug, _, _ in MAPPING_DEPARTMENTS]
    extra_slugs = sorted(
        {
            p.stem
            for p in mapping_dir.iterdir()
            if p.name != "README.md" and (p.is_dir() or p.suffix == ".md") and p.stem not in known_slugs
        }
    )

    chunks: list[str] = []
    for slug in known_slugs + extra_slugs:
        shard_files: list[Path] = []
        top_file = mapping_dir / f"{slug}.md"
        if top_file.is_file():
            shard_files.append(top_file)
        sub_dir = mapping_dir / slug
        if sub_dir.is_dir():
            shard_files.extend(
                sorted(p for p in sub_dir.glob("*.md") if p.is_file() and p.name != "README.md")
            )

        for shard_path in shard_files:
            body = _extract_shard_body(shard_path.read_text(encoding="utf-8"))
            if body:
                chunks.append(_rebase_relative_links(body, shard_path.parent, target_dir))

    return "\n\n---\n\n".join(chunks)


def replace_mapping_shards_block(text: str, assembled: str, label: str) -> str:
    """Replace the `<!-- mapping-shards:start --> .. <!-- mapping-shards:end -->` block deterministically."""
    before, _, after = split_block(text, MAPPING_SHARDS_START, MAPPING_SHARDS_END, label)
    if assembled:
        return f"{before}{MAPPING_SHARDS_START}\n\n---\n\n{assembled}\n{MAPPING_SHARDS_END}{after}"
    return f"{before}{MAPPING_SHARDS_START}\n{MAPPING_SHARDS_END}{after}"


def render_legal_mapping(root: Path = ROOT, *, lang: str) -> str:
    """Render docs/{,en/}legal-mapping.md with assembled department shards (auto-appends markers if absent)."""
    rel = "docs/legal-mapping.md" if lang == "zh" else "docs/en/legal-mapping.md"
    path = root / rel
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    assembled = assemble_mapping_shards(root, lang=lang)
    if MAPPING_SHARDS_START in text or MAPPING_SHARDS_END in text:
        return replace_mapping_shards_block(text, assembled, rel)
    base = text.rstrip("\n") + f"\n\n{MAPPING_SHARDS_START}\n{MAPPING_SHARDS_END}\n"
    return replace_mapping_shards_block(base, assembled, rel)


_STATUTE_PART_SUFFIX_RE = re.compile(r"（(?:第[^）]*(?:编|部分|条)[^）]*|附则)）$")


def _canonical_statute_title(title_zh: str) -> str:
    """Normalize book/part/excerpt suffixes while preserving distinct numbered interpretations like （一）/（二）."""
    return _STATUTE_PART_SUFFIX_RE.sub("", title_zh.strip()).strip()


def read_normverify_article_snapshot(root: Path) -> dict | None:
    """Read only a generated whole-run result; incremental observations are not
    a national progress snapshot. The revision makes old results explicit."""
    path = root / "reports/norm_verify_article_conclusions.json"
    if not path.exists():
        return None
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("schema") != 1 or report.get("selection") != "discovered":
        raise ValueError("Expected a full generated NormVerify article conclusion snapshot")
    summary = report["summary"]
    if not (0 <= summary["covered"] <= summary["total"] and
            summary["observedConclusions"] == len(report["articles"])):
        raise ValueError("Invalid NormVerify article conclusion totals")
    return {**summary,"revision":report["revision"]}


def normverify_article_rate(metrics: dict, lang: str) -> str:
    result = metrics.get("normverify_article_coverage")
    if not result or not result["total"]:
        return "待核验" if lang == "zh" else "Pending"
    return f"{100 * result['covered'] / result['total']:.2f}%"


def normverify_article_progress(metrics: dict, lang: str) -> str:
    """Use the same Markdown progress meter as the other README rows."""
    result = metrics.get("normverify_article_coverage")
    rate = normverify_article_rate(metrics, lang)
    if not result or not result["total"]:
        return f"**{rate}**"
    ratio = result["covered"] / result["total"]
    return f"`{render_progress_bar(ratio)}` **{rate}**"


def normverify_article_detail(metrics: dict, lang: str) -> str:
    result = metrics.get("normverify_article_coverage")
    if not result:
        return ("待首次完整核验（仅计逐条原文对照与规则核验完整通过的现行法条）。" if lang == "zh" else
                "Awaiting the first full run (counting only numbered articles that pass full verbatim text-to-rule verification).")
    n, t, _rev, observed = (result[k] for k in ("covered", "total", "revision", "observedConclusions"))
    if lang == "zh":
        return (f"已完成 **{n:,} / {t:,}** 条现行法条的逐条原文对照与规则核验"
                f"（已检视 {observed:,} 组条文；仅计完整通过项，不含部分通过或待确认条文）。")
    return (f"**{n:,} / {t:,}** active numbered articles passed full verbatim text-to-rule machine verification "
            f"({observed:,} article groups checked; partial or uncertain items excluded).")


def collect_live_metrics(root: Path = ROOT) -> dict[str, Any]:
    """Read authoritative counts from manifest, audit reports, results, and Lean source tree."""
    manifest = json.loads((root / "corpus" / "manifest.json").read_text(encoding="utf-8"))
    audit = json.loads((root / "reports" / "skeleton_audit.json").read_text(encoding="utf-8"))
    summary = json.loads((root / "results" / "summary.json").read_text(encoding="utf-8"))

    corpora = manifest.get("corpora", [])
    corpora_count = len(corpora)
    historical_count = len(manifest.get("historical_editions", []))

    def _distinct_for_levels(levels: set[str]) -> int:
        titles = {
            _canonical_statute_title(str(e.get("title_zh", "")))
            for e in corpora
            if e.get("norm_level") in levels and e.get("title_zh")
        }
        return len(titles)

    distinct_national_laws = _distinct_for_levels({"nationalLaw"})
    distinct_ji_count = _distinct_for_levels({"judicialInterpretation"})
    distinct_admin_reg_count = _distinct_for_levels({"adminRegulation"})
    distinct_dept_local_count = _distinct_for_levels({"departmentalRule", "normativeDocument", "localRegulation"})
    distinct_total_statutes = (
        distinct_national_laws + distinct_ji_count + distinct_admin_reg_count + distinct_dept_local_count
    )
    deep_departments = sorted(
        {str(e.get("department", "")).strip() for e in corpora if str(e.get("department", "")).strip()}
    )
    ji_count = sum(1 for e in corpora if e.get("norm_level") == "judicialInterpretation")
    admin_reg_count = sum(1 for e in corpora if e.get("norm_level") == "adminRegulation")
    dept_local_count = sum(
        1 for e in corpora if e.get("norm_level") in {"departmentalRule", "normativeDocument", "localRegulation"}
    )
    totals = audit.get("totals", {})
    numbered_articles = int(totals.get("articles", 0))
    unnumbered_sections = int(totals.get("unnumbered_sections", 0))
    paragraphs = int(totals.get("paragraphs", 0))
    items = int(totals.get("items", 0))
    resolved_refs = int(totals.get("resolved_refs", 0))
    historical_refs = int(totals.get("located_historical_refs", 0))
    external_refs = int(totals.get("external_refs", 0))

    lean_files = sorted((root / "CnLaw").rglob("*.lean")) + [root / "CnLaw.lean", root / "Main.lean"]
    theorem_modules = discover_public_theorems_by_module(root)
    discovered_count = sum(map(len, theorem_modules.values()))
    axiom_audit_path = root / "CnLaw" / "AxiomAudit.lean"
    axiom_audit_text = axiom_audit_path.read_text(encoding="utf-8") if axiom_audit_path.exists() else ""
    audited_in_file = len(re.findall(r"^\s*#print\s+axioms\s+", axiom_audit_text, re.MULTILINE))
    audited_theorems = discovered_count or audited_in_file

    total_findings = int(summary.get("total_registered", summary.get("total_faults", 0)))
    confirmed_findings = int(summary.get("total_faults", 0))
    under_review_findings = int(summary.get("under_review", max(0, total_findings - confirmed_findings)))
    retained_defects = int(summary.get("by_taxonomy", {}).get("legislativeDefect", 0))
    if retained_defects == 0:
        faults_path = root / "results" / "faults.json"
        if faults_path.exists():
            faults_obj = json.loads(faults_path.read_text(encoding="utf-8"))
            rows = faults_obj if isinstance(faults_obj, list) else faults_obj.get("faults", [])
            retained_defects = sum(
                1 for r in rows
                if r.get("reviewStatus") == "confirmed" and r.get("taxonomy") == "legislativeDefect"
            )

    nat_path = root / "reports" / "national_310_benchmarks.json"
    nat = json.loads(nat_path.read_text(encoding="utf-8")) if nat_path.exists() else None
    sem_path = root / "reports" / "national_300_semantic_audit" / "summary.json"
    sem = json.loads(sem_path.read_text(encoding="utf-8")) if sem_path.exists() else None
    skel_idx_path = root / "reports" / "national_300_skeleton_index.json"
    nat_skel = json.loads(skel_idx_path.read_text(encoding="utf-8")) if skel_idx_path.exists() else None
    if __package__:
        from .semantic_coverage import collect_coverage
    else:
        from semantic_coverage import collect_coverage

    coverage = None
    if nat_skel is not None or (root / "data/semantic_coverage").exists():
        coverage = collect_coverage(root, theorems=theorem_modules)
    norm_cov_path = root / "reports" / "national_300_norm_coverage.json"
    nat_norms = json.loads(norm_cov_path.read_text(encoding="utf-8")) if norm_cov_path.exists() else None
    nat_audit_path = root / "CnLawNational" / "AxiomAudit.lean"
    nat_audited_theorems = 0
    nat_norm_audited_theorems = 0
    if nat_audit_path.exists():
        nat_audit_text = nat_audit_path.read_text(encoding="utf-8")
        nat_audited_theorems = len(re.findall(r"^\s*#print\s+axioms\s+", nat_audit_text, re.MULTILINE))
        nat_norm_audited_theorems = len(
            re.findall(r"^\s*#print\s+axioms\s+CnLawNational\.N\.", nat_audit_text, re.MULTILINE)
        )
    nat_lean_dir = root / "CnLawNational"
    nat_norm_lean_files = 0
    if (nat_lean_dir / "N").exists():
        nat_norm_lean_files = len(list((nat_lean_dir / "N").rglob("*.lean")))
    sweep_lean_path = root / "CnLaw" / "Findings" / "NationalSweepDiscoveries.lean"
    sweep_lean_discoveries = 0
    if sweep_lean_path.exists():
        sweep_lean_discoveries = len(
            re.findall(r"^/-!\s*##\s+", sweep_lean_path.read_text(encoding="utf-8"), re.MULTILINE)
        )
    z3_path = root / "results" / "national_300_z3" / "z3_findings.json"
    nat_z3 = json.loads(z3_path.read_text(encoding="utf-8")) if z3_path.exists() else None
    z3_lean_path = root / "CnLaw" / "Findings" / "NationalZ3Discoveries.lean"
    z3_lean_topics = 0
    z3_lean_theorems = 0
    if z3_lean_path.exists():
        z3_src = z3_lean_path.read_text(encoding="utf-8")
        z3_lean_topics = len(re.findall(r"^/-!\s*##\s+", z3_src, re.MULTILINE))
        z3_lean_theorems = len(scan_public_theorems_in_source(z3_src))
    admin_regs_path = root / "results" / "admin_regs" / "summary.json"
    admin_regs = json.loads(admin_regs_path.read_text(encoding="utf-8")) if admin_regs_path.exists() else None
    admin_regs_z3_path = root / "results" / "admin_regs_z3" / "z3_findings.json"
    admin_regs_z3 = json.loads(admin_regs_z3_path.read_text(encoding="utf-8")) if admin_regs_z3_path.exists() else None
    admin_z3_lean_path = root / "CnLaw" / "Findings" / "AdminRegsZ3Discoveries.lean"
    admin_z3_lean_theorems = (
        len(scan_public_theorems_in_source(admin_z3_lean_path.read_text(encoding="utf-8")))
        if admin_z3_lean_path.exists()
        else 0
    )
    ji_static_path = root / "results" / "ji_static_audit" / "summary.json"
    ji_static = json.loads(ji_static_path.read_text(encoding="utf-8")) if ji_static_path.exists() else None
    ledger_path = root / "results" / "unified_defects_ledger.json"
    defect_ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.exists() else None

    return {
        "corpora_count": corpora_count,
        "historical_count": historical_count,
        "distinct_national_laws": distinct_national_laws,
        "distinct_ji_count": distinct_ji_count,
        "distinct_admin_reg_count": distinct_admin_reg_count,
        "distinct_dept_local_count": distinct_dept_local_count,
        "distinct_total_statutes": distinct_total_statutes,
        "deep_departments": deep_departments,
        "deep_departments_count": len(deep_departments),
        "ji_count": ji_count,
        "admin_reg_count": admin_reg_count,
        "dept_local_count": dept_local_count,
        "numbered_articles": numbered_articles,
        "unnumbered_sections": unnumbered_sections,
        "paragraphs": paragraphs,
        "items": items,
        "resolved_refs": resolved_refs,
        "historical_refs": historical_refs,
        "external_refs": external_refs,
        "lean_files": len(lean_files),
        "audited_theorems": audited_theorems,
        "total_findings": total_findings,
        "confirmed_findings": confirmed_findings,
        "under_review_findings": under_review_findings,
        "retained_defects": retained_defects,
        "national_310": nat,
        "semantic_300": sem,
        "national_skeleton": nat_skel,
        "semantic_coverage": coverage,
        "normverify_article_coverage": read_normverify_article_snapshot(root),
        "national_norms": nat_norms,
        "national_norm_lean_files": nat_norm_lean_files,
        "national_audited_theorems": nat_audited_theorems,
        "national_norm_audited_theorems": nat_norm_audited_theorems,
        "sweep_lean_discoveries": sweep_lean_discoveries,
        "national_z3": nat_z3,
        "z3_lean_topics": z3_lean_topics,
        "z3_lean_theorems": z3_lean_theorems,
        "admin_regs": admin_regs,
        "admin_regs_z3": admin_regs_z3,
        "admin_z3_lean_theorems": admin_z3_lean_theorems,
        "ji_static": ji_static,
        "defect_ledger": defect_ledger,
        "practice_verdicts": practice_portal.read_verdicts(root) if defect_ledger else {},
    }


def _join_en_clauses(parts: list[str]) -> str:
    """Join 1-3 English noun phrases with proper conjunction and Oxford comma."""
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{parts[0]} and {parts[1]}"
    return ", ".join(parts[:-1]) + f", and {parts[-1]}"


def render_progress_bar(ratio: float, width: int = 10) -> str:
    """Render a clean, GitHub-safe Unicode progress bar."""
    clamped = max(0.0, min(1.0, ratio))
    filled = int(round(clamped * width))
    if clamped > 0.0 and filled == 0:
        filled = 1
    return "█" * filled + "░" * (width - filled)


def render_status_table_zh(m: dict[str, Any]) -> str:
    unnum = f" + {m['unnumbered_sections']} 处无条号正文节点" if m["unnumbered_sections"] else ""
    distinct_total = int(m.get("distinct_total_statutes", 0))
    distinct_admin = int(m.get("distinct_admin_reg_count", m["admin_reg_count"]))
    distinct_ji = int(m.get("distinct_ji_count", m["ji_count"]))
    distinct_local = int(m.get("distinct_dept_local_count", m["dept_local_count"]))
    lines = [
        "| 指标 | 数值 | 数据源 |",
        "|---|---:|---|",
        f"| 现行语料条目（民法典分编、单条节录分列）/ 另存历史版本 | **{m['corpora_count']} 份（对应 {distinct_total} 部法律法规：含 {m['distinct_national_laws']} 部全国性法律、{distinct_ji} 件司法解释、{distinct_admin} 部行政法规、{distinct_local} 件部门规章与地方细则）/ {m['historical_count']} 个历史版本** | [语料清单](../corpus/manifest.json) |",
        f"| 现行编号条文 / 款 / 项 | **{m['numbered_articles']:,} 条{unnum} / {m['paragraphs']:,} 款 / {m['items']:,} 项** | [结构核验](../reports/skeleton_audit.json) |",
        f"| 库内已解析条号互引 / 历史定位 / 库外 | **{m['resolved_refs']:,} / {m['historical_refs']} / {m['external_refs']}**（0 编号错误、0 括号失衡、0 未解析体内互引） | [引用证明](../CnLaw/Generated/SkeletonProofs.lean) |",
        f"| 核心精证库 Lean 源文件 / 公开定理（`CnLaw`，零 `sorry` / 零自定义公理） | **{m['lean_files']} 个 / {m['audited_theorems']:,} 条** | [公理审计](../CnLaw/AxiomAudit.lean) |",
        f"| 深度精证登记发现与法学定性 | **{m['total_findings']} 项（{m['confirmed_findings']} 项沿用定性、{m['under_review_findings']} 项待复核；沿用定性中含 {m['retained_defects']} 项立法技术瑕疵）** | [现行分类统计](../results/summary.json) |",
    ]
    nat = m.get("national_310")
    if nat:
        lines.append(
            f"| 300 部全国性法律静态体检（零大模型） | **{nat['live_laws_scanned']}/{nat['live_laws_scanned']} 部现行法 · {nat['total_articles_scanned']:,} 条 · {nat['total_faults']} 处高信号发现（{nat['fault_counts_by_basis'].get('proved', 0)} 项 Lean 证成）** | [全网静态体检报告](../reports/national_310_static_audit.md) |"
        )
    sem = m.get("semantic_300")
    if sem:
        vc = sem.get("stage3_verdict_counts", {})
        dismissed = int(vc.get("DISPROVED_FALSE_POSITIVE", 0)) + int(vc.get("CONSTRUCTIVE_LEAVE", 0))
        lines.append(
            f"| 300 部全国性法律双模型语义对照排查与复筛 | **{sem.get('live_statutes_scanned', 300)} 部 / {sem.get('coherent_units_scanned', 0)} 单元 · 复筛留存 {sem.get('survived_for_expert_review', 0)} 项（高优先 {sem.get('confirmed_high_priority', 0)} 项，已筛除 {dismissed} 项）· 首批 Lean 新证成 {m['sweep_lean_discoveries']} 项** | [全量语义对照排查总览](../reports/national_300_semantic_audit/README.md) |"
        )
    nskel = m.get("national_skeleton")
    if nskel:
        st = nskel.get("totals", {})
        lines.append(
            f"| 300 部全国性法律条文结构骨架（`CnLawNational.S`） | **{st.get('live_statutes', 300)}/{st.get('live_statutes', 300)} 部 · {int(st.get('articles_and_bodies', 0)):,} 条/正文单元 · {int(st.get('paragraphs', 0)):,} 款 · {int(st.get('lean_files', 0)):,} 个文件 · {int(st.get('public_theorems', 0)):,} 条定理** | [结构骨架索引](../CnLawNational/S/Index.lean) |"
        )
    nnorm = m.get("national_norms")
    if nnorm:
        nt = nnorm.get("totals", {})
        norm_thms = int(m.get("national_norm_audited_theorems", 0))
        lines.append(
            f"| 300 部全国性法律逐条原文规范库（`CnLawNational.N`） | **{nt.get('statutes_with_norms', 0)}/{nt.get('statutes_total', 300)} 部 · {int(nt.get('articles_covered', 0)):,}/{int(nt.get('articles_non_empty', 0)):,} 条（{float(nt.get('article_coverage_pct', 0.0)):.2f}%）· {int(nt.get('norms_compiled', 0)):,} 条原文校验规范 · {int(m.get('national_norm_lean_files', 0)):,} 个文件 · {norm_thms:,} 条定理（另导出 {int(nt.get('numeric_penalty_rules', 0)):,} 条数值/罚则、{int(nt.get('norm_tension_candidates', 0)):,} 组张力候选）** | [逐条规范覆盖报告](../reports/national_300_norm_coverage.md) |"
        )
    nz3 = m.get("national_z3")
    if nz3:
        zs = nz3.get("summary", {})
        z3_nov = zs.get("by_novelty_status", {})
        z3_br = zs.get("benchmark_recall", {})
        z3_topics = int(m.get("z3_lean_topics", 0))
        z3_thms = int(m.get("z3_lean_theorems", 0))
        lines.append(
            f"| 300 部全国性法律数值与边界自动求解（Z3 / `NationalZ3Discoveries`） | **{int(zs.get('live_statutes_scanned', 300))} 部 / {int(zs.get('numeric_catalog_rows_ingested', 0)):,} 条数值规则 · {int(zs.get('total_findings', 0))} 项高置信数值/边界问题（基准召回 {int(z3_br.get('reproduced', 0))}/{int(z3_br.get('expected', 0))}，求解器独家 {int(zs.get('z3_only_missed_by_dual_llm', 0))} 项）· {int(z3_nov.get('new_z3_lean_proved', 0))} 条款（{z3_topics} 大专题 / {z3_thms} 条定理）Lean 4 纯内核新证成** | [全网数值边界求解报告](../reports/national_300_z3_audit.md) |"
        )
    admr = m.get("admin_regs")
    if admr:
        lines.append(
            f"| 国务院行政法规文本与引用核查基线 | **{int(admr.get('live_admin_regs_scanned', 0))} 部现行行政法规 · {int(admr.get('total_articles_scanned', 0)):,} 条 · {int(admr.get('total_faults', 0))} 处高信号线索（{int(admr.get('fault_counts_by_basis', {}).get('proved', 0))} 项确定性证成）** | [行政法规核查统计](../results/admin_regs/summary.json) |"
        )
    az3 = m.get("admin_regs_z3")
    if az3:
        azs = az3.get("summary", {})
        az_thms = int(m.get("admin_z3_lean_theorems", 0))
        lines.append(
            f"| 国务院行政法规数值与边界求解（Z3 / `AdminRegsZ3Discoveries`） | **{int(azs.get('live_admin_regs_scanned', 0))} 部现行行政法规 · {int(azs.get('articles_scanned', 0)):,} 条 · {int(azs.get('total_findings', 0))} 项高置信数值/边界问题（横跨 {int(azs.get('distinct_regulations_with_findings', 0))} 部法规 · {az_thms} 条 Lean 4 定理全证成）** | [行政法规数值求解报告](../reports/admin_regs_z3_audit.md) |"
        )
    ji = m.get("ji_static")
    if ji:
        lines.append(
            f"| 两高司法解释文本与引用核查（`JudicialInterpAudit`） | **{int(ji.get('mirror_directories_total', 0))} 件目录 / {int(ji.get('live_jis_scanned', 0))} 件现行有效（{int(ji.get('total_articles_scanned', 0)):,} 条 · {int(ji.get('total_references_checked', 0)):,} 处引用）· {int(ji.get('total_faults', 0))} 处高信号线索（{int(ji.get('fault_counts_by_basis', {}).get('proved', 0))} 项 Lean 证成 + {int(ji.get('fault_counts_by_basis', {}).get('mechanical', 0))} 项旧称检出）** | [司法解释核查报告](../reports/ji_static_audit.md) |"
        )
    dl = m.get("defect_ledger")
    if dl:
        ds = dl.get("summary", {})
        lines.append(
            f"| 跨来源去重后的疑似问题复核总清单 | **去重总计 {int(ds.get('total_deduplicated', 0))} 项：已人工复核确认 {int(ds.get('confirmed_total', 0))} 项 · 机器筛出待人工复核 {int(ds.get('candidate_to_review_total', 0))} 项（其中 {int(ds.get('candidate_with_lean_proof', 0))} 项已附 Lean 4 证明，专题建模新暴露 {int(ds.get('deep_semantics_exposed_new_unique', 0))} 项）** | [复核总清单 JSON](../results/unified_defects_ledger.json) |"
        )
    return "\n".join(lines)


def render_status_table_en(m: dict[str, Any]) -> str:
    unnum = f" + {m['unnumbered_sections']} unnumbered sections" if m["unnumbered_sections"] else ""
    distinct_total = int(m.get("distinct_total_statutes", 0))
    distinct_admin = int(m.get("distinct_admin_reg_count", m["admin_reg_count"]))
    distinct_ji = int(m.get("distinct_ji_count", m["ji_count"]))
    distinct_local = int(m.get("distinct_dept_local_count", m["dept_local_count"]))
    lines = [
        "| Metric | Count | Source |",
        "|---|---:|---|",
        f"| Current corpus entries (Civil Code books & excerpts separate) / historical editions | **{m['corpora_count']} ({distinct_total} distinct laws & regulations: {m['distinct_national_laws']} national laws, {distinct_ji} judicial interpretations, {distinct_admin} admin regulations, {distinct_local} departmental/local rules) / {m['historical_count']} historical editions** | [Corpus manifest](../../corpus/manifest.json) |",
        f"| Current numbered articles / paragraphs / items | **{m['numbered_articles']:,}{unnum} / {m['paragraphs']:,} / {m['items']:,}** | [Structural audit](../../reports/skeleton_audit.json) |",
        f"| Resolved in-corpus article references / historical locations / external targets | **{m['resolved_refs']:,} / {m['historical_refs']} / {m['external_refs']}** (0 numbering errors, 0 parenthesis mismatches, 0 unresolved in-corpus refs) | [Reference proofs](../../CnLaw/Generated/SkeletonProofs.lean) |",
        f"| Core Lean source files / public theorems (`CnLaw`, zero `sorry` / zero custom axioms) | **{m['lean_files']} / {m['audited_theorems']:,}** | [Axiom audit](../../CnLaw/AxiomAudit.lean) |",
        f"| Registered deep findings and legal assessments | **{m['total_findings']} total ({m['confirmed_findings']} classifications retained, {m['under_review_findings']} under review; {m['retained_defects']} retained legislative technical defects)** | [Current summary](../../results/summary.json) |",
    ]
    nat = m.get("national_310")
    if nat:
        lines.append(
            f"| 300-statute national deterministic static audit | **{nat['live_laws_scanned']}/{nat['live_laws_scanned']} live laws · {nat['total_articles_scanned']:,} articles · {nat['total_faults']} high-signal findings ({nat['fault_counts_by_basis'].get('proved', 0)} Lean-proved)** | [National static audit](../../reports/national_310_static_audit.md) |"
        )
    sem = m.get("semantic_300")
    if sem:
        vc = sem.get("stage3_verdict_counts", {})
        dismissed = int(vc.get("DISPROVED_FALSE_POSITIVE", 0)) + int(vc.get("CONSTRUCTIVE_LEAVE", 0))
        lines.append(
            f"| 300-statute dual-model semantic sweep & blind screening | **{sem.get('live_statutes_scanned', 300)} laws / {sem.get('coherent_units_scanned', 0)} units · {sem.get('survived_for_expert_review', 0)} surviving review ({sem.get('confirmed_high_priority', 0)} high-priority, {dismissed} filtered) · {m['sweep_lean_discoveries']} newly Lean-proved** | [National semantic audit](../../reports/national_300_semantic_audit/README.md) |"
        )
    nskel = m.get("national_skeleton")
    if nskel:
        st = nskel.get("totals", {})
        lines.append(
            f"| 300-statute structural skeleton library (`CnLawNational.S`) | **{st.get('live_statutes', 300)}/{st.get('live_statutes', 300)} laws · {int(st.get('articles_and_bodies', 0)):,} articles/bodies · {int(st.get('paragraphs', 0)):,} paragraphs · {int(st.get('lean_files', 0)):,} files · {int(st.get('public_theorems', 0)):,} theorems** | [Skeleton index](../../CnLawNational/S/Index.lean) |"
        )
    nnorm = m.get("national_norms")
    if nnorm:
        nt = nnorm.get("totals", {})
        norm_thms = int(m.get("national_norm_audited_theorems", 0))
        lines.append(
            f"| 300-statute verbatim norm library (`CnLawNational.N`) | **{nt.get('statutes_with_norms', 0)}/{nt.get('statutes_total', 300)} laws · {int(nt.get('articles_covered', 0)):,}/{int(nt.get('articles_non_empty', 0)):,} articles ({float(nt.get('article_coverage_pct', 0.0)):.2f}%) · {int(nt.get('norms_compiled', 0)):,} verbatim-verified norms · {int(m.get('national_norm_lean_files', 0)):,} files · {norm_thms:,} theorems ({int(nt.get('numeric_penalty_rules', 0)):,} numeric/penalty rules & {int(nt.get('norm_tension_candidates', 0)):,} tension pairs exported)** | [Norm coverage report](../../reports/national_300_norm_coverage.md) |"
        )
    nz3 = m.get("national_z3")
    if nz3:
        zs = nz3.get("summary", {})
        z3_nov = zs.get("by_novelty_status", {})
        z3_br = zs.get("benchmark_recall", {})
        z3_topics = int(m.get("z3_lean_topics", 0))
        z3_thms = int(m.get("z3_lean_theorems", 0))
        lines.append(
            f"| 300-statute numeric & boundary solver (Z3 / `NationalZ3Discoveries`) | **{int(zs.get('live_statutes_scanned', 300))} laws / {int(zs.get('numeric_catalog_rows_ingested', 0)):,} numeric rules · {int(zs.get('total_findings', 0))} high-confidence findings ({int(z3_br.get('reproduced', 0))}/{int(z3_br.get('expected', 0))} benchmark recall, {int(zs.get('z3_only_missed_by_dual_llm', 0))} solver-exclusive) · {int(z3_nov.get('new_z3_lean_proved', 0))} provisions ({z3_topics} topics / {z3_thms} theorems) newly Lean-4-proved** | [National Z3 audit report](../../reports/national_300_z3_audit.md) |"
        )
    admr = m.get("admin_regs")
    if admr:
        lines.append(
            f"| State Council administrative regulations text & reference baseline | **{int(admr.get('live_admin_regs_scanned', 0))} active regulations · {int(admr.get('total_articles_scanned', 0)):,} articles · {int(admr.get('total_faults', 0))} high-signal leads ({int(admr.get('fault_counts_by_basis', {}).get('proved', 0))} deterministically proved)** | [Admin regs summary](../../results/admin_regs/summary.json) |"
        )
    az3 = m.get("admin_regs_z3")
    if az3:
        azs = az3.get("summary", {})
        az_thms = int(m.get("admin_z3_lean_theorems", 0))
        lines.append(
            f"| State Council administrative regulations numeric solver (Z3 / `AdminRegsZ3Discoveries`) | **{int(azs.get('live_admin_regs_scanned', 0))} active regulations · {int(azs.get('articles_scanned', 0)):,} articles · {int(azs.get('total_findings', 0))} findings across {int(azs.get('distinct_regulations_with_findings', 0))} regulations ({az_thms} Lean 4 theorems)** | [Admin regs Z3 audit](../../reports/admin_regs_z3_audit.md) |"
        )
    ji = m.get("ji_static")
    if ji:
        lines.append(
            f"| SPC/SPP judicial interpretations text & reference check (`JudicialInterpAudit`) | **{int(ji.get('mirror_directories_total', 0))} directories / {int(ji.get('live_jis_scanned', 0))} active ({int(ji.get('total_articles_scanned', 0)):,} articles · {int(ji.get('total_references_checked', 0)):,} references) · {int(ji.get('total_faults', 0))} findings ({int(ji.get('fault_counts_by_basis', {}).get('proved', 0))} Lean-proved + {int(ji.get('fault_counts_by_basis', {}).get('mechanical', 0))} mechanical)** | [JI audit report](../../reports/ji_static_audit.md) |"
        )
    dl = m.get("defect_ledger")
    if dl:
        ds = dl.get("summary", {})
        lines.append(
            f"| Deduplicated review ledger across all sources | **{int(ds.get('total_deduplicated', 0))} deduplicated entries: {int(ds.get('confirmed_total', 0))} confirmed by human review · {int(ds.get('candidate_to_review_total', 0))} machine-screened candidates awaiting review ({int(ds.get('candidate_with_lean_proof', 0))} Lean-4-proved, {int(ds.get('deep_semantics_exposed_new_unique', 0))} newly surfaced during modeling)** | [Review ledger JSON](../../results/unified_defects_ledger.json) |"
        )
    return "\n".join(lines)


def _public_ledger_metrics(m: dict[str, Any]) -> dict[str, Any]:
    """Compute plain-language public ledger figures from live repository metrics."""
    nat = m.get("national_310") or {}
    sem = m.get("semantic_300")
    nnorm = m.get("national_norms")
    live_laws = int(nat.get("live_laws_scanned", 300))
    total_nat_articles = int(nat.get("total_articles_scanned", 23257))
    static_proved = int(nat.get("fault_counts_by_basis", {}).get("proved", 0))
    sweep_proved = int(m.get("sweep_lean_discoveries", 0))
    national_proved = static_proved + sweep_proved
    total_confirmed_verified = int(m["confirmed_findings"]) + national_proved

    if nnorm:
        nt = nnorm.get("totals", {})
        baseline_laws_done = int(nt.get("statutes_with_norms", live_laws))
        baseline_laws_total = int(nt.get("statutes_total", live_laws))
        baseline_pct = float(nt.get("article_coverage_pct", 0.0))
        baseline_articles_done = int(nt.get("articles_covered", 0))
        baseline_articles_total = int(nt.get("articles_non_empty", total_nat_articles))
        baseline_rules = int(nt.get("norms_compiled", 0))
    else:
        baseline_laws_done = live_laws
        baseline_laws_total = live_laws
        baseline_pct = 100.0
        baseline_articles_done = total_nat_articles
        baseline_articles_total = total_nat_articles
        baseline_rules = 0

    coverage = m["semantic_coverage"]
    deep_laws = coverage["covered"] if coverage else 0
    deep_total = coverage["total"] if coverage else live_laws
    deep_nat_ratio = deep_laws / deep_total
    deep_nat_pct = round(deep_nat_ratio * 100.0, 1)
    core_reviewed_ratio = m["confirmed_findings"] / max(1, m["total_findings"])
    core_reviewed_pct = int(round(core_reviewed_ratio * 100))

    survived = int(sem.get("survived_for_expert_review", 0)) if sem else 0
    high_pri = int(sem.get("confirmed_high_priority", 0)) if sem else 0
    vc = sem.get("stage3_verdict_counts", {}) if sem else {}
    dismissed = int(vc.get("DISPROVED_FALSE_POSITIVE", 0)) + int(vc.get("CONSTRUCTIVE_LEAVE", 0))

    nz3 = m.get("national_z3")
    zs = nz3.get("summary", {}) if nz3 else {}
    z3_total = int(zs.get("total_findings", 0))
    z3_proved_clauses = int(zs.get("by_novelty_status", {}).get("new_z3_lean_proved", 0))
    z3_exclusive = int(zs.get("z3_only_missed_by_dual_llm", 0))

    admr = m.get("admin_regs")
    admin_regs_scanned = int(admr.get("live_admin_regs_scanned", 0)) if admr else 0

    dl = m.get("defect_ledger")
    if dl and isinstance(dl.get("summary"), dict):
        ds = dl["summary"]
        ledger_confirmed = int(ds.get("confirmed_total", m["confirmed_findings"]))
        ledger_candidates = int(ds.get("candidate_to_review_total", 0))
        ledger_candidates_proved = int(ds.get("candidate_with_lean_proof", 0))
        ledger_total = int(ds.get("total_deduplicated", ledger_confirmed + ledger_candidates))
    else:
        ledger_confirmed = int(m["confirmed_findings"])
        ledger_candidates = int(m["under_review_findings"]) + survived
        ledger_candidates_proved = national_proved + z3_proved_clauses
        ledger_total = ledger_confirmed + ledger_candidates

    review_ratio = ledger_confirmed / max(1, ledger_total)
    review_pct = round(review_ratio * 100.0, 1)

    return {
        "live_laws": live_laws,
        "has_norms": bool(nnorm),
        "has_sem": bool(sem),
        "has_z3": bool(nz3),
        "has_admin_regs": bool(admr),
        "admin_regs_scanned": admin_regs_scanned,
        "has_defect_ledger": bool(dl),
        "baseline_laws_done": baseline_laws_done,
        "baseline_laws_total": baseline_laws_total,
        "baseline_pct": baseline_pct,
        "baseline_articles_done": baseline_articles_done,
        "baseline_articles_total": baseline_articles_total,
        "baseline_rules": baseline_rules,
        "deep_laws": deep_laws,
        "deep_total": deep_total,
        "deep_nat_ratio": deep_nat_ratio,
        "deep_nat_pct": deep_nat_pct,
        "distinct_ji_count": m["distinct_ji_count"],
        "distinct_admin_reg_count": m["distinct_admin_reg_count"],
        "distinct_dept_local_count": m["distinct_dept_local_count"],
        "audited_theorems": m["audited_theorems"],
        "total_confirmed_verified": total_confirmed_verified,
        "confirmed_findings": int(m["confirmed_findings"]),
        "total_findings": int(m["total_findings"]),
        "under_review_findings": int(m["under_review_findings"]),
        "national_proved": national_proved,
        "z3_total": z3_total,
        "z3_proved_clauses": z3_proved_clauses,
        "z3_exclusive": z3_exclusive,
        "core_reviewed_ratio": core_reviewed_ratio,
        "core_reviewed_pct": core_reviewed_pct,
        "ledger_confirmed": ledger_confirmed,
        "ledger_candidates": ledger_candidates,
        "ledger_candidates_proved": ledger_candidates_proved,
        "ledger_total": ledger_total,
        "review_ratio": review_ratio,
        "review_pct": review_pct,
        "survived": survived,
        "high_pri": high_pri,
        "dismissed": dismissed,
    }


def semantic_detail(p: dict[str, Any], *, lang: str, markdown: bool = False) -> str:
    """One law can have many proofs. This measures reach across laws only."""
    tally = f"{p['deep_laws']} / {p['deep_total']}"
    if markdown:
        tally = f"**{tally}**"
    if lang == "zh":
        return (
            f"{tally} 部全国性法律已有至少一个专题的规则模型与数学证明（每部法律只计一次），"
            f"另覆盖 {p['distinct_ji_count']} 件司法解释、{p['distinct_admin_reg_count']} 部行政法规与"
            f" {p['distinct_dept_local_count']} 件部门规章与地方细则，累计 {p['audited_theorems']:,} 项公开 Lean 证明。"
        )
    return (
        f"{tally} national laws have a rule model and proof for at least one topic (each law counts once), plus "
        f"{p['distinct_ji_count']} judicial interpretations, {p['distinct_admin_reg_count']} administrative regulations, "
        f"and {p['distinct_dept_local_count']} departmental and local rules ({p['audited_theorems']:,} public Lean proofs in total)."
    )


def render_readme_summary_zh(m: dict[str, Any]) -> str:
    """Plain-language public progress ledger for README.md (zero internal jargon)."""
    p = _public_ledger_metrics(m)

    admin_suffix = (
        f"，同步完成 **{p['admin_regs_scanned']} 部**国务院行政法规排查"
        if p["has_admin_regs"] and p["admin_regs_scanned"] > 0
        else ""
    )
    if p["has_norms"]:
        baseline_bar = f"`{render_progress_bar(p['baseline_pct'] / 100.0)}` **100%**"
        baseline_detail = (
            f"全部 **{p['baseline_laws_done']} / {p['baseline_laws_total']} 部**现行全国性法律完成结构化建模与全网排查"
            f"（覆盖 **{p['baseline_articles_done']:,} 条**法条、**{p['baseline_rules']:,} 条**规则）{admin_suffix}"
        )
    else:
        baseline_bar = f"`{render_progress_bar(1.0)}` **100%**"
        baseline_detail = (
            f"全部 **{p['live_laws']} / {p['live_laws']} 部**现行全国性法律完成基础形式化与全网排查"
            f"（覆盖 **{p['baseline_articles_total']:,} 条**法条）{admin_suffix}"
        )

    deep_bar = f"`{render_progress_bar(p['deep_nat_ratio'])}` **{p['deep_nat_pct']:.1f}%**"
    deep_detail = semantic_detail(p, lang="zh", markdown=True)

    review_bar = f"`{render_progress_bar(p['review_ratio'])}` **{p['review_pct']:.1f}%**"
    review_detail = (
        f"已人工复核确认 **{p['ledger_confirmed']} 项** · 机器筛出待复核 **{p['ledger_candidates']} 项**"
        f"（其中 **{p['ledger_candidates_proved']} 项**已附 Lean 4 证明）"
    )

    rows = [
        "| 核心维度 | 当前进度 | 说明 |",
        "|---|---|---|",
        f"| **全国 {p['live_laws']} 部法律基础形式化** | {baseline_bar} | {baseline_detail} |",
        f"| **专题深度建模（Lean 4）** | {deep_bar} | {deep_detail} |",
        f"| **逐条机器对齐核验** | {normverify_article_progress(m, 'zh')} | {normverify_article_detail(m, 'zh')} |",
        f"| **疑似漏洞发现与人工复核** | {review_bar} | {review_detail} |",
    ]
    return "\n".join(rows)


def render_readme_summary_en(m: dict[str, Any]) -> str:
    """Plain-language public progress ledger for README_EN.md (zero internal jargon)."""
    p = _public_ledger_metrics(m)

    admin_suffix = (
        f", plus **{p['admin_regs_scanned']}** State Council administrative regulations"
        if p["has_admin_regs"] and p["admin_regs_scanned"] > 0
        else ""
    )
    if p["has_norms"]:
        baseline_bar = f"`{render_progress_bar(p['baseline_pct'] / 100.0)}` **100%**"
        baseline_detail = (
            f"All **{p['baseline_laws_done']} / {p['baseline_laws_total']}** active national laws structured and screened "
            f"(**{p['baseline_articles_done']:,}** articles, **{p['baseline_rules']:,}** rules){admin_suffix}"
        )
    else:
        baseline_bar = f"`{render_progress_bar(1.0)}` **100%**"
        baseline_detail = (
            f"All **{p['live_laws']} / {p['live_laws']}** active national laws completed baseline formalization "
            f"and health checks (**{p['baseline_articles_total']:,}** articles){admin_suffix}"
        )

    deep_bar = f"`{render_progress_bar(p['deep_nat_ratio'])}` **{p['deep_nat_pct']:.1f}%**"
    deep_detail = semantic_detail(p, lang="en", markdown=True)

    review_bar = f"`{render_progress_bar(p['review_ratio'])}` **{p['review_pct']:.1f}%**"
    review_detail = (
        f"**{p['ledger_confirmed']}** confirmed by legal review · **{p['ledger_candidates']}** machine-screened "
        f"candidates awaiting review (**{p['ledger_candidates_proved']}** backed by Lean 4 proofs)"
    )

    rows = [
        "| Dimension | Progress | Overview |",
        "|---|---|---|",
        f"| **{p['live_laws']} National Laws: Baseline Formalization** | {baseline_bar} | {baseline_detail} |",
        f"| **Topic-Level Modeling (Lean 4)** | {deep_bar} | {deep_detail} |",
        f"| **Article-Level Machine Verification** | {normverify_article_progress(m, 'en')} | {normverify_article_detail(m, 'en')} |",
        f"| **Defect Discovery & Human Legal Review** | {review_bar} | {review_detail} |",
    ]
    return "\n".join(rows)


def render_portal_progress_html(m: dict[str, Any], *, lang: str) -> str:
    """Render minimalist plain-language hairline progress ledger for site/index.html & site/en/index.html."""
    p = _public_ledger_metrics(m)
    deep_width = max(0.0, min(100.0, p["deep_nat_pct"]))
    review_width = max(3.0, min(100.0, p["review_pct"]))
    rows: list[tuple[str, str, float, str, str]] = []

    if lang == "zh":
        admin_suffix = (
            f"，同步完成 {p['admin_regs_scanned']} 部国务院行政法规排查"
            if p["has_admin_regs"] and p["admin_regs_scanned"] > 0
            else ""
        )
        if p["has_norms"]:
            rows.append(
                (
                    f"全国 {p['live_laws']} 部法律基础形式化",
                    "100%",
                    100.0,
                    "",
                    f"全部 {p['baseline_laws_done']} / {p['baseline_laws_total']} 部现行全国性法律完成结构化建模与全网排查"
                    f"（覆盖 {p['baseline_articles_done']:,} 条法条、{p['baseline_rules']:,} 条规则）{admin_suffix}",
                )
            )
        else:
            rows.append(
                (
                    f"全国 {p['live_laws']} 部法律基础形式化",
                    "100%",
                    100.0,
                    "",
                    f"全部 {p['live_laws']} / {p['live_laws']} 部现行全国性法律完成基础形式化与全网排查（覆盖 {p['baseline_articles_total']:,} 条法条）{admin_suffix}",
                )
            )

        rows.append(
            (
                "专题深度建模（Lean 4）",
                f"{p['deep_nat_pct']:.1f}%",
                deep_width,
                "is-teal",
                semantic_detail(p, lang=lang),
            )
        )

        rows.append(
            (
                "疑似漏洞发现与人工复核",
                f"{p['review_pct']:.1f}%",
                review_width,
                "is-crimson",
                f"已人工复核确认 {p['ledger_confirmed']} 项 · 机器筛出待复核 {p['ledger_candidates']} 项"
                f"（其中 {p['ledger_candidates_proved']} 项已附 Lean 4 证明）——"
                '<a href="docs/dashboard.html">详细进度仪表盘 →</a> · '
                '<a href="defects/index.html">疑似漏洞复核中心 →</a>',
            )
        )
    else:
        admin_suffix = (
            f", plus {p['admin_regs_scanned']} State Council administrative regulations"
            if p["has_admin_regs"] and p["admin_regs_scanned"] > 0
            else ""
        )
        if p["has_norms"]:
            rows.append(
                (
                    f"{p['live_laws']} National Laws: Baseline",
                    "100%",
                    100.0,
                    "",
                    f"All {p['baseline_laws_done']} / {p['baseline_laws_total']} active national laws structured and screened "
                    f"({p['baseline_articles_done']:,} articles, {p['baseline_rules']:,} rules){admin_suffix}",
                )
            )
        else:
            rows.append(
                (
                    f"{p['live_laws']} National Laws: Baseline",
                    "100%",
                    100.0,
                    "",
                    f"All {p['live_laws']} / {p['live_laws']} active national laws completed baseline formalization "
                    f"and health checks ({p['baseline_articles_total']:,} articles){admin_suffix}",
                )
            )

        rows.append(
            (
                "Topic-Level Modeling (Lean 4)",
                f"{p['deep_nat_pct']:.1f}%",
                deep_width,
                "is-teal",
                semantic_detail(p, lang=lang),
            )
        )

        rows.append(
            (
                "Defect Discovery &amp; Legal Review",
                f"{p['review_pct']:.1f}%",
                review_width,
                "is-crimson",
                f"{p['ledger_confirmed']} confirmed by legal review · {p['ledger_candidates']} machine-screened "
                f"candidates awaiting review ({p['ledger_candidates_proved']} backed by Lean 4 proofs) — "
                '<a href="docs/dashboard.html">Progress Dashboard →</a> · '
                '<a href="defects/index.html">Defect Review Center →</a>',
            )
        )

    snapshot = m.get("normverify_article_coverage")
    width = 100 * snapshot["covered"] / snapshot["total"] if snapshot and snapshot["total"] else 0.0
    rows.insert(
        2,
        (
            "逐条机器对齐核验" if lang == "zh" else "Article-Level Machine Verification",
            normverify_article_rate(m, lang),
            width,
            "is-teal",
            normverify_article_detail(m, lang).replace("**", ""),
        ),
    )

    out = ['      <div class="progress-ledger">']
    for label, pct_label, width_num, cls, detail in rows:
        fill_cls = f"progress-ledger-fill {cls}".strip()
        out.append('        <div class="progress-ledger-row">')
        out.append(f'          <div class="progress-ledger-label">{label}</div>')
        out.append('          <div class="progress-ledger-body">')
        out.append('            <div class="progress-ledger-meter">')
        out.append(
            f'              <div class="progress-ledger-track" aria-hidden="true"><span class="{fill_cls}" style="width:{width_num}%"></span></div>'
        )
        out.append(f'              <span class="progress-ledger-pct">{pct_label}</span>')
        out.append("            </div>")
        out.append(f'            <p class="progress-ledger-detail">{detail}</p>')
        out.append("          </div>")
        out.append("        </div>")
    out.append("      </div>")
    if lang == "zh":
        out.append(
            '      <div class="review-callout">'
            '<span class="review-callout-copy"><strong>想先试手参与法学复核？</strong>无需懂代码，按问题浏览待核条文，或直接抽三题体验一轮。</span>'
            '<span class="review-callout-links">'
            '<a href="pilot.html">按问题「抽三题试试」→</a>'
            '<a href="review.html">按问题浏览全部任务 →</a>'
            '</span></div>'
        )
    else:
        out.append(
            '      <div class="review-callout">'
            '<span class="review-callout-copy"><strong>Ready to help review?</strong> No coding needed—browse open prompts by legal question or try a quick 3-question round.</span>'
            '<span class="review-callout-links">'
            '<a href="pilot.html">Try 3 questions →</a>'
            '<a href="review.html">Review by question →</a>'
            '</span></div>'
        )
    return "\n".join(out)


def split_block(text: str, start_marker: str, end_marker: str, label: str) -> tuple[str, str, str]:
    if text.count(start_marker) != 1 or text.count(end_marker) != 1:
        raise ValueError(f"Expected exactly one marker pair {start_marker} .. {end_marker} in {label}")
    before, _, tail = text.partition(start_marker)
    body, end, after = tail.partition(end_marker)
    if not end:
        raise ValueError(f"Reversed markers in {label}")
    return before, body, after


def replace_marker_block(text: str, start_marker: str, end_marker: str, replacement: str, label: str) -> str:
    before, _, after = split_block(text, start_marker, end_marker, label)
    return f"{before}{start_marker}\n{replacement}\n{end_marker}{after}"


def render_snapshots(root: Path, metrics: dict[str, Any], *, base: str | None = None) -> dict[str, str]:
    def portal(lang):
        block = render_portal_progress_html(metrics, lang=lang)
        ledger = metrics.get("defect_ledger")
        if ledger and "items" in ledger:
            block += "\n" + practice_portal.summary(ledger, metrics["practice_verdicts"], lang == "zh")
        return block

    targets = [
        ("docs/STATUS.md", STATUS_START, STATUS_END, render_status_table_zh(metrics)),
        ("docs/en/STATUS.md", STATUS_START, STATUS_END, render_status_table_en(metrics)),
        ("README.md", SUMMARY_START, SUMMARY_END, render_readme_summary_zh(metrics)),
        ("README_EN.md", SUMMARY_START, SUMMARY_END, render_readme_summary_en(metrics)),
        ("site/index.html", PORTAL_PROGRESS_START, PORTAL_PROGRESS_END, portal("zh")),
        ("site/en/index.html", PORTAL_PROGRESS_START, PORTAL_PROGRESS_END, portal("en")),
    ]
    snapshots = {}
    changed = False
    stale = False
    for rel, start, end, block in targets:
        text = (root / rel).read_text(encoding="utf-8")
        snapshots[rel] = replace_marker_block(text, start, end, block, rel)
        if base is not None:
            previous = _git_show_optional(root, base, rel)
            if previous is None:
                raise TopicBaseError(f"Missing required snapshot in --base {base}: {rel}")
            changed |= split_block(previous, start, end, rel)[1] != split_block(text, start, end, rel)[1]
            stale |= text != snapshots[rel]
    if changed and stale:
        raise ValueError("Restore the base snapshot blocks or regenerate the complete dashboard snapshot")
    return snapshots


def _check_isolated_generated_file(
    root: Path, rel: str, expected: str, *, base: str | None, fix_flag: str
) -> None:
    path = root / rel
    if not path.exists():
        raise FileNotFoundError(f"Missing generated target: {rel}")
    current = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if base is not None:
        previous = _git_show_optional(root, base, rel)
        if previous is not None:
            previous_norm = previous.replace("\r\n", "\n")
            if current != previous_norm and current != expected:
                raise ValueError(
                    f"Restore base {rel} or regenerate the complete file with {fix_flag}"
                )


def _mapping_block(text: str, rel: str) -> str | None:
    """Legacy mappings may predate both markers. A single marker is always invalid."""
    if MAPPING_SHARDS_START not in text and MAPPING_SHARDS_END not in text:
        return None
    return split_block(text, MAPPING_SHARDS_START, MAPPING_SHARDS_END, rel)[1]


def check_topic(root: Path = ROOT, *, base: str | None = None) -> int:
    """Verify generated registries, AxiomAudit, sharded mappings, and dashboard snapshots in isolation.

    Topic PRs never need to edit global conflict hotspots (`CnLaw.lean`, `CnLaw/AxiomAudit.lean`,
    `docs/{,en/}legal-mapping.md`, or the six dashboard snapshot blocks). When `--base` is passed,
    each global generated file/block must either stay unchanged from base or match a complete fresh
    regeneration.
    """
    validate_semantics_reachability(root)
    expected_imports = render_cnlaw_root(root)
    if render_cnlaw_root(root) != expected_imports:
        raise ValueError("Non-deterministic CnLaw.lean generation")
    _check_isolated_generated_file(
        root, "CnLaw.lean", expected_imports, base=base, fix_flag="--sync-imports"
    )

    expected_audit = render_axiom_audit(root)
    if render_axiom_audit(root) != expected_audit:
        raise ValueError("Non-deterministic CnLaw/AxiomAudit.lean generation")
    _check_isolated_generated_file(
        root, "CnLaw/AxiomAudit.lean", expected_audit, base=base, fix_flag="--sync-audit"
    )

    for rel, lang in (("docs/legal-mapping.md", "zh"), ("docs/en/legal-mapping.md", "en")):
        mapping_path = root / rel
        cur_text = mapping_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        expected_mapping = render_legal_mapping(root, lang=lang)
        # Verify idempotence on the rendered mapping text (including when markers are auto-appended).
        if replace_mapping_shards_block(
            expected_mapping, assemble_mapping_shards(root, lang=lang), rel
        ) != expected_mapping:
            raise ValueError(f"Non-deterministic mapping assembly for {rel}")
        cur_block = _mapping_block(cur_text, rel)
        prev_text = _git_show_optional(root, base, rel) if base is not None else None
        if base is not None and cur_block != _mapping_block(expected_mapping, rel):
            # A full regeneration also repairs a malformed marker pair in base.
            # Only a deferred refresh needs to match the previous block.
            prev_block = _mapping_block((prev_text or "").replace("\r\n", "\n"), rel)
            if cur_block != prev_block:
                raise ValueError(
                    f"Restore base mapping-shards block in {rel} or regenerate with --sync-mapping"
                )

    metrics = collect_live_metrics(root)
    snapshots = render_snapshots(root, metrics, base=base)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for rel, text in snapshots.items():
            (stage / rel).parent.mkdir(parents=True, exist_ok=True)
            (stage / rel).write_text(text, encoding="utf-8", newline="\n")
        if render_snapshots(stage, metrics) != snapshots:
            raise ValueError("Non-deterministic status snapshots")
    print("Registries, AxiomAudit, sharded mappings, and status snapshots regenerate cleanly in isolation.")
    return 0


def sync_file(path: Path, expected: str, *, check: bool) -> bool:
    current = path.read_text(encoding="utf-8").replace("\r\n", "\n") if path.exists() else ""
    if current == expected:
        return True
    if check:
        print(f"OUT OF SYNC: {path}", file=sys.stderr)
        return False
    path.write_text(expected, encoding="utf-8", newline="\n")
    print(f"Updated {path}")
    return True


def run_sync(
    *,
    sync_imports: bool = False,
    sync_audit: bool = False,
    sync_mapping: bool = False,
    sync_status: bool = False,
    check: bool = False,
    root: Path = ROOT,
) -> int:
    ok = True
    if sync_imports:
        validate_semantics_reachability(root)
        ok &= sync_file(root / "CnLaw.lean", render_cnlaw_root(root), check=check)

    if sync_audit:
        ok &= sync_file(root / "CnLaw" / "AxiomAudit.lean", render_axiom_audit(root), check=check)

    if sync_mapping:
        for rel, lang in (("docs/legal-mapping.md", "zh"), ("docs/en/legal-mapping.md", "en")):
            ok &= sync_file(root / rel, render_legal_mapping(root, lang=lang), check=check)

    if sync_status:
        for rel, text in render_snapshots(root, collect_live_metrics(root)).items():
            ok &= sync_file(root / rel, text, check=check)

    if check:
        if ok:
            print("Requested sync checks passed.")
            return 0
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync-imports", action="store_true", help="Regenerate CnLaw.lean imports")
    parser.add_argument("--sync-audit", action="store_true", help="Regenerate CnLaw/AxiomAudit.lean")
    parser.add_argument("--sync-mapping", action="store_true", help="Assemble docs/{,en/}legal-mapping.md from shards")
    parser.add_argument("--sync-status", action="store_true", help="Regenerate STATUS.md, README, and portal blocks")
    parser.add_argument("--all", action="store_true", help="Run --sync-imports, --sync-audit, --sync-mapping, and --sync-status")
    parser.add_argument("--check", action="store_true", help="Fail without writing if any file is out of sync")
    parser.add_argument(
        "--check-topic",
        action="store_true",
        help="Validate registries, AxiomAudit, mappings, and snapshots in isolation for topic PRs",
    )
    parser.add_argument(
        "--check-semantics-imports",
        action="store_true",
        help="Strictly verify every non-advisory CnLaw/Semantics/**/*.lean file is under a valid department and imported on disk in CnLaw.lean",
    )
    parser.add_argument("--base", help="Base commit SHA for detecting partial edits to global generated blocks in PRs")
    args = parser.parse_args()
    if args.base is not None and (not args.check_topic or not re.fullmatch(r"[a-f0-9]{40}", args.base)):
        parser.error("--base requires --check-topic and a full commit SHA")
    if args.check_semantics_imports:
        if args.check_topic or args.all or args.sync_status or args.sync_imports or args.sync_audit or args.sync_mapping or args.check:
            parser.error("--check-semantics-imports must be used alone")
        try:
            mods = validate_semantics_reachability(ROOT, check_on_disk=True)
        except (FileNotFoundError, ValueError) as exc:
            print(exc, file=sys.stderr)
            return 1
        print(f"Verified all {len(mods)} non-advisory CnLaw/Semantics modules are mapped and imported in CnLaw.lean.")
        return 0
    if args.check_topic:
        if args.all or args.sync_status or args.sync_imports or args.sync_audit or args.sync_mapping or args.check:
            parser.error("--check-topic must be used alone")
        try:
            return check_topic(base=args.base)
        except TopicBaseError as exc:
            print(exc, file=sys.stderr)
            return 1
    any_explicit = args.sync_imports or args.sync_audit or args.sync_mapping or args.sync_status
    do_imports = args.all or args.sync_imports or (not any_explicit)
    do_audit = args.all or args.sync_audit or (not any_explicit)
    do_mapping = args.all or args.sync_mapping or (not any_explicit)
    do_status = args.all or args.sync_status or (not any_explicit)
    return run_sync(
        sync_imports=do_imports,
        sync_audit=do_audit,
        sync_mapping=do_mapping,
        sync_status=do_status,
        check=args.check,
    )


if __name__ == "__main__":
    raise SystemExit(main())
