#!/usr/bin/env python3
"""Compile JSONL norm candidates against pinned local text and recorded validity evidence."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from build_skeleton import MODULE_NAMES
from dated_references import day_key
from norm_sources import CorpusIndex, Position, Rejection

SCHEMA = "cnlaw.norm.v1"
KINDS = {"duty", "prohibition", "permission", "power", "right", "exemption",
         "definition", "penalty", "effect", "procedure", "purpose", "other"}
TEXT_FIELDS = ("who", "what", "quote")
QUALIFIERS = ("when", "amt", "scope")
LIST_FIELDS = ("cond", "exc", "external_facts")


def fields(obj, required, optional, at):
    if not isinstance(obj, dict):
        raise Rejection("expected_object", at)
    for key in required:
        if key not in obj:
            raise Rejection("missing_field", f"{at}.{key}")
    extras = sorted(obj.keys() - set(required) - set(optional))
    if extras:
        raise Rejection("unknown_field", f"{at}.{extras[0]}")


def string(value, at, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise Rejection("invalid_string", at)
    if any(0xd800 <= ord(c) <= 0xdfff for c in value):
        raise Rejection("invalid_unicode", at)
    return value


def integer(value, minimum, at):
    if type(value) is not int or value < minimum:
        raise Rejection("invalid_integer", at)
    return value


def array(value, at):
    if not isinstance(value, list):
        raise Rejection("expected_list", at)
    return value


def position(obj, at):
    fields(obj, ("corpus", "sha256", "article", "path"), ("suffix",), at)
    return Position(string(obj["corpus"], at + ".corpus"), string(obj["sha256"], at + ".sha256"),
                    integer(obj["article"], 0, at + ".article"), integer(obj.get("suffix", 0), 0, at + ".suffix"),
                    tuple(integer(n, 1, at + ".path") for n in array(obj["path"], at + ".path")))


def check(row, index, request=None):
    fields(row, ("schema", "model", "prompt", "as_of", "source", "refs", "kind", *TEXT_FIELDS),
           (*QUALIFIERS, *LIST_FIELDS), "rule")
    if row["schema"] != SCHEMA:
        raise Rejection("unsupported_schema", "schema")
    for key in ("model", "prompt", *TEXT_FIELDS):
        string(row[key], key)
    if string(row["kind"], "kind") not in KINDS:
        raise Rejection("unknown_kind", "kind")
    for key in QUALIFIERS:
        string(row.get(key, ""), key, allow_empty=True)
    for key in LIST_FIELDS:
        for value in array(row.get(key, []), key):
            string(value, key)
    try:
        day = day_key(string(row["as_of"], "as_of"))
    except Rejection:
        raise
    except ValueError as exc:
        raise Rejection("invalid_date", "as_of") from exc
    source = position(row["source"], "source")
    if request is not None:
        for key, actual in (("corpus", source.corpus), ("sha256", source.digest),
                            ("article", source.article), ("suffix", source.suffix)):
            if actual != request[key]:
                raise Rejection("request_mismatch", "source." + key)
        if row["as_of"] != request["as_of"]:
            raise Rejection("request_mismatch", "as_of")
    index.check_quote(source, row["quote"], day)
    bases = [index.evidence(source, day, "source")]
    for n, target in enumerate(array(row["refs"], "refs")):
        field = f"refs[{n}]"
        p = position(target, field)
        index.locate(p, field)
        bases.append(index.evidence(p, day, field))
    return bases


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        string(key, "object_key", allow_empty=True)
        if key in obj:
            raise Rejection("duplicate_key", key)
        obj[key] = value
    return obj


def compile_lines(lines, index, *, requests_by_line=None):
    good, bad = [], []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            try:
                row = json.loads(line, object_pairs_hook=unique_object)
            except Rejection:
                raise
            except (UnicodeDecodeError, ValueError, RecursionError) as exc:
                raise Rejection("invalid_json", "record") from exc
            request = requests_by_line[number] if requests_by_line is not None else None
            bases = check(row, index, request)
        except Rejection as exc:
            bad.append(dict(line=number, code=exc.code, field=exc.field))
        else:
            good.append(dict(line=number, rule=row, validity_bases=bases,
                             semantic_review="pending"))
    return {"accepted": good, "rejected": bad,
            "counts": {"accepted": len(good), "rejected": len(bad),
                       "by_reason": dict(sorted(Counter(x["code"] for x in bad).items()))}}


def literal(value):
    """Lean string literal; never interpolate candidate text as Lean syntax."""
    escapes = {'"': '\\"', '\\': '\\\\', '\n': '\\n', '\r': '\\r', '\t': '\\t'}
    return '"' + ''.join(escapes.get(c, f'\\x{ord(c):02x}' if ord(c) < 32 else c) for c in value) + '"'


def lean_list(parts):
    return "[" + ", ".join(parts) + "]"


def lean_position(p):
    return (f"⟨{literal(p.corpus)}, {literal(p.digest)}, ⟨{p.article}, {p.suffix}⟩, "
            f"{lean_list(map(str, p.path))}⟩")


def section(p):
    suffix = f"_{p.suffix}" if p.suffix else ""
    return f"Generated.{MODULE_NAMES[p.corpus]}.sec_{p.article}{suffix}"


def owner_loc(p, index):
    """Keep the printed paragraph label, but index Sec.subs in skeleton order."""
    if not p.path:
        return f'⟨{section(p)}, "", none⟩'
    # Excerpts may start at a later printed number. Item and subitem paths
    # stay intact in TextPosition and share their paragraph's Loc.
    article = index.articles[p.corpus, p.article, p.suffix]
    for slot, paragraph in enumerate(article.paragraphs):
        if paragraph.para_no == p.path[0]:
            return f'⟨{section(p)}, "{p.path[0]}", some {slot}⟩'
    raise ValueError(f"Missing owner paragraph for {p}")


def render_lean(result, index=None):
    if index is None and result["accepted"]:
        index = CorpusIndex()
    out = ["import CnLaw.Kernel.Norm", "import CnLaw.Semantics.Shared.LookupProvisionGenerated", "",
           "namespace CnLaw.OfflineNormBatch",
           "/-- A candidate with checked provenance; its legal interpretation is pending review.",
           "The compiler checks only the references supplied with the candidate. -/",
           "structure Record where", "  rule : Norm", "  source : TextPosition",
           "  targets : List TextPosition", "  asOf : Nat", "  schema : String",
           "  model : String", "  prompt : String", "  externalFacts : List String", ""]
    for entry in result["accepted"]:
        row = entry["rule"]
        name = f"record_{entry['line']}"
        ps = [position(row["source"], "source"), *(position(p, "refs") for p in row["refs"])]
        day = day_key(row["as_of"])
        rule = [f"kind := .{row['kind']}"]
        rule.extend(f"{key} := {literal(row.get(key, ''))}" for key in (*TEXT_FIELDS, *QUALIFIERS))
        rule.extend(f"{key} := {lean_list(map(literal, row.get(key, [])))}" for key in ("cond", "exc"))
        rule.append("refs := " + lean_list(owner_loc(p, index) for p in ps[1:]))
        out.extend([f"def {name} : Record := {{", "  rule := { " + ", ".join(rule) + " }",
                    "  source := " + lean_position(ps[0]),
                    "  targets := " + lean_list(lean_position(p) for p in ps[1:]),
                    f"  asOf := {day}"])
        out.extend(f"  {key} := {literal(row[key])}" for key in ("schema", "model", "prompt"))
        out.append("  externalFacts := " + lean_list(map(literal, row.get("external_facts", []))) + " }")
        loc = owner_loc(ps[0], index)
        out.append(f"example : (Coverage.mk {section(ps[0])} [⟨{loc}, [{name}.rule], true⟩] []).ok = true := by decide")
        # Within a single proof the kernel can share reductions of the
        # validity tables. Bound the depth even for records with many refs.
        positions_per_proof = 8
        for start in range(0, len(ps), positions_per_proof):
            checks = []
            for i, p in enumerate(ps[start:start + positions_per_proof], start):
                expr = name + ".source" if i == 0 else f"({name}.targets[{i-1}]'(by decide))"
                path = lean_list(map(str, p.path))
                checks.append(f"(TextPosition.ofPath? Generated.corpusDigest? {section(p)} {path} = some {expr})")
                checks.append(
                    f"((match CorpusPosition.resolveAt {expr} {name}.asOf with "
                    "| .determined .inForce _ => true | _ => false) = true)"
                )
            out.append("example :\n    " + " ∧\n    ".join(checks) + " := by decide +kernel")
        out.append("")
    return "\n".join(out + ["end CnLaw.OfflineNormBatch", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="one candidate JSON object per line")
    parser.add_argument("--emit", choices=("report", "lean"), default="report")
    args = parser.parse_args()
    index = CorpusIndex()
    with args.input.open("rb") as source:
        result = compile_lines(source, index)
    if args.emit == "lean":
        sys.stdout.write(render_lean(result, index))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if result["rejected"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
