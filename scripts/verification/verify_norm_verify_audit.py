#!/usr/bin/env python3
"""Axiom-coverage gate for the independent verification layer (`CnLawNormVerify`).

Runs:
1. Inventory every tracked ``.lean`` object from the pinned Git tree and require each to
   belong to one declared audit scope, so a new location fails by path instead of being
   skipped, and a scope without a manifest must record its reason and alternative check.
   An exception path enumerated for the scanner must still be a live object of the scope.
2. Refuse to certify while a Lean source inside the audited scope is untracked, modified,
   hidden behind an index flag, or renamed away from ``.lean``, because the kernel run
   would then prove a tree no inventory describes.
3. Balanced lexer scan for zero ``sorry``/``sorryAx``, ``admit``, ``native_decide`` and
   custom ``axiom`` declarations across the audited scope. The recursion-limit rule is
   enforced by the kernel inventory's position-aware check and is recorded as uncovered for
   scanner-covered objects.
4. Require that no core or national module imports the verification layer in any whitespace
   or ``import all`` spelling; only an advisory-marked bridge may, and such a bridge belongs
   to this scope.
5. Build every enumerated module explicitly so an orphan module such as ``Pairing``
   cannot escape compilation, inventory the layer's public theorems with Lean's compiled
   environment metadata, cross-check scanner exceptions against each compiled module,
   and compare the union by name against the manifest.
6. Execute the manifest as a kernel run and apply the standard axiom allowlist.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from verify import (  # noqa: E402
    lean_cmd,
    lean_file_path,
    run_cmd,
    run_native_inventory_query,
    strip_lean_comments_and_strings,
    verify_axiom_output_allowlist,
)
from sync_registry import scan_public_theorems_in_source  # noqa: E402
from verification.norm_verify_scope import (  # noqa: E402
    NORM_VERIFY_SCOPE,
    Classification,
    classify,
    coverage_group,
    norm_verify_manifest_path,
    pinned_source,
    render_scope_ledger,
    require_fully_classified,
    require_ledger_justified,
    require_manifests_present,
    require_scanner_covered_paths,
)

FORBIDDEN_PROOF_TOKENS = re.compile(r"\b(sorry|sorryAx|admit|native_decide)\b")
NAMES_REPORTED = 20


def compare_audit_coverage(public: list[str], audited: list[str]) -> list[str]:
    """Pure name-level diff so each failure mode can be tested without a kernel run."""
    declared = set(public)
    if not declared:
        raise RuntimeError("Native Lean inventory found no public theorems in the audited scope.")
    counts = collections.Counter(audited)
    issues = []
    for reason, names in (
        ("missing", declared - counts.keys()),
        ("unexpected", counts.keys() - declared),
        ("duplicate", {name for name, count in counts.items() if count > 1}),
    ):
        if names:
            issues.append(f"{len(names)} {reason}: " + ", ".join(sorted(names)[:NAMES_REPORTED]))
    return issues


def check_purity(files: list[pathlib.Path]) -> None:
    """Forbidden placeholders and custom axioms.

    Recursion limits are deliberately not pattern-matched here: ``CnLawAudit.collectInventory``
    parses each module with Lean itself and rejects a module-level ``set_option maxRecDepth``
    by source position, which accepts the scoped ``... in`` form the review witnesses use.
    That check only reaches kernel-inventoriable modules, and ``COVERAGE_EXCEPTIONS`` records
    the scanner-covered objects whose limit it therefore leaves unverified.
    """
    bad: list[str] = []
    forbid_pat = FORBIDDEN_PROOF_TOKENS
    axiom_pat = re.compile(r"(?:^|\s)(?:(?:private|protected|noncomputable|@\[[^\]]*\])\s+)*axiom\s+")
    for path in files:
        cleaned = strip_lean_comments_and_strings(path.read_text(encoding="utf-8"))
        rel = path.relative_to(ROOT).as_posix()
        if forbid_pat.search(cleaned):
            bad.append(f"{rel}: contains forbidden token (sorry/sorryAx/admit/native_decide)")
        if axiom_pat.search(cleaned):
            bad.append(f"{rel}: contains custom axiom declaration")
    if bad:
        raise RuntimeError(f"Purity check failed for {NORM_VERIFY_SCOPE}:\n  " + "\n  ".join(bad))
    print(
        f"Purity check passed across {len(files)} {NORM_VERIFY_SCOPE} Lean files "
        "(0 sorry/sorryAx/admit/native_decide/axiom)."
    )


def dirty_lean_sources(root: pathlib.Path) -> list[str]:
    """Tracked-but-modified, untracked, and index-flagged .lean paths.

    ``git status`` honours index flags, so an ``assume-unchanged`` or ``skip-worktree`` entry
    could hide a working-tree edit; those flags are reported separately from status.
    """
    proc = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git status failed: {proc.stderr.strip()}")
    hits = []
    for line in proc.stdout.splitlines():
        # A rename line is "R  old -> new"; both sides can be a .lean path.
        for part in line[3:].split(" -> "):
            rel = part.strip('"')
            if rel.endswith(".lean"):
                hits.append(f"{line[:2].strip() or 'clean'} {rel}")
    flags = subprocess.run(
        ["git", "ls-files", "-v", "-z", "--", "*.lean"],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    if flags.returncode != 0:
        raise RuntimeError(f"git ls-files failed: {flags.stderr.strip()}")
    for entry in flags.stdout.split("\0"):
        if entry and (entry[0].islower() or entry[0] == "S"):
            hits.append(f"index-flagged {entry[2:]}")
    # An ignored local import can still participate in a Lake build. Restrict this
    # check to library roots so ignored build and reference directories stay local.
    ignored = subprocess.run(
        ["git", "ls-files", "--others", "--ignored", "--exclude-standard", "-z", "--",
         "CnLaw", "CnLawNational", "CnLawNormVerify"],
        cwd=root, check=True, capture_output=True, encoding="utf-8",
    ).stdout
    hits.extend(f"ignored {path}" for path in ignored.split("\0") if path.endswith(".lean"))
    return sorted(set(hits))


def require_clean_lean_tree(root: pathlib.Path) -> None:
    hits = dirty_lean_sources(root)
    if hits:
        raise RuntimeError(
            "The audited Lean sources differ from the pinned Git tree, so kernel evidence "
            f"would not describe any inventory:\n  " + "\n  ".join(hits)
        )


def require_dependency_direction(result: Classification, root: pathlib.Path = ROOT) -> None:
    """Use Git only to narrow the search. Lean parses pinned headers, never their bodies."""
    proc = subprocess.run(
        ["git", "grep", "-l", "-z", "-F", "-e", "NormVerify", result.revision, "--", "*.lean"],
        cwd=root, capture_output=True, encoding="utf-8",
    )
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"git grep for NormVerify failed: {proc.stderr.strip()}")
    hits = set(proc.stdout.split("\0"))
    paths = [
        obj.rel for obj in result.objects
        if obj.scope in {"core", "national"} and f"{result.revision}:{obj.rel}" in hits
    ]
    offenders = []
    if paths:
        sources = [pinned_source(root, result.revision, path) for path in paths]
        # Pass the sources as string literals. No project imports or built oleans are needed.
        query = (
            "import Lean.Elab.Import\nimport Lean.Elab.Command\nopen Lean\n"
            "run_cmd do\n"
            "  let mut rows := #[]\n"
            f"  for source in #{json.dumps(sources, ensure_ascii=False)} do\n"
            "    let (deps, _, msgs) ← Elab.parseImports source\n"
            "    rows := rows.push (if msgs.hasErrors then none else some (deps.map fun dep => dep.module.toString))\n"
            "  IO.println (toJson rows).compress\n"
        )
        imports = json.loads(run_cmd(lean_cmd("lean --stdin"), input_text=query, display_output=False))
        if not isinstance(imports, list) or len(imports) != len(paths):
            raise RuntimeError("Lean did not return one import list per pinned source.")
        layer = set(result.modules(NORM_VERIFY_SCOPE))
        for path, deps in zip(paths, imports, strict=True):
            if deps is None:
                offenders.append(f"{path} (invalid import header)")
                continue
            if not isinstance(deps, list) or not all(isinstance(dep, str) for dep in deps):
                raise RuntimeError(f"Invalid import list for {path}")
            if any(dep in layer or dep == "CnLawNormVerify" or dep.startswith("CnLawNormVerify.") for dep in deps):
                offenders.append(path)
    if offenders:
        raise RuntimeError(
            "Invalid Lean header or reversed audit dependency direction in core or national modules:\n  "
            + "\n  ".join(sorted(offenders))
        )
    print(f"Dependency direction holds: no core or national module imports CnLawNormVerify.")


ROOT_MAIN_DEF = re.compile(r"\b(?:def|abbrev|opaque)\s+main\b")


def import_batches(modules: list[str], sources: dict[str, str]) -> list[list[str]]:
    """Split modules into Lean import batches that can share one environment.

    Lean refuses an environment importing two modules that declare different root
    ``main`` constants, which every ``lake env lean --run`` tool module does. Each
    module defining ``main`` therefore gets its own environment; library modules
    stay together in one batch.
    """
    library: list[str] = []
    entry: list[list[str]] = []
    for module in modules:
        source = sources.get(module)
        if source is None:
            raise RuntimeError(f"Missing pinned source for module: {module}")
        if ROOT_MAIN_DEF.search(strip_lean_comments_and_strings(source)):
            entry.append([module])
        else:
            library.append(module)
    return ([library] if library else []) + entry


def collect_layer_theorems(
    modules: list[str], manifest: pathlib.Path, sources: dict[str, str]
) -> tuple[list[str], list[str]]:
    """Query Lean's native parser and compiled environment for the layer's public theorems."""
    root_literal = json.dumps(lean_file_path(ROOT), ensure_ascii=False)
    audit_literal = json.dumps(lean_file_path(manifest), ensure_ascii=False)
    public: list[str] = []
    seen: set[str] = set()
    audited: list[str] | None = None
    for batch in import_batches(modules, sources):
        module_names = "#[" + ", ".join(f"`{m}" for m in batch) + "]"
        result = run_native_inventory_query(
            f"run_cmd CnLawAudit.collectInventory {root_literal} {module_names} {audit_literal} #[]",
            batch,
        )
        if not isinstance(result, dict) or not isinstance(result.get("theorems"), list):
            raise RuntimeError("Native Lean inventory returned invalid theorem records.")
        for record in result["theorems"]:
            if (
                not isinstance(record, dict)
                or not isinstance(record.get("name"), str)
                or not record["name"]
                or record.get("module") not in batch
            ):
                raise RuntimeError(f"Invalid native theorem record: {record!r}")
            if record["name"] in seen:
                raise RuntimeError(f"Duplicate native theorem record: {record['name']}")
            seen.add(record["name"])
            public.append(record["name"])
        batch_audited = result.get("audited")
        if not isinstance(batch_audited, list) or any(
            not isinstance(n, str) or not n for n in batch_audited
        ):
            raise RuntimeError("Native Lean inventory returned invalid audit declarations.")
        if audited is None:
            audited = batch_audited
        elif batch_audited != audited:
            raise RuntimeError("Native Lean inventory returned inconsistent audit declarations.")
    if audited is None:
        return [], []
    return sorted(public), audited


def scanner_covered_theorems(result: Classification) -> set[str]:
    """Public theorems of the scanner-covered objects, which the kernel inventory skips.

    These are the generated advisory bridges plus the enumerated layer modules whose source uses
    a command outside ``CnLawAudit.theoremSpans``' reviewed whitelist. Each still reaches the
    kernel as a ``#print axioms`` record; only the name enumeration differs.
    """
    expected: dict[str, set[str]] = {}
    expected_sources: dict[str, str] = {}
    for obj in result.in_scope(NORM_VERIFY_SCOPE):
        if coverage_group(obj) == "scanner-covered":
            source = pinned_source(ROOT, result.revision, obj.rel)
            expected[obj.module] = set(scan_public_theorems_in_source(source))
            expected_sources[obj.module] = source

    # The generator uses the same scanner. Independently compare its names with
    # public theorem declarations in each compiled module, without broadening
    # the core inventory's source-command whitelist for #guard or export.
    modules = sorted(expected)
    actual = {mod: set() for mod in modules}
    for batch in import_batches(modules, expected_sources):
        module_names = "#[" + ", ".join(f"`{mod}" for mod in batch) + "]"
        compiled = run_native_inventory_query(
            "run_cmd do\n"
            f"  let mods := {module_names}\n"
            "  let env ← getEnv\n"
            "  for mod in mods do\n"
            "    unless env.header.moduleNames.contains mod do\n"
            '      throwError "Missing scanner-covered module: {mod}"\n'
            "  let mut rows := #[]\n"
            "  for (name, ci) in env.constants.toList do\n"
            # A public name like _private.visible lacks the numeric private-module prefix.
            "    unless ci.isTheorem && privateToUserName name == name && !env.isProjectionFn name do continue\n"
            "    let some idx := env.getModuleIdxFor? name | continue\n"
            "    let mod := env.header.moduleNames[idx.toNat]!\n"
            "    unless mods.contains mod do continue\n"
            "    let some _ ← findDeclarationRangesCore? name | continue\n"
            "    rows := rows.push (mod.toString, name.toString)\n"
            "  IO.println (toJson rows).compress",
            batch,
        )
        if not isinstance(compiled, list):
            raise RuntimeError("Missing compiled theorem records for scanner-covered modules.")
        for row in compiled:
            if (not isinstance(row, list) or len(row) != 2 or not all(isinstance(v, str) and v for v in row)
                    or row[0] not in batch or row[1] in actual[row[0]]):
                raise RuntimeError(f"Invalid compiled theorem record: {row!r}")
            actual[row[0]].add(row[1])
    for mod in modules:
        if actual[mod] != expected[mod]:
            raise RuntimeError(
                f"Scanner disagrees with compiled theorems in {mod}: "
                f"missing {sorted(actual[mod] - expected[mod])}, unexpected {sorted(expected[mod] - actual[mod])}"
            )
    return set().union(*actual.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true", help="print the scope ledger without building")
    args = parser.parse_args(argv)

    result = classify(ROOT)
    print(render_scope_ledger(result))
    require_fully_classified(result)
    require_ledger_justified()
    require_manifests_present(result)
    require_scanner_covered_paths(result)
    if args.report:
        return 0

    manifest = norm_verify_manifest_path(ROOT)
    sources = [ROOT / obj.rel for obj in result.in_scope(NORM_VERIFY_SCOPE)]
    require_clean_lean_tree(ROOT)
    check_purity(sources)
    require_dependency_direction(result)

    modules = result.modules(NORM_VERIFY_SCOPE)
    # Targets come from the path inventory rather than from any root import, so a module
    # no entry point reaches still has to compile.
    batch_size = 120
    for start in range(0, len(modules), batch_size):
        run_cmd(lean_cmd("lake build " + " ".join(modules[start : start + batch_size])))

    layer_objects = sorted(
        (obj for obj in result.in_scope(NORM_VERIFY_SCOPE) if coverage_group(obj) == "kernel-inventory"),
        key=lambda obj: obj.module,
    )
    layer_modules = [obj.module for obj in layer_objects]
    layer_sources = {
        obj.module: pinned_source(ROOT, result.revision, obj.rel) for obj in layer_objects
    }
    layer_public, audited_records = collect_layer_theorems(layer_modules, manifest, layer_sources)
    scanner_covered = scanner_covered_theorems(result)
    overlap = sorted(set(layer_public) & scanner_covered)
    if overlap:
        raise RuntimeError(
            "A public theorem is claimed by both the kernel inventory and the scanner-covered "
            "scan, so no manifest record can be attributed:\n  " + "\n  ".join(overlap)
        )
    public = sorted(set(layer_public) | scanner_covered)
    if issues := compare_audit_coverage(public, audited_records):
        raise RuntimeError(
            f"{manifest.relative_to(ROOT)} differs from the audited scope's public theorems:\n  "
            + "\n  ".join(issues)
        )
    print(
        f"Verified inventory: {len(layer_public)} kernel-inventoriable and {len(scanner_covered)} "
        f"scanner-covered public theorems across {len(modules)} modules."
    )
    audit_out = run_cmd(
        lean_cmd(f"lake env lean {manifest.relative_to(ROOT).as_posix()}"), display_output=False
    )
    if "sorryAx" in audit_out or "error:" in audit_out:
        print(audit_out)
        raise RuntimeError(f"{manifest.relative_to(ROOT)} reported sorryAx or errors!")
    verify_axiom_output_allowlist(audit_out, set(audited_records))
    print(
        f"{NORM_VERIFY_SCOPE} full kernel build & axiom audit PASSED "
        f"({len(public)} theorems, {len(modules)} modules, standard axioms only)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
