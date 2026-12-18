#!/usr/bin/env python3
"""Unified end-to-end verification script for lean-cn-law.

Runs:
1. Corpus SHA-256 checksum verification against `corpus/manifest.json`
2. Skeleton & results/ synchronization check (`build_skeleton.py --check`)
3. Balanced lexer scan for zero `sorry` / `admit` / custom `axiom` declarations
4. Build every enumerated source module with Lean 4.36.0
5. Use Lean's parser and compiled declaration metadata to inventory explicit public theorems;
   check their active audit commands and every SEMANTIC_FAULTS `lean_decl`
6. Executable audit run (`lake exe cnlaw-audit`)
7. Kernel axiom audit with complete per-declaration results and the standard axiom allowlist
8. Run standalone judgment replays in filename order
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


def run_cmd(
    cmd: list[str],
    cwd: pathlib.Path = ROOT,
    *,
    input_text: str | None = None,
    display_output: bool = True,
) -> str:
    print(f"+ {' '.join(cmd)}", flush=True)
    started = time.monotonic()
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        input=input_text,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    elapsed = time.monotonic() - started
    if display_output or proc.returncode != 0:
        print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
    print(f"Verification command: {elapsed:.3f}s (exit {proc.returncode})", flush=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed with exit code {proc.returncode}: {' '.join(cmd)}")
    return proc.stdout


def lean_cmd(inner: str) -> list[str]:
    if os.name == "nt":
        wsl_root = "/mnt/" + ROOT.drive[0].lower() + ROOT.as_posix()[2:]
        return [
            "wsl",
            "bash",
            "-lc",
            f'export PATH="$HOME/.elan/bin:$PATH"; cd "{wsl_root}" && {inner}',
        ]
    if os.environ.get("CNLAW_CI_LAKE"):
        # CI has selected the pinned toolchain and a private Lake launcher.
        # A login shell would replace the worker's PATH and bypass the lock.
        return ["bash", "-c", inner]
    return ["bash", "-lc", f'export PATH="$HOME/.elan/bin:$PATH"; {inner}']


def build_project_modules(modules: list[str]) -> None:
    """Build all explicit targets within the Windows CreateProcess limit."""
    if os.name != "nt":
        run_cmd(lean_cmd("lake build cnlaw-audit " + " ".join(modules)))
        return

    limit = 32767  # UTF-16 code units, including the terminating NUL.
    prefix = subprocess.list2cmdline(lean_cmd("lake build"))
    base = len(prefix.encode("utf-16-le", errors="surrogatepass")) // 2 + 1
    used = base
    batch: list[str] = []
    # The final bash argument is already quoted by list2cmdline. Each target
    # is safe ASCII (see project_lean_modules), adding exactly one space + len.
    for target in ["cnlaw-audit", *modules]:
        cost = 1 + len(target)
        if base + cost > limit:
            raise RuntimeError(
                f"Lean build target {target[:80]!r} exceeds Windows command-line limit "
                f"({base + cost} UTF-16 units, limit {limit})."
            )
        if used + cost > limit:
            run_cmd(lean_cmd("lake build " + " ".join(batch)))
            batch = []
            used = base
        batch.append(target)
        used += cost
    run_cmd(lean_cmd("lake build " + " ".join(batch)))


def lean_file_path(path: pathlib.PurePath, *, platform: str | None = None) -> str:
    """Translate host paths for the existing Windows-to-WSL Lean runner."""
    if (os.name if platform is None else platform) != "nt":
        return str(path)
    windows_path = pathlib.PureWindowsPath(path)
    if not re.fullmatch(r"[A-Za-z]:", windows_path.drive) or not windows_path.is_absolute():
        raise RuntimeError(f"Unsupported path for WSL Lean runner: {path}")
    return "/mnt/" + windows_path.drive[0].lower() + windows_path.as_posix()[2:]


def strip_lean_comments_and_strings(text: str) -> str:
    """Retain the purity scanner's handling of escaped string newlines."""
    from sync_registry import strip_lean_comments_and_strings as strip

    return strip(text, preserve_escaped_newlines=False)


def verify_corpus_checksums() -> None:
    from corpus_checksums import read_verified_corpus

    manifest = json.loads((ROOT / "corpus" / "manifest.json").read_text(encoding="utf-8"))
    corpora = manifest.get("corpora", [])
    texts = corpora + manifest.get("historical_editions", [])
    verified_directories = {}
    for entry in texts:
        try:
            verified = read_verified_corpus(ROOT, entry)
            if entry.get("format") == "per_article_dir":
                verified_directories[entry["id"]] = verified
        except ValueError as error:
            raise RuntimeError(str(error)) from error
    print(f"Verified SHA-256 checksums for {len(texts)} current and historical corpus entries.")
    from corpus_sources import verify_official_corpus
    from civil_sources import verify_civil_corpus

    pinned = verify_official_corpus(ROOT, manifest, verified_directories=verified_directories)
    print(f"Verified independent body pins and edition metadata for {pinned} registered official sources.")
    verify_civil_corpus(ROOT, corpora)
    if (ROOT / "scripts/onboard_national_source.py").is_file():
        from onboard_national_source import verify_corpus_national_tree

        try:
            nat_shards = verify_corpus_national_tree(ROOT)
        except ValueError as error:
            raise RuntimeError(str(error)) from error
        if nat_shards:
            print(f"Verified SHA-256 checksums and skeleton parity for {nat_shards} corpus/national shard(s).")


def project_lean_modules() -> list[str]:
    """Enumerate source modules independently of the root library's imports."""
    paths = sorted((ROOT / "CnLaw").rglob("*.lean")) + [ROOT / "CnLaw.lean", ROOT / "Main.lean"]
    from sync_registry import is_advisory_norm_module

    modules = []
    for path in paths:
        if path == ROOT / "CnLaw" / "AxiomAudit.lean" or is_advisory_norm_module(path):
            continue
        parts = path.relative_to(ROOT).with_suffix("").parts
        if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", part) for part in parts):
            raise RuntimeError(f"Unsupported Lean module path: {path.relative_to(ROOT)}")
        modules.append(".".join(parts))
    return modules


def run_native_inventory_query(command: str, modules: list[str] | None = None) -> object:
    """Run the pinned Lean parser/metadata helper and require machine-readable output."""
    # Only compile the inventory helper itself, which depends on Lean alone.
    # Lake checks the target for this checkout before every use. The same
    # source parser and compiled-environment audit still run on every module.
    native = ""
    if modules and sys.platform == "linux" and os.environ.get("CNLAW_NATIVE_INVENTORY") == "1":
        library = run_cmd(lean_cmd("lake -q query +CnLawNormVerify.Inventory:dynlib"),
                          display_output=False).strip()
        if not library or "\n" in library or not library.endswith(".so"):
            raise RuntimeError("Lake did not return an inventory shared library")
        native = f" --load-dynlib={shlex.quote(library)}"
    else:
        run_cmd(lean_cmd("lake build CnLawNormVerify.Inventory"), display_output=False)
    helper = "import CnLawNormVerify.Inventory\n"
    imports = "\n".join(f"import {module}" for module in modules or [])
    source = imports + "\n" + helper + "\nopen Lean Elab Command\n" + command + "\n"
    output = run_cmd(
        # This machine-readable inventory also imports deprecated compatibility
        # modules deliberately. Ordinary compilation and changed-file conformance
        # still report their use; silence only this built-in warning for JSON.
        lean_cmd(f"lake env lean -j4{native} -Dlinter.deprecated.module=false --stdin"),
        input_text=source, display_output=False,
    )
    try:
        return json.loads(output)
    except json.JSONDecodeError as error:
        raise RuntimeError("Native Lean inventory returned malformed JSON.") from error


def read_active_audit_declarations(audit_path: pathlib.Path) -> set[str]:
    path_literal = json.dumps(lean_file_path(audit_path), ensure_ascii=False)
    result = run_native_inventory_query(
        "run_cmd do\n"
        f"  let names ← liftIO <| CnLawAudit.parseAudit (← Lean.getEnv) {path_literal}\n"
        "  liftIO <| IO.println <| Lean.Json.compress <| Lean.toJson (names.map Lean.Name.toString)"
    )
    if not isinstance(result, list) or any(not isinstance(name, str) or not name for name in result):
        raise RuntimeError("Native Lean audit parser returned invalid declaration names.")
    return set(result)


def collect_native_theorems(
    modules: list[str], replays: list[pathlib.Path] | None = None,
) -> tuple[list[str], dict[str, set[str]], set[str]]:
    module_names = "#[" + ", ".join(f"`{module}" for module in modules) + "]"
    root_literal = json.dumps(lean_file_path(ROOT), ensure_ascii=False)
    audit_literal = json.dumps(lean_file_path(ROOT / "CnLaw" / "AxiomAudit.lean"), ensure_ascii=False)
    replay_paths = ", ".join(json.dumps(lean_file_path(p), ensure_ascii=False) for p in replays or [])
    result = run_native_inventory_query(
        f"run_cmd CnLawAudit.collectInventory {root_literal} {module_names} {audit_literal} #[{replay_paths}]",
        modules,
    )
    if not isinstance(result, dict) or not isinstance(result.get("theorems"), list):
        raise RuntimeError("Native Lean inventory returned invalid theorem records.")
    by_file: dict[str, set[str]] = {module.replace(".", "/") + ".lean": set() for module in modules}
    public: set[str] = set()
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
        if name in public:
            raise RuntimeError(f"Duplicate native theorem record: {name}")
        public.add(name)
        by_file[record["module"].replace(".", "/") + ".lean"].add(name)
    audited = result.get("audited")
    if not isinstance(audited, list) or any(not isinstance(name, str) or not name for name in audited):
        raise RuntimeError("Native Lean inventory returned invalid audit declarations.")
    if not public:
        raise RuntimeError("Native Lean inventory found no public theorems.")
    print(f"Verified native inventory: {len(public)} explicit public theorems in {len(modules)} source modules.")
    return sorted(public), by_file, set(audited)


def judgment_replays() -> list[pathlib.Path]:
    directory = ROOT / "scripts" / "judgments"
    return sorted((p for p in directory.glob("*.lean") if p.is_file()), key=lambda p: p.name)


def run_judgment_replays(replays: list[pathlib.Path]) -> None:
    for path in replays:
        relative = path.relative_to(ROOT).as_posix()
        try:
            run_cmd(lean_cmd(f"lake env lean --run {shlex.quote(relative)}"), cwd=ROOT)
        except RuntimeError as error:
            raise RuntimeError(f"Judgment replay failed: {relative}") from error


def normverify_lean_files(root: pathlib.Path = ROOT) -> list[pathlib.Path]:
    """Enumerate CnLawNormVerify and generated advisory NormVerify Lean files."""
    from sync_registry import is_advisory_norm_module

    files: list[pathlib.Path] = []
    if (root / "CnLawNormVerify.lean").is_file():
        files.append(root / "CnLawNormVerify.lean")
    if (root / "CnLawNormVerify").is_dir():
        files.extend(sorted((root / "CnLawNormVerify").rglob("*.lean")))
    if (root / "CnLaw").is_dir():
        files.extend(p for p in sorted((root / "CnLaw").rglob("*.lean")) if is_advisory_norm_module(p))
    return files


def check_no_sorry_or_custom_axiom(replays: list[pathlib.Path] | None = None) -> None:
    normverify_extra = sorted((ROOT / "CnLawNormVerify").rglob("*.lean")) if (ROOT / "CnLawNormVerify").is_dir() else []
    if (ROOT / "CnLawNormVerify.lean").is_file():
        normverify_extra.append(ROOT / "CnLawNormVerify.lean")
    lean_files = sorted((ROOT / "CnLaw").rglob("*.lean")) + [ROOT / "CnLaw.lean", ROOT / "Main.lean"] + normverify_extra
    lean_files.extend(replays or [])
    bad_hits: list[str] = []
    sorry_pat = re.compile(r"\b(sorry|sorryAx|admit|native_decide)\b")
    axiom_pat = re.compile(r"(?:^|\s)(?:(?:private|protected|noncomputable|@\[[^\]]*\])\s+)*axiom\s+")

    for f in lean_files:
        raw = f.read_text(encoding="utf-8")
        # Comment and string removal never concatenates identifier parts.
        if not any(word in raw for word in ("sorry", "admit", "native_decide", "axiom")):
            continue
        cleaned = strip_lean_comments_and_strings(raw)
        if sorry_pat.search(cleaned):
            bad_hits.append(f"{f.relative_to(ROOT)}: contains sorry/sorryAx/admit/native_decide")
        if "axiom" in cleaned and axiom_pat.search(cleaned):
            bad_hits.append(f"{f.relative_to(ROOT)}: contains custom axiom declaration")

    if bad_hits:
        raise RuntimeError("Forbidden proof placeholders found:\n  " + "\n  ".join(bad_hits))
    print(
        f"Verified {len(lean_files)} Lean files: 0 sorry/sorryAx/admit, "
        "0 custom axiom declarations."
    )


def verify_scanner_matches_native_inventory(
    public_theorems: list[str],
    root: pathlib.Path = ROOT,
) -> None:
    """Fail closed if the fast Python theorem scanner in sync_registry diverges from Lean's native inventory."""
    import sync_registry

    scanned = set(sync_registry.discover_public_theorems(root))
    native = set(public_theorems)
    if scanned != native:
        missing = sorted(native - scanned)[:20]
        extra = sorted(scanned - native)[:20]
        raise RuntimeError(
            "sync_registry.discover_public_theorems diverged from Lean's native theorem inventory "
            f"(missing={missing!r}, extra={extra!r})"
        )


def render_live_audit_source(
    modules: list[str],
    public_theorems: list[str],
    file_to_theorems: dict[str, set[str]],
) -> str:
    """Build a self-contained Lean audit script covering every live explicit public theorem."""
    import_mods = [
        mod for mod in modules
        if file_to_theorems.get(mod.replace(".", "/") + ".lean")
    ]
    if not import_mods:
        import_mods = [mod for mod in modules if mod != "Main"]
    lines = [f"import {mod}" for mod in sorted(import_mods)]
    lines.append("")
    for decl in sorted(public_theorems):
        lines.append(f"#print axioms {decl}")
    return "\n".join(lines) + "\n"


def verify_axiom_audit_and_fault_decls(
    public_theorems: list[str],
    file_to_theorems: dict[str, set[str]],
    audited: set[str] | None = None,
    *,
    require_manifest_coverage: bool = True,
) -> set[str]:
    if audited is None:
        audited = read_active_audit_declarations(ROOT / "CnLaw" / "AxiomAudit.lean")

    missing_audit = [thm for thm in public_theorems if thm not in audited]
    if missing_audit and require_manifest_coverage:
        raise RuntimeError(
            "Public theorems missing from CnLaw/AxiomAudit.lean:\n  " + "\n  ".join(missing_audit)
        )

    from build_skeleton import SEMANTIC_FAULTS  # noqa: E402

    missing_fault_decls = []
    for f in SEMANTIC_FAULTS:
        decl = f["lean_decl"]
        lfile = f["lean_file"]
        if lfile not in file_to_theorems or decl not in file_to_theorems[lfile]:
            missing_fault_decls.append(f"{decl} (expected in {lfile})")
    if missing_fault_decls:
        raise RuntimeError(
            "SEMANTIC_FAULTS declarations missing from declared Lean files:\n  "
            + "\n  ".join(missing_fault_decls)
        )
    if missing_audit:
        print(
            f"Note: CnLaw/AxiomAudit.lean has {len(audited)} manifest entries vs {len(public_theorems)} "
            f"live public theorems ({len(missing_audit)} pending post-merge --sync-audit refresh); "
            f"all {len(public_theorems)} live theorems will be kernel-audited directly."
        )
    else:
        print(
            f"Verified AxiomAudit.lean coverage ({len(public_theorems)} public theorems) "
            f"and {len(SEMANTIC_FAULTS)} SEMANTIC_FAULTS declarations."
        )
    return audited


def verify_axiom_output_allowlist(audit_out: str, expected_decls: set[str]) -> None:
    """Require a complete Lean audit record for every active ``#print axioms``.

    Lean emits either a possibly wrapped axiom list or an explicit axiom-free
    record. Parse the entire output so an empty, truncated or changed output
    format cannot silently pass the allowlist check.
    """
    if not expected_decls:
        raise RuntimeError("Axiom audit has no expected declarations.")

    allowed_axioms = {"propext", "Classical.choice", "Quot.sound"}
    # Match the surrounding record once and look up the exact canonical
    # name in the inventory. Apostrophes are legal even at the end of a
    # declaration name. Keep the inventory-driven parser for unusual
    # quoted identifiers containing a possible record separator or newline.
    names_pattern = r"[^\n]+?"
    if any("\n" in name or re.search(r"'[ \t]+", name) for name in expected_decls):
        names_pattern = "|".join(re.escape(name) for name in sorted(expected_decls, key=len, reverse=True))
    record_re = re.compile(
        rf"'(?P<decl>{names_pattern})'[ \t]+(?:"
        r"does not depend on any axioms|"
        r"depends on axioms:\s*\[(?P<axioms>[^\[\]]*)\])(?=\s|$)"
    )
    seen: set[str] = set()
    pos = 0
    while pos < len(audit_out):
        if audit_out[pos].isspace():
            pos += 1
            continue
        match = record_re.match(audit_out, pos)
        if match is None:
            unknown = re.match(r"'([^'\n]+)'[ \t]+(?:depends on axioms:|does not depend on any axioms)", audit_out[pos:])
            if unknown and unknown.group(1) not in expected_decls:
                raise RuntimeError(f"Unexpected declaration in axiom audit output: {unknown.group(1)}")
            excerpt = audit_out[pos:pos + 160]
            raise RuntimeError(f"Malformed or unexpected axiom audit output: {excerpt!r}")

        decl = match.group("decl")
        if decl not in expected_decls:
            raise RuntimeError(f"Unexpected declaration in axiom audit output: {decl}")
        if decl in seen:
            raise RuntimeError(f"Duplicate declaration in axiom audit output: {decl}")
        seen.add(decl)

        axioms = match.group("axioms")
        items = [x.strip() for x in axioms.split(",")] if axioms and axioms.strip() else []
        if any(not item for item in items):
            raise RuntimeError(f"Malformed axiom list for {decl}: {axioms!r}")
        disallowed = [x for x in items if x not in allowed_axioms]
        if disallowed:
            raise RuntimeError(f"Disallowed axioms detected for {decl}: {disallowed}")
        pos = match.end()

    missing = expected_decls - seen
    if missing:
        raise RuntimeError("Declarations missing from axiom audit output:\n  " + "\n  ".join(sorted(missing)))


def build_explicit_targets(targets: list[str]) -> None:
    """Build explicit Lean module targets within the Windows CreateProcess UTF-16 budget."""
    if not targets:
        return
    if os.name != "nt":
        run_cmd(lean_cmd("lake build " + " ".join(targets)))
        return
    limit = 32767
    prefix = subprocess.list2cmdline(lean_cmd("lake build"))
    base = len(prefix.encode("utf-16-le", errors="surrogatepass")) // 2 + 1
    used = base
    batch: list[str] = []
    for target in targets:
        cost = 1 + len(target)
        if base + cost > limit:
            raise RuntimeError(
                f"Lean build target {target[:80]!r} exceeds Windows command-line limit "
                f"({base + cost} UTF-16 units, limit {limit})."
            )
        if batch and used + cost > limit:
            run_cmd(lean_cmd("lake build " + " ".join(batch)))
            batch = []
            used = base
        batch.append(target)
        used += cost
    if batch:
        run_cmd(lean_cmd("lake build " + " ".join(batch)))


def verify_normverify_axiom_audit(root: pathlib.Path = ROOT) -> None:
    """Kernel-audit all public theorems in CnLawNormVerify and CnLaw/Generated/**/NormVerify.lean (#2034)."""
    import sync_registry

    files = normverify_lean_files(root)
    if not files:
        return
    modules: list[str] = []
    root_main_modules: set[str] = set()
    scanned_theorems: set[str] = set()
    root_main_pat = re.compile(r"(?m)^def\s+main\b")
    for path in files:
        parts = path.relative_to(root).with_suffix("").parts
        if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", part) for part in parts):
            raise RuntimeError(f"Unsupported NormVerify Lean module path: {path.relative_to(root)}")
        mod = ".".join(parts)
        modules.append(mod)
        raw = path.read_text(encoding="utf-8")
        scanned_theorems.update(sync_registry.scan_public_theorems_in_source(raw))
        if root_main_pat.search(strip_lean_comments_and_strings(raw)):
            root_main_modules.add(mod)

    build_explicit_targets(modules)

    primary_batch: list[str] = []
    isolated_batches: list[list[str]] = []
    seen_root_main = False
    for mod in modules:
        if mod in root_main_modules:
            if not seen_root_main:
                seen_root_main = True
                primary_batch.append(mod)
            else:
                isolated_batches.append([mod])
        else:
            primary_batch.append(mod)

    inventory_batches = ([primary_batch] if primary_batch else []) + isolated_batches
    file_to_theorems: dict[str, set[str]] = {mod.replace(".", "/") + ".lean": set() for mod in modules}
    public_theorems: set[str] = set()
    for batch in inventory_batches:
        batch_set = set(batch)
        mod_array = "#[" + ", ".join(f"`{m}" for m in batch) + "]"
        query = (
            "run_cmd do\n"
            "  let env ← Lean.getEnv\n"
            f"  let targets : Array Lean.Name := {mod_array}\n"
            "  for mod in targets do\n"
            "    unless env.header.moduleNames.contains mod do\n"
            "      Lean.throwError \"NormVerify module was not imported: {mod}\"\n"
            "  let mut entries : Array Lean.Json := #[]\n"
            "  for (name, ci) in env.constants.toList do\n"
            "    if let some idx := env.getModuleIdxFor? name then\n"
            "      let mod := env.header.moduleNames[idx.toNat]!\n"
            "      if targets.contains mod then\n"
            "        if (match ci with | .axiomInfo _ => true | _ => false) then\n"
            "          Lean.throwError \"Custom axiom forbidden in NormVerify module {mod}: {name}\"\n"
            "        if ci.isTheorem && !Lean.isPrivateName name && !env.isProjectionFn name then\n"
            "          if (← Lean.findDeclarationRangesCore? name).isSome then\n"
            "            entries := entries.push <| Lean.Json.mkObj [\n"
            "              (\"name\", Lean.toJson name.toString),\n"
            "              (\"module\", Lean.toJson mod.toString)]\n"
            "  liftIO <| IO.println <| Lean.Json.compress <| Lean.Json.mkObj [(\"theorems\", Lean.toJson entries)]"
        )
        result = run_native_inventory_query(query, batch)
        if not isinstance(result, dict) or not isinstance(result.get("theorems"), list):
            raise RuntimeError("Native Lean inventory returned invalid NormVerify theorem records.")
        for record in result["theorems"]:
            if (
                not isinstance(record, dict)
                or not isinstance(record.get("name"), str)
                or not record["name"]
                or record.get("module") not in batch_set
            ):
                raise RuntimeError(f"Invalid native NormVerify theorem record: {record!r}")
            name = record["name"]
            if name in public_theorems:
                raise RuntimeError(f"Duplicate native NormVerify theorem record: {name}")
            public_theorems.add(name)
            file_to_theorems[record["module"].replace(".", "/") + ".lean"].add(name)

    native_set = set(public_theorems)
    if scanned_theorems != native_set:
        missing = sorted(native_set - scanned_theorems)[:20]
        extra = sorted(scanned_theorems - native_set)[:20]
        raise RuntimeError(
            "Python theorem scanner diverged from Lean native inventory on NormVerify modules "
            f"(missing={missing!r}, extra={extra!r})"
        )
    if not native_set:
        raise RuntimeError("NormVerify axiom audit found no public theorems.")

    # Keep modules with independent root-level main declarations separate
    # through both inventory collection and the final #print axioms queries.
    for batch in inventory_batches:
        batch_names = {name for mod in batch
                       for name in file_to_theorems[mod.replace(".", "/") + ".lean"]}
        if not batch_names:
            continue
        norm_audit_source = render_live_audit_source(batch, sorted(batch_names), file_to_theorems)
        norm_audit_out = run_cmd(
            lean_cmd("lake env lean --stdin"),
            input_text=norm_audit_source,
            display_output=False,
        )
        if "sorryAx" in norm_audit_out:
            raise RuntimeError("NormVerify axiom audit detected sorryAx!")
        if "error:" in norm_audit_out:
            raise RuntimeError("NormVerify axiom audit reported errors!")
        verify_axiom_output_allowlist(norm_audit_out, batch_names)
    print(
        f"Verified kernel axiom allowlist {{propext, Classical.choice, Quot.sound}} "
        f"for all {len(native_set)} NormVerify public theorems across {len(modules)} modules."
    )


def verify_generated_examples() -> None:
    """Compile independent examples against the already built project."""
    from test_article_order import lean_article_order_checks
    from tax_schedules import comprehensive_schedule_check
    from norm_batch import CorpusIndex, compile_lines, render_lean
    from retirement_appendices import CORPUS_ID, lean_appendix_checks

    run_cmd(lean_cmd("lake env lean --stdin"), input_text=lean_article_order_checks())
    index = CorpusIndex()
    for fixture, expected in (("norm_candidates.jsonl", [1, 2]), ("norm_excerpt.jsonl", [1])):
        with (ROOT / "scripts/tests/fixtures" / fixture).open("rb") as candidates:
            batch = compile_lines(candidates, index)
        if [record["line"] for record in batch["accepted"]] != expected:
            raise RuntimeError(f"Unexpected accepted records in the norm compiler fixture {fixture}")
        run_cmd(lean_cmd("lake env lean --stdin"), input_text=render_lean(batch, index))
    corpus = (ROOT / "corpus" / "income_tax_law.md").read_text(encoding="utf-8")
    run_cmd(lean_cmd("lake env lean --stdin"), input_text=comprehensive_schedule_check(corpus))
    print("Verified both income-tax schedules and the Lean comprehensive-income formula.")
    retirement = (ROOT / "corpus" / f"{CORPUS_ID}.md").read_text(encoding="utf-8")
    run_cmd(lean_cmd("lake env lean --stdin"), input_text=lean_appendix_checks(retirement))
    print("Verified all four retirement appendices against the Lean retirement formulas.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Unified end-to-end verification suite for lean-cn-law.")
    parser.add_argument(
        "--strict-audit-manifest",
        action="store_true",
        help="Require CnLaw/AxiomAudit.lean on disk to match the auto-generated full manifest byte-for-byte.",
    )
    parser.add_argument(
        "--external-regressions",
        action="store_true",
        help="CI only: scripts/tests run on separate required regression workers.",
    )
    args = parser.parse_args(argv)

    import sync_registry

    verify_corpus_checksums()
    from income_tax_tables import verify_income_tax_tables

    verify_income_tax_tables(ROOT)
    if not args.external_regressions:
        run_cmd([sys.executable, "-m", "unittest", "discover", "-s", "scripts/tests"])
    else:
        print("scripts/tests delegated to required isolated CI regression workers.")
    run_cmd([sys.executable, "scripts/build_skeleton.py", "--check"])
    run_cmd([sys.executable, "scripts/sync_contributors.py", "--check"])
    run_cmd([sys.executable, "-m", "unittest", "discover", "-s", "scripts", "-p", "test_*.py"])
    from draft_replay import render as render_draft, replay as replay_draft

    for directory in ("draft_labor", "draft_schedule"):
        evidence = ROOT / "results" / directory
        source, names = render_draft(json.loads((evidence / "result.json").read_bytes()))
        if not names or source.encode() != (evidence / "Replay.lean").read_bytes():
            raise RuntimeError(f"Missing or stale draft replay in {directory}")
        replay_draft(source, names)
        print(f"Verified {len(names)} draft arithmetic claims in {directory}.")
    replays = judgment_replays()
    check_no_sorry_or_custom_axiom(replays)
    modules = project_lean_modules()
    build_project_modules(modules)
    # Keep local verification sequential. The CI examples use stdin, no
    # output modules, and none depend on the inventory helper's Lake target.
    if args.external_regressions:
        with ThreadPoolExecutor(max_workers=1) as pool:
            examples = pool.submit(verify_generated_examples)
            inventory = collect_native_theorems(modules, replays)
            examples.result()
    else:
        inventory = collect_native_theorems(modules, replays)
        verify_generated_examples()
    public_theorems, file_to_theorems, audited_decls = inventory
    verify_scanner_matches_native_inventory(public_theorems, ROOT)
    verify_axiom_audit_and_fault_decls(
        public_theorems,
        file_to_theorems,
        audited_decls,
        require_manifest_coverage=args.strict_audit_manifest,
    )
    run_cmd(lean_cmd("lake exe cnlaw-audit"))
    if args.strict_audit_manifest:
        expected_manifest = sync_registry.render_axiom_audit(ROOT)
        actual_manifest = (ROOT / "CnLaw" / "AxiomAudit.lean").read_text(encoding="utf-8").replace("\r\n", "\n")
        if actual_manifest != expected_manifest:
            raise RuntimeError(
                "CnLaw/AxiomAudit.lean is out of sync with auto-generated manifest; "
                "run `python scripts/sync_registry.py --sync-audit`."
            )
        audit_out = run_cmd(lean_cmd("lake env lean CnLaw/AxiomAudit.lean"), display_output=False)
        expected_set = audited_decls
    else:
        live_audit_source = render_live_audit_source(modules, public_theorems, file_to_theorems)
        audit_out = run_cmd(
            lean_cmd("lake env lean --stdin"),
            input_text=live_audit_source,
            display_output=False,
        )
        expected_set = set(public_theorems)
    if "sorryAx" in audit_out:
        raise RuntimeError("Axiom audit detected sorryAx!")
    if "error:" in audit_out:
        raise RuntimeError("Axiom audit reported errors!")
    verify_axiom_output_allowlist(audit_out, expected_set)
    print(
        f"Verified kernel axiom allowlist {{propext, Classical.choice, Quot.sound}} "
        f"for all {len(expected_set)} public theorems."
    )
    verify_normverify_axiom_audit(ROOT)
    run_judgment_replays(replays)
    print("\nALL VERIFICATION CHECKS PASSED SUCCESSFULLY.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
