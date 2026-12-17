#!/usr/bin/env python3
"""Run an exhaustive deterministic shard of the scripts/tests unittest suite."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
import unittest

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
PROBE_WEIGHTS = {
    "test_rule_comparison_theorems_require_grounded_distinct_modeled_rules": 13,
    "test_pending_rejects_already_registered_keys_and_titles": 11,
    "test_organization_identity_requires_bound_name_owner": 10,
    "test_anti_bypass_transition_downgrades_only_new_checks_and_keeps_existing_strict": 9,
    "test_review_projection_has_distinct_classification_and_still_bound": 9,
}


def probe_workers(ids, count):
    costs = {}
    for tid in ids:
        cls, _, method = tid.rpartition(".")
        if cls == PROBE_CLASS:
            costs[tid] = PROBE_WEIGHTS.get(method, 1)
    loads = [0] * count
    for tid in sorted(costs, key=lambda key: (-costs[key], key)):
        worker = loads.index(min(loads))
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
        fixed = {tid: owners[cls] for tid in ids
                 if (cls := tid.rpartition(".")[0]) in owners}
        fixed.update(probe_workers(ids, count))
    else:
        fixed = {}
    if len(ids) - len(fixed) < count:
        fixed = {}
    selected = {tid for tid, owner in fixed.items() if owner == index}
    selected.update(sorted(set(ids) - fixed.keys())[index::count])
    if not selected:
        raise ValueError("empty regression shard")
    return [test for test in tests if test.id() in selected]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", required=True, type=int)
    parser.add_argument("--count", required=True, type=int)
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
    except ValueError as error:
        parser.error(str(error))
    if args.list:
        for test in selected:
            print(test.id())
        return 0
    print(f"Regression shard {args.index + 1}/{args.count}: {len(selected)}/{len(discovered)} tests", flush=True)
    result = unittest.TextTestRunner(verbosity=1, durations=20).run(unittest.TestSuite(selected))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
