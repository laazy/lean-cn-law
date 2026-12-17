#!/usr/bin/env python3
"""离线查询数值与罚则目录，按内容及固定版本回查来源。只向标准输出写 JSON。

  python3 scripts/numeric_rule_trace.py --law-id cn_03_002 --article 51 --para 1
  python3 scripts/numeric_rule_trace.py --rule-id <上次返回的完整标识>
  python3 scripts/numeric_rule_trace.py --check

rule_id 为版本信息和完整目录记录的 SHA-256。保留字符串及数组顺序，忽略
JSON 键序、格式、输入行号和盘点日期。完全重复的记录共用标识，catalog_lines
列出全部行号。可选 scope 为字符串（可空），缺省与显式空字符串不同，均保留原记录。
source_file 和 article_line 来自全国库 Sec，指向固定镜像内的
文件与条文或正文起始行。quote 沿用目录引文，工具不重新校勘原文或判定法律效果。
目录没有逐行版本号，批次按编译覆盖报告的镜像提交、基准日及行数核对。
目录行异常或查询无命中时输出 diagnostics，来源证据不可用时向 stderr 报错，
均返回 1。--check 按法律、条、款、类型统计含多条不同规则的组。
"""

import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys

from build_national_skeleton import DEPT_MAP, lean_str
from dated_references import day_key
from norm_batch import KINDS, Rejection, array, fields, integer, string, unique_object
from parsers import parse_article_label

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "results/national_300_norms/numeric_penalty_catalog.jsonl"
INDEX = ROOT / "reports/national_300_skeleton_index.json"
COVERAGE = ROOT / "reports/national_300_norm_coverage.json"
ARTICLE = re.compile(r"0|[1-9][0-9]*(?:_[1-9][0-9]*)?")
TEXT = ("law_id", "title_zh", "department", "article", "kind", "who", "what", "quote")
# The single-line Sec form emitted by build_national_skeleton.format_sec_def.
SEC = re.compile(
    r'def s_([0-9_]+) : Sec := ⟨"([^"]+)", "([^"]+)", ([0-9]+), \.inForce, '
    r'\[([^\]]*)\], \[[^\]]*\], "([^"]+)", ([1-9][0-9]*), ([0-9]+), \[.*\]⟩'
)
PARA = re.compile(r'\("([1-9][0-9]*)", \.inForce\)')
STRING = re.compile(r'"(?:[^"\\\r\n]|\\[^\r\n])*"')
TOKEN = re.compile(r"""--|/-|["'`«»]""")
COMMENT = re.compile(r"/-|-/")
IMPORT = re.compile(r"import[ \t]+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)")


def source_lines(path):
    # Re-read on every call. Only identical source text may share a parse.
    # Callers concatenate shards by mutating the returned list.
    return list(_source_lines(path, path.read_text(encoding="utf-8")))


@lru_cache(maxsize=512)
def _source_lines(path, source):
    """Read generated source, preserving literals and separating comment tokens.

    Like semantic_coverage's restricted reader, this is not a general Lean
    lexer: only the generator's ordinary single-line strings are supported.
    Reject other literal forms instead of reading their contents as evidence.
    """
    out, pos, previous = [], 0, ""
    while pos < len(source):
        # Copy the ordinary span at once. Keep the last non-space character
        # across comments so raw and interpolated literals still fail closed.
        token = TOKEN.search(source, pos)
        if token is None:
            out.append(source[pos:])
            break
        if token.start() > pos:
            plain = source[pos:token.start()]
            out.append(plain)
            if stripped := plain.rstrip():
                previous = stripped[-1]
            pos = token.start()
        if token[0] == "--":
            end = source.find("\n", pos)
            out.append(" ")
            pos = len(source) if end < 0 else end
            continue
        if token[0] == "/-":
            start, depth = pos, 1
            pos += 2
            while depth:
                token = COMMENT.search(source, pos)
                if token is None:
                    raise ValueError(f"{path}: unterminated block comment")
                depth += 1 if token[0] == "/-" else -1
                pos = token.end()
            out.append(" " + "\n" * source[start:pos].count("\n"))
            continue
        char = source[pos]
        if char == '"':
            # Raw/interpolated strings and character literals need a different
            # grammar; none is emitted by build_national_skeleton.
            if (previous in ("#", "!", "'") or
                    (pos and (source[pos - 1].isalnum() or source[pos - 1] in "_'"))):
                raise ValueError(f"{path}: unsupported generated literal")
            literal = STRING.match(source, pos)
            if literal is None:
                raise ValueError(f"{path}: unsupported generated string")
            out.append(literal[0])
            pos, previous = literal.end(), '"'
            continue
        if char == "'" and (pos == 0 or not (source[pos - 1].isalnum() or source[pos - 1] in "_'")):
            raise ValueError(f"{path}: unsupported generated literal")
        if char in "`«»":
            raise ValueError(f"{path}: unsupported generated quotation")
        out.append(char)
        if not char.isspace():
            previous = char
        pos += 1
    return tuple(line.strip() for line in "".join(out).split("\n"))


def check_source_file(mirror, article, filename):
    """Use the recorded path, including file-hosted decisions and directory-hosted 全文."""
    path = PurePosixPath(filename)
    if article == "0":
        expected = mirror if mirror.endswith(".md") else mirror + "/全文.md"
        if filename == expected:
            return
    elif (filename == f"{mirror}/{path.name}" and path.suffix == ".md"
          and str(parse_article_label(path.stem)) == article):
        return
    raise ValueError(f"{mirror} {article}: inconsistent source file {filename!r}")


def read_sections(root, meta):
    law, module, mirror = meta["law_id"], meta["module"], meta["mirror_path"]
    dept, code = DEPT_MAP[meta["department"]]
    serial = integer(meta["serial"], 1, "serial")
    if law != f"cn_{code}_{serial:03d}" or module != f"CnLawNational.S.{dept}.S{serial:03d}":
        raise ValueError(f"{law}: inconsistent module or department")
    if any(part in ("", ".", "..") or re.search(r'[\\:\x00-\x1f]', part) for part in mirror.split("/")):
        raise ValueError(f"{law}: invalid mirror_path")
    base = root.joinpath(*module.split("."))
    lines = source_lines(base.with_suffix(".lean"))
    for prefix, field in (("def sha256 : String", "sha256"), ("{ id", "law_id"),
                          ("titleZh", "title_zh"), ("effectiveDate", "effective_date"),
                          ("chinaLawPath", "mirror_path")):
        if f"{prefix} := {lean_str(meta[field])}" not in lines:
            raise ValueError(f"{module}: inconsistent {field}")

    parts = []
    for line in lines:
        if not line:
            continue
        match = IMPORT.fullmatch(line)
        if match is None:
            if re.match(r"import\b", line):
                raise ValueError(f"{module}: unsupported import {line}")
            break  # Only the actual import header can bring in shards.
        name = match[1]
        if name.startswith(f"{module}.Part"):
            parts.append(name[len(module) + 1:])
    if len(parts) != integer(meta["sharded_parts"], 0, "sharded_parts"):
        raise ValueError(f"{module}: inconsistent shard count")
    for number, name in enumerate(parts, 1):
        if name != f"Part{number:03d}":
            raise ValueError(f"{module}: unexpected shard {name}")
        lines.extend(source_lines(base / f"{name}.lean"))

    sections = {}
    for line in lines:
        if not re.match(r"def[ \t]+s_", line):
            continue
        match = SEC.fullmatch(line)
        if not match:
            raise ValueError(f"{module}: unsupported Sec {line[:32]}")
        article, section, owner, number, subs, filename, start, suffix = match.groups()
        key = number if suffix == "0" else f"{number}_{suffix}"
        label = "body" if article == "0" else f"art{article}"
        if not ARTICLE.fullmatch(article) or owner != law or section != f"{law}#{label}" or key != article:
            raise ValueError(f"{module}: inconsistent Sec {article}")
        if article in sections:
            raise ValueError(f"{law} {article}: ambiguous Sec")
        paras = PARA.findall(subs)
        if ", ".join(f'("{p}", .inForce)' for p in paras) != subs or len(set(paras)) != len(paras):
            raise ValueError(f"{law} {article}: invalid or ambiguous paragraphs")
        check_source_file(mirror, article, filename)
        sections[article] = (set(map(int, paras)), filename, int(start))
    if len(sections) != integer(meta["article_count"], 1, "article_count"):
        raise ValueError(f"{module}: inconsistent section count")
    if sum(len(paras) for paras, _, _ in sections.values()) != integer(meta["paragraph_count"], 0, "paragraph_count"):
        raise ValueError(f"{module}: inconsistent paragraph count")
    return sections


def load_sources(index, root=ROOT):
    commit = string(index["pinned_mirror_commit"], "pinned_mirror_commit")
    as_of = string(index["as_of_date"], "as_of_date")
    day_key(as_of)
    pins = source_lines(root / "CnLawNational/S/Index.lean")
    if (not re.fullmatch("[0-9a-f]{40}", commit)
            or f'def pinnedMirrorCommit : String := "{commit}"' not in pins
            or f'def asOfDate : String := "{as_of}"' not in pins):
        raise ValueError("inconsistent national snapshot")
    sources = {}
    for meta in array(index["statutes"], "statutes"):
        for field in ("law_id", "title_zh", "department", "module", "mirror_path", "sha256", "effective_date"):
            string(meta[field], field)
        law = meta["law_id"]
        if law in sources:
            raise ValueError(f"{law}: ambiguous statute in index")
        if not re.fullmatch("[0-9a-f]{64}", meta["sha256"]):
            raise ValueError(f"{law}: invalid sha256")
        day_key(meta["effective_date"])
        edition = {k: meta[k] for k in ("mirror_path", "sha256", "effective_date")}
        edition["pinned_mirror_commit"] = commit
        sources[law] = (meta, edition, as_of, read_sections(root, meta))
    return sources


def locate(rule, sources):
    fields(rule, (*TEXT, "para", "amt", "when", "cond", "exc"), ("scope",), "rule")
    for k in TEXT:
        string(rule[k], k)
    for k in ("amt", "when"):
        string(rule[k], k, allow_empty=True)
    if "scope" in rule:
        string(rule["scope"], "scope", allow_empty=True)
    for k in ("cond", "exc"):
        for value in array(rule[k], k):
            string(value, k)
    para = integer(rule["para"], 1, "para")
    if rule["kind"] not in KINDS:
        raise Rejection("unknown_kind", "kind")
    if rule["law_id"] not in sources:
        raise Rejection("unknown_source", "law_id")
    meta, edition, as_of, sections = sources[rule["law_id"]]
    for k in ("title_zh", "department"):
        if rule[k] != meta[k]:
            raise Rejection("source_mismatch", k)
    if rule["article"] not in sections:
        raise Rejection("unknown_article", "article")
    paras, filename, start = sections[rule["article"]]
    if para not in paras:
        raise Rejection("unknown_paragraph", "para")
    source = dict(edition, as_of_date=as_of, module=meta["module"], source_file=filename, article_line=start)
    return edition, source


def rule_id(rule, edition):
    payload = json.dumps(["cnlaw.numeric.v1", edition, rule], ensure_ascii=False,
                         sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def trace(lines, sources, *, expected_lines=None):
    records, diagnostics = {}, []
    line_no = 0
    for line_no, line in enumerate(lines, 1):
        try:
            rule = json.loads(line, object_pairs_hook=unique_object)
            edition, source = locate(rule, sources)
        except Rejection as exc:
            diagnostics.append(dict(catalog_line=line_no, code=exc.code, field=exc.field))
            continue
        except (ValueError, RecursionError):
            diagnostics.append(dict(catalog_line=line_no, code="invalid_json"))
            continue
        key = rule_id(rule, edition)
        if key in records:
            if records[key]["rule"] != rule:
                raise ValueError(f"ambiguous rule_id {key}")
            records[key]["catalog_lines"].append(line_no)
        else:
            records[key] = dict(rule_id=key, catalog_lines=[line_no], rule=rule, source=source)
    if not records and not diagnostics:
        diagnostics.append(dict(code="empty_catalog"))
    if expected_lines is not None and line_no != expected_lines:
        diagnostics.append(dict(code="catalog_line_count_mismatch", expected=expected_lines, actual=line_no))
    for key, record in records.items():
        if len(record["catalog_lines"]) > 1:
            diagnostics.append(dict(code="duplicate_rule", rule_id=key, catalog_lines=record["catalog_lines"]))
    return records, diagnostics


def trace_export(index, coverage, lines):
    # The catalog has no per-row version. Its compiler publishes the batch pin and size here.
    for field in ("pinned_mirror_commit", "as_of_date"):
        if index[field] != coverage[field]:
            raise ValueError(f"catalog and skeleton disagree on {field}")
    totals = coverage["totals"]
    if integer(totals["statutes_total"], 1, "statutes_total") != len(index["statutes"]):
        raise ValueError("catalog and skeleton disagree on statute count")
    count = integer(totals["numeric_penalty_rules"], 0, "numeric_penalty_rules")
    return trace(lines, load_sources(index), expected_lines=count)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="检查全量目录，只输出核对结果和诊断")
    mode.add_argument("--rule-id", help="按完整标识回查单条规则")
    mode.add_argument("--law-id", help="全国库 law_id，须同时指定 --article")
    parser.add_argument("--article", help="目录条号，例如 51、120_1 或 0（无条号正文）")
    parser.add_argument("--para", type=int, help="指定款号，省略时查整条")
    parser.add_argument("--kind", choices=sorted(KINDS), help="限定规则类型")
    parser.add_argument("--unique", action="store_true", help="要求条款查询唯一命中，多义时保留所有候选并报错")
    args = parser.parse_args(argv)
    if args.law_id is not None:
        if not args.law_id.strip() or not ARTICLE.fullmatch(args.article or ""):
            parser.error("--law-id requires a valid --article")
        if args.para is not None and args.para < 1:
            parser.error("--para must be positive")
    elif args.article is not None or args.para is not None or args.kind or args.unique:
        parser.error("position filters require --law-id")
    if args.rule_id is not None and not re.fullmatch("[0-9a-f]{64}", args.rule_id):
        parser.error("--rule-id requires a full lowercase SHA-256 digest")

    try:
        index = json.loads(INDEX.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        coverage = json.loads(COVERAGE.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        with CATALOG.open("r", encoding="utf-8") as lines:
            records, diagnostics = trace_export(index, coverage, lines)
    except (OSError, KeyError, TypeError, ValueError, RecursionError) as exc:
        parser.exit(1, f"Cannot trace catalog: {exc}\n")
    result = dict(diagnostics=diagnostics)
    if args.check:
        groups = Counter(tuple(r["rule"][k] for k in ("law_id", "article", "para", "kind"))
                         for r in records.values())
        result.update(distinct_rules=len(records), multi_rule_groups=sum(n > 1 for n in groups.values()),
                      rules_in_multi_groups=sum(n for n in groups.values() if n > 1))
    else:
        if args.rule_id:
            matches = [records[args.rule_id]] if args.rule_id in records else []
        else:
            filters = dict(law_id=args.law_id, article=args.article, para=args.para, kind=args.kind)
            matches = [r for r in records.values()
                       if all(v is None or r["rule"][k] == v for k, v in filters.items())]
        result["matches"] = sorted(matches, key=lambda r: r["rule_id"])
        if not matches:
            diagnostics.append(dict(code="not_found"))
        elif args.unique and len(matches) > 1:
            diagnostics.append(dict(code="ambiguous_position"))
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return int(bool(diagnostics))


if __name__ == "__main__":
    raise SystemExit(main())
