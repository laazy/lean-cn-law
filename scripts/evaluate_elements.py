#!/usr/bin/env python3
"""Evaluate paragraph elements against the compiled Layer-2 library.

Check core texts against the local corpus before export or scoring.
With --mirror, verify every scored paragraph against the pinned mirror as well.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

import element_reference as source
from build_national_skeleton import load_live_300_complete
from china_law_mirror import PINNED_COMMIT, verify_pinned_mirror
from numeric_rule_trace import read_sections
from parsers import Paragraph, article_parts
from verify import lean_cmd

ROOT = Path(__file__).resolve().parents[1]
REF = source.SOURCE
INDEX = source.INDEX
COVERAGE = ROOT / "reports/national_300_norm_coverage.json"
OUT = ROOT / "results/element_evaluation"
REPORT = ROOT / "reports/element_evaluation.md"
FIELDS = ("kind", "who", "cond", "exc", "when", "amt")
NAMES = dict(zip(FIELDS, ("规范类型", "主体", "条件", "例外", "时间", "金额及比例")))
KINDS = set("duty prohibition permission power right exemption definition penalty effect procedure purpose other".split())
Key = tuple[str, str, int]

# Read values through Lean. Escapes, module imports and sharding are handled by Lean itself.
EXPORT = """import Lean.Data.Json
import CnLawNational
open CnLaw Lean
def emit (tables : Array (List CnLaw.Item)) : IO Unit := do
  for table in tables do
    for item in table do
      let sec := item.loc.sec
      let rules := item.rules.map fun n =>
        Json.arr #[toJson (reprStr n.kind), toJson n.who, toJson n.cond, toJson n.exc,
                   toJson n.when, toJson n.amt, toJson n.quote]
      let some (base, suffix) := sec.articleId.numberedParts? |
        throw (IO.userError "numeric element-reference dataset cannot represent a dotted article")
      IO.println (Json.arr #[toJson sec.lawId, toJson base, toJson suffix,
                             toJson item.loc.path, toJson rules]).compress
"""


def export(statutes: list[dict]) -> bytes:
    names = []
    for row in statutes:
        module = row["module"]
        if not re.fullmatch(r"CnLawNational\.S\.[A-Za-z]+\.S[0-9]{3}", module):
            raise ValueError(f"unsafe module name {module!r}")
        names.append(module.replace(".S.", ".N.") + ".items")
    chunks = [", ".join(names[i:i+30]) for i in range(0, len(names), 30)]
    # Stream the same rows directly. #eval would buffer and pretty-print
    # megabytes of JSON as elaborator diagnostics for each chunk.
    code = EXPORT + "def main : IO Unit := do\n" + "".join(f"  emit #[{s}]\n" for s in chunks) + "  pure ()\n"
    return subprocess.run(lean_cmd("lake env lean --stdin --run"), input=code.encode(), cwd=ROOT,
                          stdout=subprocess.PIPE, check=True).stdout.replace(b"\r\n", b"\n")


def compact(s: str) -> str:
    return re.sub(r"[\s\u200b]+", "", s)


def slot(law: str, base: int, suffix: int, para: int) -> Key:
    if (not isinstance(law, str) or not re.fullmatch(r"cn_\d\d_\d{3}", law)
            or any(type(v) is not int or v < 0 for v in (base, suffix, para))
            or not para or (not base and suffix)):
        raise ValueError("invalid paragraph locator")
    return law, f"{base}-{suffix}" if suffix else str(base), para


def location(r: dict) -> Key:
    if not isinstance(r["article"], str) or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:-[1-9][0-9]*)?", r["article"]):
        raise ValueError("invalid reference article")
    base, _, suffix = r["article"].partition("-")
    return slot(r["law_id"], int(base), int(suffix or "0"), r["para"])


def read_export(dump: bytes, laws: dict, coverage: dict) -> dict[Key, list]:
    result, kinds = {}, Counter()
    for line in dump.decode().split("\n"):
        if not line:
            continue
        law, base, suffix, path, rules = json.loads(line)
        if not isinstance(path, str) or not re.fullmatch("[1-9][0-9]*", path):
            raise ValueError(f"bad path {path}")
        k = slot(law, base, suffix, int(path))
        if law not in laws or k in result or not isinstance(rules, list) or not rules:
            raise ValueError(f"unknown, duplicate or empty {k}")
        for rule in rules:
            kind, who, cond, exc, when, amt, quote = rule
            if not kind.startswith("CnLaw.NKind.") or kind[12:] not in KINDS:
                raise ValueError(f"bad norm kind at {k}: {kind}")
            if (not isinstance(cond, list) or not isinstance(exc, list)
                    or not all(isinstance(v, str) for v in [who, *cond, *exc, when, amt, quote])
                    or not compact(quote)):
                raise ValueError(f"invalid rule at {k}")
            kinds[kind[12:]] += 1
        result[k] = rules
    if ({k[0] for k in result} != set(laws) or dict(kinds) != coverage["by_kind"]
            or len(result) != coverage["totals"]["paragraphs_covered"]
            or kinds.total() != coverage["totals"]["norms_compiled"]):
        raise ValueError("compiled data disagree with the coverage ledger")
    return result


def check_reference_paragraph(row: dict, paragraph: Paragraph, path: str, *, corpus_id: str | None = None) -> None:
    """References contain a whole paragraph without list items, unlike prediction quotes."""
    if corpus_id is None:
        line = row.get("line")
        same_file = row.get("mirror_path") == path
    else:
        line = row.get("corpus_line")
        same_file = row.get("corpus_id") == corpus_id and row.get("corpus_path") == path
    if (not same_file or type(line) is not int or line != paragraph.line_no
            or paragraph.items or row.get("text") != paragraph.text):
        law, article, para = location(row)
        raise ValueError(f"source_drift paragraph/{law}/{article}/{para}: expected {path}:{paragraph.line_no}")


def source_check(mirror: Path, laws: dict, predictions: dict, references: Iterable[dict] = ()) -> int:
    verify_pinned_mirror(mirror, scopes=("宪法", "法律", "决定"))
    by_path = {r["mirror_path"]: r["law_id"] for r in laws.values()}
    paragraphs = {}
    for s in load_live_300_complete(mirror):
        for a in s.articles.values():
            for p in a.paragraphs:
                k = slot(by_path[s.mirror_path], *article_parts(a.article_no), p.para_no)
                if k in paragraphs:
                    raise ValueError(f"duplicate source paragraph {k}")
                paragraphs[k] = p, a.source_file
    for row in references:
        key = location(row)
        if key not in paragraphs:
            raise ValueError(f"missing mirror paragraph {key}")
        check_reference_paragraph(row, *paragraphs[key])
    count = 0
    for k, rules in predictions.items():
        if k not in paragraphs:
            raise ValueError(f"missing mirror paragraph {k}")
        paragraph, _ = paragraphs[k]
        text = compact(paragraph.text + "".join(paragraph.items))
        for rule in rules:
            if compact(rule[-1]) not in text:
                raise ValueError(f"compiled quote outside source at {k}")
            count += 1
    return count


def canonical(fields: dict) -> dict[str, set[str]]:
    if not isinstance(fields, dict) or not fields or fields.keys() - set(FIELDS):
        raise ValueError("invalid reference fields")
    out = {}
    for f, values in fields.items():
        if not isinstance(values, list) or not all(isinstance(s, str) and compact(s) for s in values):
            raise ValueError(f"malformed {f}")
        out[f] = {compact(s) for s in values}
        if len(out[f]) != len(values) or (f == "kind" and not out[f] <= KINDS):
            raise ValueError(f"duplicate or invalid {f}")
    return out


def predicted(rules: list) -> dict[str, set[str]]:
    out = {f: set() for f in FIELDS}
    for kind, who, cond, exc, when, amt, _ in rules:
        for f, values in zip(FIELDS, ([kind[12:]], [who], cond, exc, [when], [amt]), strict=True):
            out[f].update(compact(s) for s in values if compact(s))
    return out


NUMERALS = r"0-9０-９零〇一二三四五六七八九十百千万亿两点壹贰叁肆伍陆柒捌玖拾佰仟"


def fragment(value: str, prediction: str) -> bool:
    """Avoid counting 5万元 within 15万元 or a suffix of a decimal as a match."""
    if value == prediction:
        return True
    start = rf"(?<![{NUMERALS}])(?<![0-9０-９][.,．，])" if re.match(f"[{NUMERALS}]", value) else ""
    end = rf"(?![{NUMERALS}])(?![.,．，][0-9０-９])" if re.match(f"[{NUMERALS}]", value[-1]) else ""
    return re.search(start + re.escape(value) + end, prediction) is not None


@dataclass
class Score:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    exact: int = 0
    n: int = 0
    both_present: int = 0
    only_ref: int = 0
    only_pred: int = 0
    literal_hits: int = 0

    def record(self, ref: set, pred: set):
        self.tp += len(ref & pred)
        self.fp += len(pred - ref)
        self.fn += len(ref - pred)
        self.exact += ref == pred
        self.n += 1
        self.both_present += bool(ref and pred)
        self.only_ref += bool(ref and not pred)
        self.only_pred += bool(pred and not ref)
        self.literal_hits += sum(any(fragment(v, s) for s in pred) for v in ref)

    def summary(self):
        return {**vars(self), "precision": fraction(self.tp, self.tp + self.fp),
                "recall": fraction(self.tp, self.tp + self.fn),
                "f1": fraction(2*self.tp, 2*self.tp + self.fp + self.fn),
                "literal_recall": fraction(self.literal_hits, self.tp + self.fn),
                "presence_precision": fraction(self.both_present, self.both_present + self.only_pred),
                "presence_recall": fraction(self.both_present, self.both_present + self.only_ref)}


def fraction(n: int, d: int) -> str | None:
    return f"{n}/{d}" if d else None


def evaluate(rows: list[dict], predictions: dict, laws: dict) -> tuple[dict, list]:
    seen, errors = set(), []
    scores = defaultdict(lambda: defaultdict(Score))
    counts = defaultdict(Counter)
    for row in rows:
        k = location(row)
        split = row["split"]
        if k in seen or k[0] not in laws or split not in ("core", "supplement"):
            raise ValueError(f"duplicate or unknown reference position {k}")
        seen.add(k)
        ref = canonical(row["fields"])
        rules = predictions.get(k, [])
        pred = predicted(rules)
        if not isinstance(row["text"], str) or not compact(row["text"]):
            raise ValueError(f"missing reference text {k}")
        if any(compact(t[-1]) not in compact(row["text"]) for t in rules):
            raise ValueError(f"reference text and prediction quote disagree at {k}")
        for section in (split, split + "/" + laws[k[0]]["department"]):
            counts[section]["paragraphs"] += 1
            counts[section]["predicted_rules"] += len(rules)
            counts[section]["uncovered_paragraphs"] += int(not rules)
            for field, values in ref.items():
                scores[section][field].record(values, pred[field])
        for field, values in ref.items():
            if values != pred[field]:
                errors.append({"law_id": k[0], "article": k[1], "para": k[2], "split": split,
                               "field": field, "missing": sorted(values - pred[field]),
                               "extra": sorted(pred[field] - values)})
    summary = {s: {**counts[s], "fields": {f: score.summary() for f, score in sorted(group.items())}}
               for s, group in sorted(scores.items())}
    return summary, errors


def load_reference(src: bytes, laws: dict) -> list:
    rows = [json.loads(line) for line in src.decode().split("\n") if line]
    core = [r for r in rows if r["split"] == "core"]
    if len(core) != source.CORE_SIZE or len({location(r)[:2] for r in core}) != source.CORE_SIZE:
        raise ValueError(f"expected {source.CORE_SIZE} distinct core articles")
    deep = {(law, str(number).replace("_", "-"), para): value
            for (law, number, para), value in source.deep_paragraphs(list(laws.values())).items()}
    sections_by_law = {}
    for row in rows:
        key = location(row)
        law_id, article, para = key
        law = laws.get(law_id)
        if law is None:
            raise ValueError(f"unknown reference law at {key}")
        if law["effective_date"] != row["effective_date"] or law["title_zh"] != row["title"]:
            raise ValueError(f"edition drift at {key}")
        if law_id not in sections_by_law:
            sections_by_law[law_id] = read_sections(ROOT, law)
        section = sections_by_law[law_id].get(article.replace("-", "_"))
        if section is None or para not in section[0]:
            raise ValueError(f"unknown reference article or paragraph at {key}")
        if row["mirror_path"] != section[1]:
            raise ValueError(f"reference source path mismatch at {key}")
        if row["split"] == "core":
            if key not in deep:
                raise ValueError(f"missing_source paragraph/{law_id}/{article}/{para}")
            paragraph, corpus_id, path = deep[key]
            check_reference_paragraph(row, paragraph, path, corpus_id=corpus_id)
    return rows


def reviewed(rows: list[dict], labels: list[dict]) -> list:
    """Use a fully adjudicated, externally provided set. No fallback to automatic labels."""
    core = {location(row): row for row in rows if row["split"] == "core"}
    result = []
    for item in labels:
        key = location(item)
        row = core.pop(key, None)
        if (not row or item.get("title") != row["title"]
                or row["text"] != item.get("text") or row["effective_date"] != item.get("effective_date")
                or not isinstance(item.get("review_id"), str) or not item["review_id"].strip()
                or not isinstance(item.get("fields"), dict) or set(item["fields"]) != set(FIELDS)):
            raise ValueError(f"unmatched or incomplete adjudication: {key}")
        canonical(item["fields"])
        for field, values in item["fields"].items():
            if field != "kind" and any(value not in row["text"] for value in values):
                raise ValueError(f"{field} is not a source span at {key}")
        result.append({**row, "fields": item["fields"]})
    if core:
        raise ValueError(f"missing {len(core)} adjudications")
    return result


def render(summary: dict) -> str:
    lines = [
        "# 全国法律六字段规范要件盲评基线", "",
        "本报告直接从 Lean 4 编译产物回读全国编译库收录的规范，按法、条、增设条号与款位逐一对齐，用于在完成专家独立双标与裁定之前建立可复现的基线参照。"
        "主样本取自精证库与固定镜像在生效日期、位置及正文均完全一致的 1,800 个不同条号；"
        "参考侧全程仅读取法条原文，由确定性规则标注显式要件，并由 AI 对缺乏显式模态词的条款逐款补读规范类型——尚未经过独立法学专家双标与裁定。",
        "",
        f"本次回读覆盖全国编译库全部 {summary['statutes']} 部法律、{summary['paragraphs']:,} 款、{summary['rules']:,} 条规范。"
        "下表各行分母仅统计该字段已标注的款位：空数组 `[]` 代表明确判定无值，缺键代表参考侧主动弃权、不计分；"
        "同一款同一字段去空白、去重后按集合比对，每个唯一值只计一次。",
        "", "指标口径：精确率 = 命中值数 / 预测值数，召回率 = 命中值数 / 参考值数；"
        "片段召回允许参考短语落在较长的同字段预测中（同时排除连续数字内的局部误匹配），存在性仅比较该款该字段有无值。"
        "子句拆分、同义改写或修饰语边界差异均可能导致逐字失配，分母为零记作 `—`。",
    ]
    for split, label in (("core", "精证库主样本"), ("supplement", "跨部门补充样本")):
        group = summary["groups"].get(split)
        if not group:
            continue
        lines.extend(["", f"## {label}", "",
                      f"共评测 {group['paragraphs']:,} 款，对应编译库 {group['predicted_rules']:,} 条规范预测，"
                      f"其中 {group['uncovered_paragraphs']} 款无预测。", "",
                      "|字段|已标款|参考值|逐字精确率|逐字召回率|片段召回率|存在性精确率|存在性召回率|",
                      "|---|---:|---:|---:|---:|---:|---:|---:|"])
        for f in FIELDS:
            score = group["fields"].get(f)
            if not score:
                continue
            ratios = [score[m] or "—" for m in ("precision", "recall", "literal_recall",
                                                "presence_precision", "presence_recall")]
            lines.append(f"|{NAMES[f]}|{score['n']}|{score['tp']+score['fn']}|" + "|".join(ratios) + "|")
    lines.extend(["", "## 解读差异时的注意事项", "",
                  "同一法律条件在原文中常表现为一整句，而模型预测可能将其拆成两个并列前提——此时两边都识别出了条件（存在性命中），但逐字集合可能全无交集。"
                  "此外，当主体或规范类型仅标正例时，存在性指标无法衡量缺失主体的误报；款级集合比对也不能检验同款多条规范之间“主体—行为”是否一一配对正确。"
                  "排查具体分歧时，请结合原文与逐字段差异文件核对。",
                  "", "[评测方法与人工盲评接入](../docs/element-evaluation.md) · "
                  "[参考集数据](../results/element_reference/source.jsonl) · "
                  "[逐字段差异](../results/element_evaluation/differences.jsonl) · "
                  "[部门统计与输入指纹](../results/element_evaluation/summary.json)", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--reviewed", type=Path, help="score external adjudications to stdout only")
    mode.add_argument("--blind", action="store_true", help="print an unlabelled core review form as JSONL")
    parser.add_argument("--mirror", type=Path, help="also check every prediction quote against pinned texts")
    args = parser.parse_args()
    index, coverage = (json.loads(path.read_bytes()) for path in (INDEX, COVERAGE))
    if any(d["pinned_mirror_commit"] != PINNED_COMMIT for d in (index, coverage)):
        raise ValueError("unexpected corpus snapshot")
    laws = {r["law_id"]: r for r in index["statutes"]}
    reference = REF.read_bytes()
    rows = load_reference(reference, laws)
    if args.blind:
        if args.mirror:
            parser.error("--blind only exports reference texts")
        for r in rows:
            if r["split"] == "core":
                form = {k: r[k] for k in ("law_id", "title", "article", "para", "text", "effective_date")}
                form.update(review_id="", fields=dict.fromkeys(FIELDS))
                sys.stdout.buffer.write((json.dumps(form, ensure_ascii=False) + "\n").encode())
        return
    if args.reviewed:
        reference = args.reviewed.read_bytes()
        rows = reviewed(rows, [json.loads(s) for s in reference.decode().splitlines()])
    dump = export(index["statutes"])
    predictions = read_export(dump, laws, coverage)
    if args.mirror:
        checked = source_check(args.mirror, laws, predictions, rows)
        print(f"Verified {checked} quotes and {len(rows)} reference paragraphs against {PINNED_COMMIT}", file=sys.stderr)
    groups, differences = evaluate(rows, predictions, laws)
    summary = {
        "reference": "external_review" if args.reviewed else "blind_source_rules",
        "mirror": PINNED_COMMIT, "source_sha256": sha256(reference).hexdigest(),
        "compiled_export_sha256": sha256(dump).hexdigest(), "statutes": len(laws),
        "paragraphs": len(predictions), "rules": sum(map(len, predictions.values())), "groups": groups,
    }
    if args.reviewed:
        print(json.dumps({"summary": summary, "differences": differences}))
        return
    outputs = {
        OUT / "summary.json": json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        OUT / "differences.jsonl": "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
                                            for row in differences),
        REPORT: render(summary),
    }
    for path, content in outputs.items():
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode())
        elif path.read_bytes() != content.encode():
            raise ValueError(f"out of sync: {path}")
    print(f"{len(predictions)} compiled paragraphs, {len(rows)} references, {len(differences)} field differences")


if __name__ == "__main__":
    main()
