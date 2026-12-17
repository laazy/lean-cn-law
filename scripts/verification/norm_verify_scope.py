#!/usr/bin/env python3
"""Git-tree inventory of every Lean object and its axiom-audit scope.

The two pre-existing audits enumerate from the working filesystem and both skip
modules carrying the ``-- @norm-verify-advisory`` marker, so a tracked Lean object
could sit outside every ``#print axioms`` manifest without any check noticing. This
module re-derives the inventory from a fixed Git tree and requires each tracked
``.lean`` file to land in exactly one declared scope: a new location is reported by
path instead of being skipped, and a scope without a manifest must record why it has
none plus the check that covers it instead.
"""

from __future__ import annotations

import dataclasses
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]

ADVISORY_MARKER = "-- @norm-verify-advisory"
AUDIT_FILE_NAME = "AxiomAudit.lean"
NORM_VERIFY_SCOPE = "norm-verify"
_MODULE_PART = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclasses.dataclass(frozen=True)
class Scope:
    """One declared audit scope and the obligation that covers it."""

    name: str
    coverage: str
    manifest: str | None
    obligation: str
    reason: str
    alternative_check: str


SCOPES: dict[str, Scope] = {
    scope.name: scope
    for scope in (
        Scope(
            name="core-manifest",
            coverage="CnLaw/AxiomAudit.lean",
            manifest=None,
            obligation="scripts/verification/verify.py",
            reason="Generated core audit manifest; it is the evidence object, not an audited object.",
            alternative_check="Parsed with Lean's own environment reader by verify.py and executed as a kernel run.",
        ),
        Scope(
            name="national-manifest",
            coverage="CnLawNational/AxiomAudit.lean",
            manifest=None,
            obligation="scripts/verification/verify_national.py",
            reason="Generated national audit manifest; it is the evidence object, not an audited object.",
            alternative_check="Parsed with Lean's own environment reader by verify_national.py and executed as a kernel run.",
        ),
        Scope(
            name="norm-verify-manifest",
            coverage="CnLawNormVerify/AxiomAudit.lean",
            manifest=None,
            obligation="scripts/verification/verify_norm_verify_audit.py",
            reason="Generated independent-verification-layer audit manifest; it is the evidence object, not an audited object.",
            alternative_check="Parsed with Lean's own environment reader by verify_norm_verify_audit.py and executed as a kernel run.",
        ),
        Scope(
            name=NORM_VERIFY_SCOPE,
            coverage=(
                "CnLawNormVerify.lean, CnLawNormVerify/**, "
                "plus every module marked with " + ADVISORY_MARKER
            ),
            manifest="CnLawNormVerify/AxiomAudit.lean",
            obligation="scripts/verification/verify_norm_verify_audit.py",
            reason=(
                "Independent verification layer and its cross-layer advisory bridges. "
                "Advisory bridges stay here so the core library never imports this layer."
            ),
            alternative_check="Full-kernel build of each enumerated module, then per-theorem #print axioms allowlist.",
        ),
        Scope(
            name="core",
            coverage="CnLaw.lean, Main.lean, CnLaw/**",
            manifest="CnLaw/AxiomAudit.lean",
            obligation="scripts/verification/verify.py",
            reason="Certified core formalization library.",
            alternative_check="Native Lean inventory compared against CnLaw/AxiomAudit.lean.",
        ),
        Scope(
            name="national",
            coverage="CnLawNational.lean, CnLawNational/**",
            manifest="CnLawNational/AxiomAudit.lean",
            obligation="scripts/verification/verify_national.py",
            reason="300-statute Layer-1/Layer-2 national library.",
            alternative_check="Native Lean inventory compared against CnLawNational/AxiomAudit.lean.",
        ),
        Scope(
            name="generator-source",
            coverage="scripts/norm_verify_witnesses.lean",
            manifest=None,
            obligation="scripts/generation/build_norm_verify.py",
            reason=(
                "Reviewed hand-written witness source that build_norm_verify.py splices into "
                "CnLaw/Generated/<topic>/NormVerify.lean; the path is not a Lean module name, so "
                "the file itself is never a build target."
            ),
            alternative_check=(
                "build_norm_verify.py raises on any command outside a reviewed section and "
                "--check rejects drift against the generated bridge, whose theorems the norm-verify "
                "manifest then audits."
            ),
        ),
        Scope(
            name="judgment-replay",
            coverage="scripts/judgments/*.lean",
            manifest=None,
            obligation="scripts/verification/verify.py",
            reason=(
                "Executable case-replay calibration scripts with a main entry point; they declare "
                "no public theorem and are not a library root, so there is nothing to axiom-audit."
            ),
            alternative_check=(
                "verify.py runs each replay with `lake env lean --run` (non-zero exit fails) and "
                "includes them in the sorry/admit/custom-axiom lexer scan."
            ),
        ),
        Scope(
            name="research-artifact",
            coverage="results/**/*.lean, docs/research/interpretation-impact/**/*.lean",
            manifest=None,
            obligation="none recorded",
            reason=(
                "Committed research sources outside every lean_lib root: results/** report replays "
                "and the docs/research/interpretation-impact/** package, which carries its own "
                "replay.py/verify.py for manual runs. No build target or CI step references either."
            ),
            alternative_check=(
                "none recorded — their public theorems are outside all three manifests and are "
                "tracked as a separate coverage gap, not as an accepted exemption. The "
                "interpretation-impact replay.py is a manual README command, not a CI gate."
            ),
        ),
        Scope(
            name="lean-tests",
            coverage="Tests/**/*.lean, tests/fixtures/**/*.lean",
            manifest=None,
            obligation="scripts/tests/test_creditor_revocation_deadline.py",
            reason=(
                "Test Lean sources outside every lean_lib root: compile-time example checks, an "
                "executable judgment replay, and a synthetic review-proof fixture that is not "
                "legal or compiler evidence. None is a build target of the library."
            ),
            alternative_check=(
                "scripts/tests/test_creditor_revocation_deadline.py builds the imported bridge "
                "and compiles Tests/Semantics/CreditorRevocationDeadline.lean in the CI "
                "regression suite; scripts/tests/test_review_proof_bindings.py copies "
                "tests/fixtures/review-proof/CnLaw/Fixture.lean into a scratch repository. "
                "Tests/Judgments/PropertyOvercharge.lean is an executable replay documented in "
                "the mapping docs but no CI step runs it."
            ),
        ),
    )
}


@dataclasses.dataclass(frozen=True)
class LeanObject:
    """One tracked Lean source file and the audit scope that owns it."""

    rel: str
    scope: str
    advisory: bool

    @property
    def module(self) -> str:
        parts = pathlib.PurePosixPath(self.rel).with_suffix("").parts
        if any(not _MODULE_PART.fullmatch(part) for part in parts):
            raise RuntimeError(f"Unsupported Lean module path: {self.rel}")
        return ".".join(parts)


@dataclasses.dataclass(frozen=True)
class Classification:
    """Outcome of classifying one fixed Git tree."""

    revision: str
    objects: tuple[LeanObject, ...]
    unclassified: tuple[str, ...]

    def in_scope(self, scope: str) -> tuple[LeanObject, ...]:
        return tuple(obj for obj in self.objects if obj.scope == scope)

    def paths(self, scope: str, root: pathlib.Path) -> list[pathlib.Path]:
        return [root / obj.rel for obj in self.in_scope(scope)]

    def modules(self, scope: str) -> list[str]:
        return sorted(obj.module for obj in self.in_scope(scope))

    def counts(self) -> dict[str, int]:
        counts = {name: 0 for name in SCOPES}
        for obj in self.objects:
            counts[obj.scope] += 1
        return counts


def _git(*args: str, cwd: pathlib.Path) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed with exit code {proc.returncode}: {proc.stderr.strip()}"
        )
    return proc.stdout


def pinned_source(root: pathlib.Path, revision: str, rel: str) -> str:
    """Read the same blob as the object inventory, even when the checkout has changed."""
    return _git("cat-file", "blob", f"{revision}:{rel}", cwd=root)


def resolve_revision(root: pathlib.Path, ref: str | None) -> str:
    """Pin the enumeration to one commit so stale evidence cannot be reused."""
    return _git("rev-parse", ref or "HEAD", cwd=root).strip()


@dataclasses.dataclass(frozen=True)
class CoverageException:
    """A declared object group whose completeness or purity is not kernel-inventoriable."""

    group: str
    reason: str
    alternative_check: str
    not_covered: str


COVERAGE_EXCEPTIONS: tuple[CoverageException, ...] = (
    CoverageException(
        group="CnLaw/Generated/**/NormVerify.lean (advisory bridges)",
        reason=(
            "CnLawAudit.collectInventory parses each project module with Lean's own parser and "
            "rejects #guard/#eval/#check outside a replay path; the generated advisory bridges "
            "carry 5-139 guards next to their public theorems, so no module in this group can be "
            "inventoried by either existing category. Relaxing that whitelist would relax it for "
            "the 1090 core modules as well."
        ),
        alternative_check=(
            "build_norm_verify.py --check ties every generated leaf to the reviewed witness source "
            "(CI runs that check in an advisory report step), the manifest is generated from the "
            "same pinned tree, and CnLawNormVerify/AxiomAudit.lean runs as a kernel command, so "
            "every bridge record's axioms are kernel-verified."
        ),
        not_covered=(
            "A new public theorem in a bridge is still located: the repository scanner feeds the "
            "manifest comparison and fails as a missing record. Module-level set_option maxRecDepth "
            "inside a bridge is not checked by the kernel inventory and stays uncovered."
        ),
    ),
    CoverageException(
        group="CnLawNormVerify/Comparison.lean",
        reason=(
            "The module re-exports its snapshot vocabulary with `export NormSemanticsPilot (...)` so "
            "law adapters can reach it, and CnLawAudit.theoremSpans rejects Parser.Command.export. "
            "That whitelist is shared with the core inventory and is deliberately not relaxed here."
        ),
        alternative_check=(
            "The module still builds as an explicit lake target, its public theorem is located by the "
            "repository scanner and audited by the kernel-executed manifest record, and its source "
            "carries no #guard/#eval/#check, so only the theorem *name enumeration* differs from the "
            "kernel inventory."
        ),
        not_covered=(
            "Module-level set_option maxRecDepth in this file is not position-checked, because the "
            "checker runs inside the kernel inventory that skips it."
        ),
    ),
    CoverageException(
        group="CnLawNormVerify/Adapter.lean",
        reason=(
            "The module carries a `#guard` regression fixture for the historical-quotation "
            "extractors, and CnLawAudit.theoremSpans rejects Parser.Command.guardCmd. That "
            "whitelist is shared with the core inventory and is deliberately not relaxed here."
        ),
        alternative_check=(
            "The module still builds as an explicit lake target, so the `#guard` itself executes "
            "inside the gate's kernel build; it contributes no public theorem, so the repository "
            "scanner feeds an empty name set on both the generator and gate sides."
        ),
        not_covered=(
            "None: the module declares no public theorem and no module-level set_option "
            "maxRecDepth, so no audit aspect is skipped for it."
        ),
    ),
)


# Scanner-covered layer objects that are not advisory bridges: hand-reviewed sources whose
# commands the kernel inventory refuses. Membership is enumerated rather than pattern-matched,
# so a module gaining a new unsupported command fails the gate loudly instead of being
# silently excluded, and require_scanner_covered_paths() fails on a stale entry.
SCANNER_COVERED_LAYER: frozenset[str] = frozenset({
    "CnLawNormVerify/Adapter.lean",
    "CnLawNormVerify/Comparison.lean",
})
BRIDGE_PREFIX = "CnLaw/Generated/"
BRIDGE_SUFFIX = "/NormVerify.lean"


def coverage_group(obj: LeanObject) -> str:
    """Kernel-inventoriable layer object, or one audited through the repository scanner."""
    if obj.advisory or obj.rel in SCANNER_COVERED_LAYER:
        return "scanner-covered"
    return "kernel-inventory"


def tracked_lean_files(root: pathlib.Path, revision: str) -> list[str]:
    # ls-tree pathspecs are prefix-based, so '*.lean' matches nothing; filter in Python.
    listing = _git("ls-tree", "-r", "--name-only", "-z", revision, cwd=root)
    files = sorted(entry for entry in listing.split("\0") if entry.endswith(".lean"))
    if not files:
        raise RuntimeError(f"Git tree {revision} contains no tracked .lean files.")
    return files


def is_advisory_source(source: str) -> bool:
    """Independently read the advisory marker as the physical first line of a module."""
    return source.split("\n", 1)[0].strip() == ADVISORY_MARKER


def advisory_candidates(root: pathlib.Path, revision: str) -> list[str]:
    """Paths whose pinned blob mentions the marker anywhere; the first line decides."""
    proc = subprocess.run(
        ["git", "grep", "-l", "-F", "-e", ADVISORY_MARKER, revision, "--", "*.lean"],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"git grep for {ADVISORY_MARKER} failed: {proc.stderr.strip()}")
    prefix = f"{revision}:"
    candidates = []
    for line in proc.stdout.splitlines():
        if line.startswith(prefix):
            candidates.append(line[len(prefix) :])
    return sorted(candidates)


def advisory_files(root: pathlib.Path, revision: str) -> frozenset[str]:
    """Files whose physical first line is the advisory marker, read from the pinned tree."""
    return frozenset(
        rel
        for rel in advisory_candidates(root, revision)
        if is_advisory_source(
            subprocess.run(
                ["git", "show", f"{revision}:{rel}"],
                cwd=root,
                stdout=subprocess.PIPE,
                check=True,
                encoding="utf-8",
            ).stdout
        )
    )


def classify(root: pathlib.Path = ROOT, revision: str | None = None) -> Classification:
    """Assign every tracked Lean object in one pinned Git tree to exactly one declared scope."""
    pinned = resolve_revision(root, revision)
    advisory = advisory_files(root, pinned)
    objects: list[LeanObject] = []
    unclassified: list[str] = []
    for rel in tracked_lean_files(root, pinned):
        scope = _classify_one(rel, rel in advisory)
        if scope is None:
            unclassified.append(rel)
            continue
        objects.append(LeanObject(rel=rel, scope=scope, advisory=rel in advisory))
    return Classification(revision=pinned, objects=tuple(objects), unclassified=tuple(unclassified))


def _classify_one(rel: str, advisory: bool) -> str | None:
    parts = pathlib.PurePosixPath(rel).parts
    if parts[-1] == AUDIT_FILE_NAME:
        return {
            ("CnLaw",): "core-manifest",
            ("CnLawNational",): "national-manifest",
            ("CnLawNormVerify",): "norm-verify-manifest",
        }.get(parts[:-1])
    if advisory or rel == "CnLawNormVerify.lean" or rel.startswith("CnLawNormVerify/"):
        return NORM_VERIFY_SCOPE
    if rel in {"CnLaw.lean", "Main.lean"} or rel.startswith("CnLaw/"):
        return "core"
    if rel == "CnLawNational.lean" or rel.startswith("CnLawNational/"):
        return "national"
    if rel == "scripts/norm_verify_witnesses.lean":
        return "generator-source"
    if rel.startswith("scripts/judgments/"):
        return "judgment-replay"
    if rel.startswith("results/") or rel.startswith("docs/research/interpretation-impact/"):
        return "research-artifact"
    if rel.startswith("Tests/") or rel.startswith("tests/fixtures/"):
        return "lean-tests"
    return None


def norm_verify_manifest_path(root: pathlib.Path = ROOT) -> pathlib.Path:
    return root / "CnLawNormVerify" / AUDIT_FILE_NAME


def render_scope_ledger(result: Classification) -> str:
    """Plain-text "object × obligation" table for logs and reports."""
    counts = result.counts()
    lines = [f"Lean object inventory from Git tree {result.revision}:"]
    for name, scope in SCOPES.items():
        if scope.manifest:
            lines.append(
                f"  {name}: {counts[name]} object(s); manifest={scope.manifest}; obligation={scope.obligation}"
            )
            continue
        gap = scope.alternative_check.startswith("none")
        lines.append(
            f"  {'GAP ' if gap else 'EXEMPT'} {name}: {counts[name]} object(s); manifest=none; "
            f"obligation={scope.obligation}; alternative={scope.alternative_check}"
        )
    lines.append(f"  advisory-marked modules: {sum(1 for obj in result.objects if obj.advisory)}")
    lines.append(f"  unclassified: {len(result.unclassified)} object(s)")
    for rel in result.unclassified:
        lines.append(f"    UNCLASSIFIED {rel}")
    for exception in COVERAGE_EXCEPTIONS:
        lines.append(f"  EXCEPTION {exception.group}")
        lines.append(f"    reason: {exception.reason}")
        lines.append(f"    alternative: {exception.alternative_check}")
        lines.append(f"    not covered: {exception.not_covered}")
    return "\n".join(lines)


def require_fully_classified(result: Classification) -> None:
    if result.unclassified:
        raise RuntimeError(
            "Tracked Lean objects belong to no declared audit scope:\n  "
            + "\n  ".join(result.unclassified)
        )


def require_ledger_justified() -> None:
    """Every declared scope must record why it has no manifest and what covers it instead."""
    for name, scope in SCOPES.items():
        if not scope.reason.strip() or not scope.alternative_check.strip():
            raise RuntimeError(f"Scope {name!r} records no reason or alternative check.")


def require_manifests_present(result: Classification) -> None:
    tracked = {obj.rel for obj in result.objects}
    for name, scope in SCOPES.items():
        if scope.manifest and scope.manifest not in tracked:
            raise RuntimeError(
                f"Scope {name!r} declares manifest {scope.manifest!r} which is absent from "
                f"Git tree {result.revision}."
            )


def require_scanner_covered_paths(result: Classification) -> None:
    """The scanner route must stay a narrow, live exception set.

    Enumerated paths must still be live scope objects (otherwise a stale entry keeps
    suppressing kernel inventory), the advisory marker is accepted only on generated
    ``CnLaw/Generated/**/NormVerify.lean`` bridges (else any module could demote itself to
    the scanner route), and at least one kernel-inventoriable object must remain so the gate
    never degenerates into comparing the scanner against itself.
    """
    in_scope = {obj.rel for obj in result.in_scope(NORM_VERIFY_SCOPE)}
    stale = sorted(SCANNER_COVERED_LAYER - in_scope)
    if stale:
        raise RuntimeError(
            "SCANNER_COVERED_LAYER names paths that are not tracked "
            f"{NORM_VERIFY_SCOPE} objects, so no kernel inventory is being skipped:\n  "
            + "\n  ".join(stale)
        )
    misplaced = sorted(
        obj.rel
        for obj in result.in_scope(NORM_VERIFY_SCOPE)
        if obj.advisory
        and not (obj.rel.startswith(BRIDGE_PREFIX) and obj.rel.endswith(BRIDGE_SUFFIX))
    )
    if misplaced:
        raise RuntimeError(
            "The advisory marker is reserved for generated cross-layer bridges "
            f"({BRIDGE_PREFIX}**{BRIDGE_SUFFIX}); marking another module would route it to "
            "the repository scanner and skip the kernel inventory:\n  " + "\n  ".join(misplaced)
        )
    if not [obj for obj in result.in_scope(NORM_VERIFY_SCOPE) if coverage_group(obj) == "kernel-inventory"]:
        raise RuntimeError(
            f"No kernel-inventoriable object remains in {NORM_VERIFY_SCOPE}, so the scanner "
            "would only be compared against itself."
        )
