#!/usr/bin/env python3
"""Pure-kernel verification suite for `CnLawNational` (300-Statute Layer-1 & Layer-2 library).

Runs:
1. Balanced lexer scan for zero `sorry`, `admit`, `native_decide`, custom `axiom`,
   and `maxRecDepth` overrides across every `.lean` file in `CnLawNational/`.
2. Enumerates EVERY `.lean` module under `CnLawNational/` independently of root imports
   (catching orphan modules) and builds all of them with Lean 4.36.0 (`lake build ...`).
3. Uses Lean's authoritative parser and compiled environment metadata
   (`CnLawNormVerify.Inventory` via `CnLawAudit.collectInventory`) to inventory
   every explicit public theorem across all enumerated modules and require
   exactly one audit command per theorem in `CnLawNational/AxiomAudit.lean`.
4. Strict `#print axioms` allowlist check (`{propext, Classical.choice, Quot.sound}`).
5. Recompute the element benchmark and its disagreement ledger from the compiled library.
"""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from verification.check_semantics_conformance import module_build_batches  # noqa: E402
from sync_registry import AUDIT_DIRECTIVE_RE, scan_public_theorems_in_source  # noqa: E402
from verify import (  # noqa: E402
    lean_cmd,
    lean_file_path,
    run_cmd,
    run_native_inventory_query,
    strip_lean_comments_and_strings,
    verify_axiom_output_allowlist,
)


def national_lean_files() -> list[pathlib.Path]:
    files = sorted((ROOT / "CnLawNational").rglob("*.lean"))
    root_file = ROOT / "CnLawNational.lean"
    if root_file.is_file():
        files.append(root_file)
    return files


def national_lean_modules() -> list[str]:
    """Enumerate all CnLawNational source modules independently of root imports."""
    modules: list[str] = []
    for path in national_lean_files():
        if path == ROOT / "CnLawNational" / "AxiomAudit.lean":
            continue
        parts = path.relative_to(ROOT).with_suffix("").parts
        if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", part) for part in parts):
            raise RuntimeError(f"Unsupported Lean module path: {path.relative_to(ROOT)}")
        modules.append(".".join(parts))
    return modules


def check_purity(files: list[pathlib.Path]) -> None:
    bad: list[str] = []
    forbid_pat = re.compile(r"\b(sorry|admit|native_decide|maxRecDepth)\b")
    axiom_pat = re.compile(r"(?:^|\s)(?:(?:private|protected|noncomputable|@\[[^\]]*\])\s+)*axiom\s+")
    for path in files:
        raw = path.read_text(encoding="utf-8")
        # The stripper replaces comments and strings with separators. A
        # forbidden identifier must already be contiguous in the source.
        if not any(word in raw for word in ("sorry", "admit", "native_decide", "maxRecDepth", "axiom")):
            continue
        cleaned = strip_lean_comments_and_strings(raw)
        if forbid_pat.search(cleaned):
            bad.append(f"{path.relative_to(ROOT)}: contains forbidden token (sorry/admit/native_decide/maxRecDepth)")
        if "axiom" in cleaned and axiom_pat.search(cleaned):
            bad.append(f"{path.relative_to(ROOT)}: contains custom axiom declaration")
    if bad:
        raise RuntimeError("Purity check failed for CnLawNational:\n  " + "\n  ".join(bad))
    print(f"Purity check passed across {len(files)} CnLawNational Lean files (0 sorry/admit/native_decide/axiom/maxRecDepth).")


def collect_declared_theorems(files: list[pathlib.Path]) -> set[str]:
    """Fast offline helper for generator/unit-test use; live verification uses Lean's native inventory."""
    found: set[str] = set()
    for path in files:
        if path == ROOT / "CnLawNational" / "AxiomAudit.lean":
            continue
        found.update(scan_public_theorems_in_source(path.read_text(encoding="utf-8")))
    return found


def parse_audit_file(audit_path: pathlib.Path) -> set[str]:
    """Parse active `#print axioms` directives after stripping comments and string literals."""
    cleaned = strip_lean_comments_and_strings(audit_path.read_text(encoding="utf-8"))
    audited: set[str] = set()
    for line in cleaned.splitlines():
        m = AUDIT_DIRECTIVE_RE.match(line)
        if m:
            audited.add(m.group(1))
    return audited


def collect_native_national_theorems(modules: list[str]) -> tuple[list[str], set[str]]:
    """Query Lean's native parser & compiled environment for every public theorem and audit command."""
    module_names = "#[" + ", ".join(f"`{m}" for m in modules) + "]"
    root_literal = json.dumps(lean_file_path(ROOT), ensure_ascii=False)
    audit_literal = json.dumps(lean_file_path(ROOT / "CnLawNational" / "AxiomAudit.lean"), ensure_ascii=False)
    result = run_native_inventory_query(
        f"run_cmd CnLawAudit.collectInventory {root_literal} {module_names} {audit_literal} #[]",
        modules,
    )
    if not isinstance(result, dict) or not isinstance(result.get("theorems"), list):
        raise RuntimeError("Native Lean inventory returned invalid theorem records for CnLawNational.")
    public: list[str] = []
    seen: set[str] = set()
    module_set = set(modules)
    for record in result["theorems"]:
        if (
            not isinstance(record, dict)
            or not isinstance(record.get("name"), str)
            or not record["name"]
            or not isinstance(record.get("module"), str)
            or record["module"] not in module_set
        ):
            raise RuntimeError(f"Invalid native theorem record: {record!r}")
        name = record["name"]
        if name in seen:
            raise RuntimeError(f"Duplicate native theorem record: {name}")
        seen.add(name)
        public.append(name)
    audited = result.get("audited")
    if not isinstance(audited, list) or any(not isinstance(n, str) or not n for n in audited):
        raise RuntimeError("Native Lean inventory returned invalid audit declarations.")
    if not public:
        raise RuntimeError("Native Lean inventory found no public theorems in CnLawNational.")
    # An imported declaration can have valid axiom output without belonging
    # to this generated library. Check membership before trusting audit output.
    counts = Counter(audited)
    issues = []
    for reason, names in (
        ("missing", seen - counts.keys()),
        ("unexpected", counts.keys() - seen),
        ("duplicate", {name for name, count in counts.items() if count > 1}),
    ):
        if names:
            issues.append(f"{len(names)} {reason}: " + ", ".join(sorted(names)[:20]))
    if issues:
        raise RuntimeError("CnLawNational/AxiomAudit.lean differs from native public theorems:\n  "
                           + "\n  ".join(issues))
    print(f"Verified native inventory: {len(public)} explicit public theorems in {len(modules)} CnLawNational modules.")
    return sorted(public), set(counts)


def main() -> int:
    files = national_lean_files()
    if not files:
        raise RuntimeError("No CnLawNational Lean files found.")
    check_purity(files)

    modules = national_lean_modules()
    # Submit one Lake graph where possible, retaining orphan modules and
    # the explicit root target even when the root source is missing.
    targets = list(dict.fromkeys([*modules, "CnLawNational"]))
    for batch in module_build_batches(targets):
        run_cmd(lean_cmd("lake build " + " ".join(batch)))

    # Both consumers read the completed national library. The benchmark uses
    # only lake env, so it never races the inventory helper's Lake build.
    with ThreadPoolExecutor(max_workers=1) as pool:
        benchmark = pool.submit(run_cmd, [sys.executable, "scripts/evaluate_elements.py", "--check"])
        public_theorems, audited = collect_native_national_theorems(modules)
        print(f"Verified CnLawNational/AxiomAudit.lean matches all {len(public_theorems)} native public theorems.")

        audit_out = run_cmd(lean_cmd("lake env lean CnLawNational/AxiomAudit.lean"), display_output=False)
        if "sorryAx" in audit_out or "error:" in audit_out:
            print(audit_out)
            raise RuntimeError("CnLawNational axiom audit reported sorryAx or errors!")
        verify_axiom_output_allowlist(audit_out, audited)
        benchmark.result()
    print(f"CnLawNational full kernel build & axiom audit PASSED ({len(public_theorems)} theorems, standard axioms only).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
