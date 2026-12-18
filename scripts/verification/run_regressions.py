#!/usr/bin/env python3
"""Run an exhaustive deterministic shard of the scripts/tests unittest suite."""
from __future__ import annotations

import argparse
from itertools import groupby
import sys
from pathlib import Path
import unittest
from zlib import crc32

ROOT = Path(__file__).resolve().parents[2]


def cases(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test


# Each of these suites builds a real ledger or review snapshot in setUpClass.
# Keep each fixture on one worker. Balance compiled probes separately.
SHARED_FIXTURES = (
    "test_review_evidence.EvidenceTests",
    "test_review_bindings.BindingTests",
    "test_defect_ledger.UnifiedDefectLedgerTests",
    "test_review_pages.ReviewTests",
)


# Relative costs from --durations for the slowest multi-compile probes.
# Use the same hints on all workers. New or renamed tests default to one unit.
PROBE_CLASS = "test_semantics_conformance.ConformanceTest"
# On a larger runner, a handful of medium-sized compiled probes can use
# the spare capacity of the Git replay workers. On a small runner both
# groups share a checkout and still execute the class fixture only once.
REPLAY_PROBES = {
    "test_central_edition_family_rejects_raw_references": 7,
    "test_registered_organization_names_require_reused_typed_roles": 6,
    "test_organization_identity_requires_bound_name_owner": 6,
    "test_auxiliary_anti_escape_and_guillemet_audit": 6,
}
PROBE_WEIGHTS = {
    **REPLAY_PROBES,
    "test_rule_comparison_theorems_require_grounded_distinct_modeled_rules": 11,
    "test_anti_bypass_transition_downgrades_only_new_checks_and_keeps_existing_strict": 11,
    "test_pending_rejects_already_registered_keys_and_titles": 9,
    "test_versioned_model_discovery_and_registered_split": 8,
    "test_edition_family_scope_rejects_removed_and_wrong_editions": 5,
    "test_review_projection_has_distinct_classification_and_still_bound": 4,
}


def probe_workers(ids, count):
    costs = {}
    for tid in ids:
        cls, _, method = tid.rpartition(".")
        if cls == PROBE_CLASS:
            costs[tid] = PROBE_WEIGHTS.get(method, 1)
    # The core runner also executes the repository checks, the PR gates
    # and a larger audit. Give the national runner more of the compiled
    # probes. Other shard counts keep their original uniform distribution.
    shares = (5, 9, 5, 9) if count == 4 else (1,) * count
    loads = [0] * count
    for tid in sorted(costs, key=lambda key: (-costs[key], key)):
        worker = min(range(count), key=lambda i: loads[i] / shares[i])
        loads[worker] += costs[tid]
        yield tid, worker


def partition(tests, index: int, count: int):
    """Preserve discovery order; interleave sorted IDs for class-level balance."""
    if not 0 <= index < count:
        raise ValueError("shard index must be in [0, count)")
    ids = [test.id() for test in tests]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate test IDs in unittest discovery")
    # Keep the general partitioner usable for small suites and other counts.
    if count == len(SHARED_FIXTURES) and len(ids) >= 2 * count:
        owners = {name: i for i, name in enumerate(SHARED_FIXTURES)}
        owners.update({
            "test_constitution_history.ConstitutionHistoryTests": 0,
            # The core cache already contains TimePeriod and its statutory bridge.
            "test_creditor_revocation_deadline.CreditorRevocationDeadlineTests": 0,
            # Both Civil Code probes use the same national modules. Keep the
            # class together even if the restored cache lacks those modules.
            "test_normverify_fast.NormVerifyFastLeanIntegrationTest": 1,
            "test_lean_inventory.NativeTheoremInventoryTests": 3,
            # One full corpus setup and a single workbench fixture.
            "test_outdated_reference_scan.RealCorpusOutdatedReferenceTests": 2,
            "test_review_proof_bindings.IntegrationTests": 1,
            "test_theorem_map.PageTests": 1,
            "test_theorem_map.BuildTests": 2,
            "test_review_ledger.ReviewLedgerTests": 3,
        })
        fixed = {tid: owners[cls] for tid in ids
                 if (cls := tid.rpartition(".")[0]) in owners}
        fixed.update(probe_workers(ids, count))
    else:
        fixed = {}
    if len(ids) - len(fixed) < count:
        fixed = {}
    # Interleave each class separately. A new method can only change that
    # class's assignments. Use a stable starting offset across processes,
    # so small classes do not all land on shard zero.
    remaining = sorted(set(ids) - fixed.keys())
    owners = {}
    for cls, group in groupby(remaining, key=lambda tid: tid.rpartition(".")[0]):
        offset = crc32(cls.encode("utf-8"))
        for position, tid in enumerate(group):
            owners[tid] = (offset + position) % count
    if len(set(owners.values())) < count:
        # Tiny suites may have too few distinct starting offsets.
        owners = {tid: i % count for i, tid in enumerate(remaining)}
    selected = {tid for tid, owner in (fixed | owners).items() if owner == index}
    if not selected:
        raise ValueError("empty regression shard")
    return [test for test in tests if test.id() in selected]


# Only balance work within each original shard. Keep class fixtures intact.
# Only suites that need neither Lake nor the toolchain may start with
# the cache downloads. In particular, counterexample search runs real Lean.
CORPUS_MODULES = {
    "test_review_followup", "test_review_followup_integrity", "test_review_followup_live",
    "test_review_binding_auto", "test_review_binding_registry", "test_ji_authority_audit",
    "test_sweep_sources", "test_numeric_rule_trace", "test_sync_registry",
    "test_reader_navigation", "test_national_norm_review", "test_review_evidence",
    "test_review_bindings", "test_defect_ledger", "test_review_pages", "test_theorem_map",
    "test_admin_regs_z3_sweep", "test_cross_level_cascade_audit", "test_outdated_reference_scan",
    # These read committed data or run Python tools in temporary fixtures.
    # Leave tests of compiled declarations and Lean subprocesses until Lake
    # is ready, even if they exercise a similarly named report.
    "test_norm_review_question", "test_decompose_compound_penalties",
    "test_citation_candidates", "test_citation_evidence_gaps", "test_admin_version_history",
    "test_national_z3_summary", "test_national_z3_status",
}


def case_group(case):
    name = case.id()
    module = name.partition(".")[0]
    cls, _, method = name.rpartition(".")
    if cls == PROBE_CLASS:
        return "replays" if method in REPLAY_PROBES else "probes"
    # Builder probes use the same compiled helpers as conformance tests.
    if module == "test_repo_infra" or cls == "test_legal_model_builders.LegalModelBuildersLeanVerificationTest":
        return "probes"
    if module == "test_semantic_counterexample_agent":
        return "replays"
    if module in CORPUS_MODULES:
        return "corpus"
    return "other"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", required=True, type=int)
    parser.add_argument("--count", required=True, type=int)
    parser.add_argument("--group", choices=("probes", "replays", "corpus", "other"), action="append")
    parser.add_argument("--list", action="store_true", help="list selected test IDs without running")
    args = parser.parse_args(argv)
    # Match python -m unittest discovery, which also exposes the repository
    # root for tests importing scripts as a package.
    sys.path.insert(0, str(ROOT))
    loader = unittest.TestLoader()
    discovered = list(cases(loader.discover(str(ROOT / "scripts/tests"))))
    if loader.errors:
        print("\n".join(loader.errors), file=sys.stderr)
        return 1
    try:
        selected = partition(discovered, args.index, args.count)
        if args.group:
            selected = [case for case in selected if case_group(case) in args.group]
    except ValueError as error:
        parser.error(str(error))
    if args.list:
        for test in selected:
            print(test.id())
        return 0
    group = "+".join(args.group or ["all"])
    print(f"Regression shard {args.index + 1}/{args.count} ({group}): {len(selected)}/{len(discovered)} tests", flush=True)
    result = unittest.TextTestRunner(verbosity=1, durations=20).run(unittest.TestSuite(selected))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
