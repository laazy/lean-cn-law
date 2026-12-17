#!/usr/bin/env python3
"""Stable Lake cache input fingerprint from committed Lean source trees.

Cache hits are only an optimization; Lake still validates every build target.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
COMMON = (
    "lean-toolchain", "lakefile.toml", "lake-manifest.json",
    "CnLawNormVerify", "CnLawNormVerify.lean",
    "CnLawNational", "CnLawNational.lean",
)
INPUTS = (*COMMON, "CnLaw", "CnLaw.lean", "Main.lean")


def fingerprint(root=ROOT, revision="HEAD", *, inputs=INPUTS):
    # Git's tree IDs recursively commit to file names, modes and bytes.
    # Sorting explicit entries avoids glob traversal order / ignored files.
    entries = subprocess.check_output(
        ["git", "ls-tree", "-z", revision, "--", *inputs], cwd=root
    ).split(b"\0")
    rows = {}
    for entry in filter(None, entries):
        metadata, name = entry.split(b"\t", 1)
        rows[name.decode("utf-8")] = metadata
    if set(rows) != set(inputs):
        raise ValueError("missing committed Lake cache input(s): " +
                         ", ".join(sorted(set(inputs) - set(rows))))
    return hashlib.sha256(b"\0".join(
        name.encode("utf-8") + b"\t" + rows[name] for name in sorted(rows)
    )).hexdigest()


def national_inputs(root, modules):
    """Ask Lake for all transitive imports of the two audits' explicit targets."""
    # Include the extra core targets warmed for the regression workers.
    targets = [
        *modules,
        "CnLaw.Semantics.Constitution.Editions", "CnLaw.Kernel.DatedReference",
        "CnLaw.Generated.Constitutional.LegislationLaw2015",
        "CnLaw.Generated.Social.LaborContractLaw2007",
        "CnLaw.Semantics.Administrative.CivilAirDefense.Liability",
    ]
    imports = subprocess.check_output(
        ["lake", "--no-build", "-q", "query", *(f"+{m}:transImports" for m in targets)],
        cwd=root, text=True, encoding="utf-8",
    )
    if not imports.strip():
        raise ValueError("Lake returned no national dependencies")
    # COMMON already includes all national and independent verification files.
    core = {name.replace(".", "/") + ".lean" for name in targets + imports.splitlines()
            if name == "CnLaw" or name.startswith("CnLaw.")}
    return (*COMMON, *sorted(core))


def national_fingerprint(root=ROOT):
    from verification.norm_verify_scope import NORM_VERIFY_SCOPE, classify

    try:
        scope = classify(root)
        targets = scope.modules("national") + scope.modules(NORM_VERIFY_SCOPE)
        return fingerprint(root, scope.revision, inputs=national_inputs(root, targets))
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError):
        # A failed dependency query can cost a cache hit. Both required
        # builds and their normal diagnostics still run.
        print("Lake input query unavailable. Using the full source key.", file=sys.stderr)
        return fingerprint(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--national", action="store_true")
    if parser.parse_args().national:
        sys.path.insert(0, str(ROOT / "scripts"))
        print(national_fingerprint())
    else:
        print(fingerprint())
