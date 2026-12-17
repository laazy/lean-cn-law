"""Required incremental architecture check; semantic agreement is a separate advisory."""
import argparse
import hashlib
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TRANSITION_MANIFEST = Path(__file__).resolve().with_name("semantics_conformance_transition.json")
NORMVERIFY_TRANSITION_MANIFEST = Path(__file__).resolve().with_name("normverify_transition.json")
ANTI_BYPASS_TRANSITION_MANIFEST = Path(__file__).resolve().with_name("anti_bypass_transition.json")
ANTI_BYPASS_GUARDED_INFRA = (
    "CnLaw/Kernel/",
    "CnLawNormVerify/",
    "scripts/verification/",
    "scripts/check_semantics_conformance.py",
    "scripts/verify",
    ".github/workflows/",
    ".agents/skills/",
)
sys.path.insert(0, str(ROOT / "scripts"))


def complete_source_articles(source: dict):
    """Read independently pinned source articles; no model quotation as authority."""
    text = source.get("complete_text")
    if text is None:
        return []
    from parsers import parse_single_markdown
    manifest = (ROOT / text["manifest"]).resolve()
    file = (manifest.parent / text["file"]).resolve()
    if not (manifest.is_relative_to(ROOT / "corpus") and file.is_relative_to(ROOT / "corpus")):
        raise ValueError("Complete source evidence must be in the corpus")
    [row] = [r for r in json.loads(manifest.read_text(encoding="utf-8"))
             if r["file"] == text["file"]]
    if (row.get("law_id"), row.get("edition"), row.get("kind")) != (
            source["law"], source["edition"], "consolidated_edition"):
        raise ValueError(f"Complete source does not attest the registered law edition: {file}")
    raw = file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["body_sha256"]:
        raise ValueError(f"Complete source digest mismatch: {file}")
    return parse_single_markdown(source["law"], file, file.relative_to(ROOT).as_posix(), source_bytes=raw)


def complete_source_rows(source: dict) -> list[str]:
    """Lean source anchors for the independent structural check."""
    from parsers import lean_article_id, child_paths, ITEM_RE, parse_cn_numeral
    articles = complete_source_articles(source)
    q = lambda x: json.dumps(x, ensure_ascii=False)
    result = []
    for article in articles:
        article_id = lean_article_id(article.article_no)
        paragraphs = "[" + ", ".join(q(str(p.para_no)) for p in article.paragraphs) + "]"
        children = json.dumps(child_paths(article))
        def add(path: str, quote: str) -> None:
            if quote.strip():
                result.append(f"⟨⟨⟨.registered {q(source['law'])}, {q(source['edition'])}, "
                              f"{article_id}, {q(path)}⟩, {q(quote)}⟩, {paragraphs}, {children}⟩")
        add("0", article.full_text)
        for para in article.paragraphs:
            add(str(para.para_no), "\n".join([para.text, *para.items]))
            for item in para.items:
                label = ITEM_RE.match(item)
                if label:
                    n = parse_cn_numeral(label.group(1) or label.group(2))
                    add(f"{para.para_no}.{n}", item)
    return result


def structural_snapshot_inputs() -> tuple[list[str], str, str]:
    """Reuse independently reviewed snapshot metadata; import skeletons only."""
    records = json.loads((ROOT / "scripts/norm_verify_registrations.json").read_text(encoding="utf-8"))["sources"]
    imports, values, complete = set(), [], []
    for source in records:
        statute, fingerprint = source["statute"], source["fingerprint"]
        for decl in (statute, fingerprint):
            if not all(part.isidentifier() for part in decl.split(".")):
                raise ValueError(f"Invalid structural source declaration: {decl}")
            imports.add(decl.rsplit(".", 1)[0])
        quote = lambda key: json.dumps(source[key], ensure_ascii=False)
        values.append(f"⟨⟨{quote('law')}, {quote('edition')}⟩, {statute}, "
                      f"{quote('effective')}, {fingerprint}, {quote('sha256')}⟩")
        complete.extend(complete_source_rows(source))
    # Bound elaboration depth without changing the Lean proof budget.
    chunks = ["[" + ",\n".join(complete[i:i+64]) + "]" for i in range(0,len(complete),64)]
    rendered_complete = "(List.flatten [" + ",\n".join(chunks) + "])"
    return sorted(imports), "[" + ", ".join(values) + "]", rendered_complete


def registered_law_catalog_inputs(root: Path = ROOT) -> str:
    """Render registered `(law_id, title_zh)` pairs from corpus manifest and national index."""
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def unique_fields(fields):
        obj = dict(fields)
        if len(obj) != len(fields):
            raise ValueError("duplicate JSON field")
        return obj

    def add_source(filename: str, id_key: str, primary: str, *optional: str) -> None:
        try:
            data = json.loads((root / filename).read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
        except (OSError, ValueError) as exc:
            raise ValueError(f"{filename}: cannot load registered law catalog: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"{filename}: expected a JSON object")
        for bucket in (primary, *optional):
            entries = data.get(bucket, [])
            if not isinstance(entries, list):
                raise ValueError(f"{filename}: {bucket} must be a list")
            if bucket == primary and not entries:
                raise ValueError(f"{filename}: missing or empty {bucket}")
            for index, entry in enumerate(entries):
                location = f"{filename}: {bucket}[{index}]"
                if not isinstance(entry, dict):
                    raise ValueError(f"{location} must be an object")
                for key in (id_key, "title_zh"):
                    value = entry.get(key)
                    if not isinstance(value, str) or not value.strip():
                        raise ValueError(f"{location}.{key} must be a non-empty string")
                row = (entry[id_key].strip(), entry["title_zh"].strip())
                if row not in seen:
                    seen.add(row)
                    pairs.append(row)

    add_source("corpus/manifest.json", "id", "corpora", "historical_editions")
    add_source("reports/national_300_skeleton_index.json", "law_id", "statutes")
    q = lambda x: json.dumps(x, ensure_ascii=False)
    rendered = [f"({q(lid)}, {q(title)})" for lid, title in pairs]
    chunks = ["[" + ",\n".join(rendered[i:i + 64]) + "]" for i in range(0, len(rendered), 64)]
    return "(List.flatten [" + ",\n".join(chunks) + "])"


def _is_positive_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def load_transition_config(manifest_path: Path = TRANSITION_MANIFEST) -> dict | None:
    """Load and validate the bounded pre-#1864 transition manifest; None restores full strictness."""
    if not manifest_path.is_file():
        return None
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Transition manifest must be a JSON object: {manifest_path}")
    expires_raw = data.get("expires_on")
    if not isinstance(expires_raw, str):
        raise ValueError(f"Transition manifest missing string expires_on: {manifest_path}")
    date.fromisoformat(expires_raw)
    grandfathered = data.get("grandfathered_prs", [])
    excluded = data.get("excluded_negative_controls", [])
    if not isinstance(grandfathered, list) or not all(_is_positive_int(n) for n in grandfathered):
        raise ValueError(f"Transition manifest grandfathered_prs must be positive ints: {manifest_path}")
    if not isinstance(excluded, list) or not all(_is_positive_int(n) for n in excluded):
        raise ValueError(f"Transition manifest excluded_negative_controls must be positive ints: {manifest_path}")
    overlap = sorted(set(grandfathered) & set(excluded))
    if overlap:
        raise ValueError(f"Transition manifest lists excluded negative controls as grandfathered: {overlap}")
    return {
        "expires_on": expires_raw,
        "grandfathered_prs": frozenset(grandfathered),
        "excluded_negative_controls": frozenset(excluded),
    }


def detect_pr_number(explicit_pr: int | None = None, environ: dict[str, str] | None = None) -> int | None:
    """Resolve the current PR number from CLI override or GitHub Actions pull_request payload."""
    if explicit_pr is not None:
        if not _is_positive_int(explicit_pr):
            raise ValueError(f"--pr-number must be a positive integer, got {explicit_pr!r}")
        return explicit_pr
    env = os.environ if environ is None else environ
    if env.get("GITHUB_EVENT_NAME") not in {"pull_request", "pull_request_target"}:
        return None
    event_path = env.get("GITHUB_EVENT_PATH")
    if not event_path:
        return None
    path = Path(event_path)
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pr = payload.get("pull_request") if isinstance(payload, dict) else None
    number = pr.get("number") if isinstance(pr, dict) else None
    return number if _is_positive_int(number) else None


def is_grandfathered_pr(
    pr_number: int | None,
    *,
    today: date | None = None,
    manifest_path: Path = TRANSITION_MANIFEST,
) -> tuple[bool, str | None]:
    """Return (True, expires_on) only for an explicitly listed pre-#1864 PR within the active window."""
    if pr_number is None:
        return (False, None)
    config = load_transition_config(manifest_path)
    if config is None:
        return (False, None)
    current_day = datetime.now(timezone.utc).date() if today is None else today
    expires = date.fromisoformat(config["expires_on"])
    if current_day > expires:
        return (False, None)
    if pr_number in config["excluded_negative_controls"]:
        return (False, None)
    if pr_number in config["grandfathered_prs"]:
        return (True, config["expires_on"])
    return (False, None)


def new_gate_transition(pr_number: int | None, paths: set[str], *,
                        today: date | None = None,
                        manifest_path: Path = NORMVERIFY_TRANSITION_MANIFEST) -> tuple[bool, str | None]:
    """Only frozen topical PR scopes receive #2074-specific transition relief."""
    active, expires = is_grandfathered_pr(pr_number, today=today, manifest_path=manifest_path)
    if not active:
        return False, None
    config = json.loads(manifest_path.read_text(encoding="utf-8"))
    allowed = config.get("semantics_paths", {}).get(str(pr_number), [])
    semantics = {p for p in paths if p.startswith("CnLaw/Semantics/") and p.endswith(".lean")}
    infrastructure = ("CnLaw/Kernel/", "CnLawNormVerify/", "scripts/",
                      ".github/workflows/", ".agents/skills/")
    if (not isinstance(allowed, list) or not all(isinstance(p, str) for p in allowed)
            or not semantics or not semantics <= set(allowed)
            or any(p.startswith(infrastructure) for p in paths)):
        return False, None
    return True, expires


def new_gate_transition_for_base(base: str, pr_number: int | None) -> tuple[bool, str | None]:
    # No Git diff or scope probe is needed for an unlisted PR or expired window.
    # This also prevents an unrelated CI run's PR environment from activating
    # transition-specific probes in the existing architecture check.
    if not is_grandfathered_pr(pr_number, manifest_path=NORMVERIFY_TRANSITION_MANIFEST)[0]:
        return False, None
    paths = set(subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD"], cwd=ROOT
    ).decode().split("\0"))
    return new_gate_transition(pr_number, paths)


def anti_bypass_transition(
    pr_number: int | None,
    paths: set[str],
    *,
    today: date | None = None,
    manifest_path: Path = ANTI_BYPASS_TRANSITION_MANIFEST,
) -> tuple[bool, str | None]:
    """Only frozen topical PR scopes receive #2348 anti-bypass transition relief."""
    active, expires = is_grandfathered_pr(pr_number, today=today, manifest_path=manifest_path)
    if not active:
        return False, None
    config = json.loads(manifest_path.read_text(encoding="utf-8"))
    allowed = config.get("semantics_paths", {}).get(str(pr_number), [])
    semantics = {p for p in paths if p.startswith("CnLaw/Semantics/") and p.endswith(".lean")}
    if (not isinstance(allowed, list) or not all(isinstance(p, str) for p in allowed)
            or not semantics or not semantics <= set(allowed)
            or any(p.startswith(ANTI_BYPASS_GUARDED_INFRA) for p in paths)):
        return False, None
    return True, expires


def anti_bypass_transition_for_base(base: str, pr_number: int | None) -> tuple[bool, str | None]:
    if not is_grandfathered_pr(pr_number, manifest_path=ANTI_BYPASS_TRANSITION_MANIFEST)[0]:
        return False, None
    paths = set(subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD"], cwd=ROOT
    ).decode().split("\0"))
    return anti_bypass_transition(pr_number, paths)


def changed_modules(base):
    output = subprocess.check_output(
        ["git", "diff", "--name-only", "-z", "--diff-filter=ACMR", base, "HEAD", "--", "CnLaw/Semantics"],
        cwd=ROOT,
    )
    return sorted({p[:-5].replace("/", ".") for p in output.decode().split("\0") if p.endswith(".lean")})


def scripts_lean_violations(base, root=ROOT, head="HEAD"):
    """Legacy Lean scripts can shrink; new Lean belongs to a library or test target."""
    changes = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", "--diff-filter=AMT",
         base, head, "--", ":(icase,glob)scripts/**/*.lean"], cwd=root,
    )
    violations = []
    for path in filter(None, changes.decode().split("\0")):
        before = subprocess.run(["git", "show", f"{base}:{path}"], cwd=root,
                                capture_output=True, check=False)
        after = subprocess.check_output(["git", "show", f"{head}:{path}"], cwd=root)
        # Require an ordered byte-line subsequence, so migrations can remove
        # legacy material but cannot add or rewrite Lean inside scripts.
        old_lines = iter(before.stdout.splitlines(keepends=True))
        if before.returncode or not all(
            any(new == old for old in old_lines) for new in after.splitlines(keepends=True)
        ):
            violations.append(path)
    return violations


def edition_owner_candidates(root=ROOT) -> set[str]:
    """Find import candidates, not owners. Lean checks actual compiled attributes.

    Keep dedicated Editions modules visible for older direct metadata. An explicit
    family attribute in an ordinary single-file topic must also be visible even
    if a new duplicate owner deliberately does not import it.
    """
    return {".".join(p.relative_to(root).with_suffix("").parts)
            for p in (root / "CnLaw/Semantics").rglob("*.lean")
            if p.name == "Editions.lean" or
            "legal_edition_family" in p.read_text(encoding="utf-8")}


def organization_owner_candidates(root=ROOT) -> set[str]:
    """Load explicit owner/adapter candidates; compiled attributes decide identity.

    This does not search source for institution names or classify legal content.
    """
    return {".".join(p.relative_to(root).with_suffix("").parts)
            for p in (root / "CnLaw/Semantics").rglob("*.lean")
            if "legal_organization" in p.read_text(encoding="utf-8")}


def changed_edition_candidates(changed: list[str], candidates: set[str],
                               base: str | None, root=ROOT) -> set[str]:
    """Also inspect previous text so deleting a family marker cannot hide its consumers."""
    result = set(changed) & candidates
    if base is not None:
        for module in set(changed) - result:
            path = module.replace(".", "/") + ".lean"
            previous = subprocess.run(["git", "show", f"{base}:{path}"], cwd=root,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      check=False)
            if previous.returncode == 0 and b"legal_edition_family" in previous.stdout:
                result.add(module)
    return result


def edition_reverse_dependents(changed_owners: set[str], root=ROOT) -> set[str]:
    """Import candidates only: the authoritative identity/key check is in Lean.

    If an Editions owner changes, validate its contract against source bindings
    in unchanged consumers without turning all of their old architecture debt
    into a new required gate.
    """
    if not changed_owners:
        return set()
    from semantic_mutation_check import direct_imports

    # Build the reverse graph once per invocation. Never reuse it across trees.
    importers: dict[str, set[str]] = {}
    for path in (root / "CnLaw/Semantics").rglob("*.lean"):
        relative = path.relative_to(root)
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        module = ".".join(relative.with_suffix("").parts)
        for dependency in direct_imports(path.read_text(encoding="utf-8")):
            importers.setdefault(dependency, set()).add(module)
    seen = set()
    queue = list(changed_owners)
    same_topics = {".".join(p.relative_to(root).with_suffix("").parts)
                   for owner in changed_owners if owner.endswith(".Editions")
                   for p in (root / owner.replace(".", "/")).parent.rglob("*.lean")}
    while queue:
        module = queue.pop()
        if module not in seen:
            seen.add(module)
            queue.extend(importers.get(module, ()))
    return seen | same_topics


def module_argument(modules):
    # The caller accepts only dot-separated identifiers. A flat string avoids
    # a deeply nested List.cons expression in the generated Lean driver.
    if len(modules) > 64:
        return '("' + " ".join(modules) + '".splitOn " ")'
    return "[" + ", ".join(f'"{m}"' for m in modules) + "]"


def audit_imports(modules, structural_imports, base, *, inventory):
    imports = set(modules) | set(structural_imports)
    # Inventory already includes *every* Semantics file, including every
    # edition owner, organization and reverse dependent.
    if not inventory:
        owners = edition_owner_candidates()
        changed = changed_edition_candidates(modules, owners, base)
        imports.update(owners, organization_owner_candidates(), edition_reverse_dependents(changed))
    return sorted(imports)


def module_build_batches(imports, platform=None):
    """Use a single Lake graph on POSIX when safely within the argument budget."""
    if (os.name if platform is None else platform) == "nt":
        return [imports[i:i + 140] for i in range(0, len(imports), 140)]
    # Bound the direct subprocess argv (not a shell string). Keep space for
    # the environment and fixed command, even on systems with lower ARG_MAX.
    limit = 60_000
    batches, batch = [], []
    used = 0
    for module in imports:
        size = len(os.fsencode(module)) + 1
        if batch and used + size > limit:
            batches.append(batch)
            batch, used = [], 0
        batch.append(module)
        used += size
    if batch:
        batches.append(batch)
    return batches


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--base")
    mode.add_argument("--new-gate-transition-base", help="report the bounded #2074 transition decision for CI")
    mode.add_argument("--inventory", action="store_true", help="report all existing Semantics files; advisory")
    parser.add_argument(
        "--pr-number",
        type=int,
        default=None,
        help="PR number for bounded pre-#1864 transition check; auto-detected in GitHub Actions PR runs",
    )
    parser.add_argument(
        "--transition-manifest",
        type=Path,
        default=TRANSITION_MANIFEST,
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)
    if args.new_gate_transition_base:
        pr_number = detect_pr_number()
        active, expires = new_gate_transition_for_base(args.new_gate_transition_base, pr_number)
        if active:
            print(f"::warning::PR #{pr_number}: #2074 new gates are advisory until {expires}; existing gates remain required.")
            if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
                with open(summary, "a", encoding="utf-8") as fh:
                    fh.write(f"\n### #2074 新门禁过渡期：PR #{pr_number}（截止 {expires}）\n"
                             "旧门禁仍严格执行；组织与条文核验由审阅者查看 advisory 报告。\n")
        if output := os.environ.get("GITHUB_OUTPUT"):
            with open(output, "a", encoding="utf-8") as fh:
                fh.write(f"advisory={str(active).lower()}\n")
        return 0
    new_gate_advisory = False
    anti_bypass_advisory = False
    advisory_transition = False
    expires_on = None
    pr_number = None
    if args.inventory:
        modules = sorted(".".join(p.relative_to(ROOT).with_suffix("").parts)
                         for p in (ROOT / "CnLaw/Semantics").rglob("*.lean"))
    else:
        violations = scripts_lean_violations(args.base)
        if violations:
            raise SystemExit(
                "New or rewritten Lean is not allowed in scripts; move it to its owning "
                "Lean library or reviewed test module:\n" + "\n".join(violations)
            )
        modules = changed_modules(args.base)
        pr_number = detect_pr_number(args.pr_number)
        advisory_transition, expires_on = is_grandfathered_pr(
            pr_number, manifest_path=args.transition_manifest
        )
        # CLI-only PR overrides cannot activate the newer transitions.
        detected_pr = detect_pr_number()
        new_gate_advisory, new_expires = new_gate_transition_for_base(args.base, detected_pr)
        if new_gate_advisory:
            print(f"::warning::#2074 new architecture gates advisory until {new_expires}; other diagnostics remain strict.")
        anti_bypass_advisory, anti_bypass_expires = anti_bypass_transition_for_base(args.base, detected_pr)
        if anti_bypass_advisory:
            print(f"::warning::#2348 anti-bypass architecture gates advisory until {anti_bypass_expires}; existing diagnostics remain strict.")
    if not modules:
        print("No added or modified Semantics modules.")
        return 0
    if any(not all(part.isidentifier() for part in m.split(".")) for m in modules):
        raise ValueError("Unsupported module name in Semantics change")
    # Central owners must be visible even if a parallel definition does not
    # import the pre-existing owner. The checked set remains the diff only.
    structural_imports, structures, complete_sources = structural_snapshot_inputs()
    registered_catalog = registered_law_catalog_inputs()
    imports = audit_imports(modules, structural_imports, args.base, inventory=args.inventory)
    for batch in module_build_batches(imports):
        subprocess.run(["lake", "build", "CnLawNormVerify.Conformance", *batch],
                       cwd=ROOT, check=True)
    with tempfile.TemporaryDirectory() as tmp:
        # Bound just the diagnostic evaluation over the entire catalog.
        # Imports, proofs and incremental PR checks keep their normal budgets.
        driver = Path(tmp) / "Audit.lean"
        driver.write_text("".join(f"import {m}\n" for m in imports)
                          + "import CnLawNormVerify.Conformance\n"
                          + ("set_option maxHeartbeats 4000000 in\n" if args.inventory else "")
                          + "#eval auditSemantics " + module_argument(modules)
                          + (' "." true true' if advisory_transition else ' "." true false' if args.inventory else ' "." false false')
                          + ' ' + structures + ' ' + complete_sources + (" true" if new_gate_advisory else "")
                          + f" (registeredCatalog := {registered_catalog})"
                          + (" (antiBypassAdvisory := true)" if anti_bypass_advisory else "") + "\n",
                          encoding="utf-8")
        if advisory_transition:
            proc = subprocess.run(
                ["lake", "env", "lean", str(driver)],
                cwd=ROOT,
                check=False,
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            sys.stdout.write(proc.stdout)
            if proc.returncode:
                raise subprocess.CalledProcessError(proc.returncode, proc.args, output=proc.stdout)
            error_count = sum(1 for line in proc.stdout.splitlines() if line.startswith("ERROR "))
            if error_count:
                warning = (
                    f"Pre-#1864 grandfathered PR #{pr_number}: {error_count} Semantics conformance "
                    f"diagnostic(s) recorded as migration debt under bounded transition window "
                    f"(expires {expires_on})."
                )
                print(f"::warning::{warning}")
                summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
                if summary_path:
                    with open(summary_path, "a", encoding="utf-8") as fh:
                        fh.write(
                            f"\n### Semantics 架构过渡期提示（PR #{pr_number}）\n"
                            f"- 过渡窗口截止日期：`{expires_on}`（到期自动恢复严格门禁）\n"
                            f"- 本次记录存量迁移诊断：**{error_count}** 项（详见步骤日志）\n"
                        )
            else:
                print(
                    f"Pre-#1864 grandfathered PR #{pr_number} passed strict Semantics conformance "
                    f"with 0 structural issues."
                )
        else:
            subprocess.run(["lake", "env", "lean", str(driver)], cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
