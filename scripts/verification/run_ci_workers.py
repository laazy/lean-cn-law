"""Run a required check and two isolated regression shards on one CI runner."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
SHARDS = {"core": (0, 2), "national": (1, 3)}


def copy_shallow_pack(root, target, sha):
    # A depth-two Actions checkout usually consists of one pack. Copy just
    # its objects, index and shallow boundary, never config, refs, hooks,
    # alternates or credentials. Git verifies the reachable objects below.
    source = root / ".git"
    packs = source / "objects/pack"
    if (not (source / "shallow").is_file() or
            any(p.is_symlink() for p in (source, source / "objects", packs))):
        return False
    available = list(packs.glob("pack-*.pack"))
    if len(available) != 1:
        return False
    pack, = available
    files = (source / "shallow", pack, pack.with_suffix(".idx"))
    if any(file.is_symlink() or not file.is_file() for file in files):
        return False
    copies = [target / ".git" / f.relative_to(source) for f in files]
    for src, dst in zip(files, copies):
        shutil.copyfile(src, dst)
    # A partial pack or local loose objects require a normal fetch instead.
    if not subprocess.run(["git", "rev-list", "--objects", "--quiet", sha], cwd=target,
                          stderr=subprocess.DEVNULL).returncode:
        return True
    for file in copies:
        file.unlink()
    return False


def checkout(root, target, sha):
    # Independent refs, index and Lake outputs. In particular, never copy the
    # main worker's build directory while its compiler is writing to it.
    subprocess.run(["git", "init", "-q", str(target)], check=True)
    if not copy_shallow_pack(root, target, sha):
        subprocess.run(["git", "fetch", "--quiet", "--no-tags", "--depth=2",
                        str(root), sha], cwd=target, check=True)
    subprocess.run(["git", "-c", "checkout.workers=4", "checkout", "-q", "--detach", sha], cwd=target, check=True)


# These are only build hints. Never copy a root .olean that would enable
# optional tests against a stale library. Tests still run their Lake builds.
SEED_PATTERNS = (
    "CnLawNormVerify/*", "CnLaw/Kernel/*", "CnLaw/Kernel/LegalModel/*", "CnLaw/Generated/*",
    "CnLaw/Semantics/Shared/*", "CnLaw/Semantics/Constitution/*",
    "CnLaw/Generated/Constitutional/LegislationLaw2015", "CnLaw/Generated/Social/LaborContractLaw2007",
    "CnLaw/Semantics/Administrative/CivilAirDefense/Liability",
    # The Article 541 probe builds the shared deadline bridge on the core
    # runner. Seed its non-shared imports too. Lake checks every target again.
    "CnLaw/Semantics/CivilCommercial/GeneralProvisions/CivilTimeLimits",
    "CnLaw/Semantics/CivilCommercial/GeneralProvisions/StatutoryTimePeriod",
    "CnLaw/Semantics/CivilCommercial/GeneralProvisions/PrescriptionSuspensionWindow",
    "CnLaw/Semantics/CivilCommercial/Contracts/CreditorRevocation",
    "CnLaw/Semantics/CivilCommercial/Bills/BillLimitationPeriods",
    "CnLaw/Semantics/Administrative/AdministrativePenalty/Limitation",
    "CnLaw/Semantics/Procedural/CivilProcedure/RetrialApplicationWindow",
    "CnLawNational/N/Helpers", "CnLawNational/S/Helpers",
    "CnLawNational/N/Constitution/S001", "CnLawNational/S/Constitution/S001",
    "CnLawNational/N/Constitution/S001/*", "CnLawNational/S/Constitution/S001/*",
)


def seed_lake(root, seed):
    # Match individual source files first. This excludes deleted modules,
    # unrelated generated subtrees and stale cache entries without sources.
    for pattern in SEED_PATTERNS:
        for source in seed.glob(pattern + ".lean"):
            if not source.is_file() or source.is_symlink():
                continue
            module = source.relative_to(seed).with_suffix("")
            for tree in ("lib/lean", "ir"):
                directory = Path(".lake/build") / tree / module.parent
                for artifact in (root / directory).glob(module.name + ".*"):
                    if artifact.is_file() and not artifact.is_symlink():
                        (seed / directory).mkdir(parents=True, exist_ok=True)
                        shutil.copy2(artifact, seed / directory / artifact.name)


def worker_groups(cpus, free):
    # Smaller runners share one checkout and discovery per pair of groups.
    if cpus >= 8 and free >= 8 * 1024**3:
        return (("probes",), ("replays",), ("corpus",), ("other",))
    return (("probes", "replays"), ("corpus", "other"))


def regress(index, groups, seed):
    group = "+".join(groups)
    options = [arg for name in groups for arg in ("--group", name)]
    with tempfile.TemporaryDirectory(prefix=f"regression-{index}-{group}-") as folder:
        started = time.monotonic()
        # The seed has a fresh Git directory, no remote, and no credentials.
        # Copy on write where available. Never hardlink writable build files.
        subprocess.run(["cp", "-a", "--reflink=auto", str(seed) + "/.", folder], check=True)
        subprocess.run([sys.executable, "scripts/verification/run_regressions.py",
                        "--index", str(index), "--count", "4", *options],
                       cwd=folder, check=True, env=dict(os.environ, CNLAW_TEST_LEAN_HEADER="1"))
        print(f"Shard {index} ({group}) passed in {time.monotonic() - started:.1f}s", flush=True)


def prepare_regressions(seed):
    # A missing or outdated cache should compile the common dependencies once,
    # not once per private checkout. Each suite still checks its own targets.
    subprocess.run(["lake", "build", "CnLawNormVerify.Inventory", "CnLawNormVerify.Conformance",
                    "CnLawNormVerify.Adapter", "CnLaw.Kernel.DatedReference",
                    "CnLaw.Semantics.Constitution.Editions"], cwd=seed, check=True)


def run_regressions(lane, seed):
    prepare_regressions(seed)
    cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    groups = worker_groups(cpus, shutil.disk_usage(seed).free)
    with ThreadPoolExecutor(max_workers=len(groups) * len(SHARDS[lane])) as pool:
        workers = [pool.submit(regress, i, group, seed)
                   for i in SHARDS[lane] for group in groups]
        for worker in workers:
            worker.result()


def gate_checkout(lane, target):
    # Standalone PR gates need the full import graph. With a cold cache,
    # run them in sequence to reuse the proofs' initial compilation.
    build = ROOT / ".lake/build"
    if (lane != "core" or os.environ.get("GITHUB_EVENT_NAME") != "pull_request"
            or not (build / "lib/lean/CnLaw.olean").is_file()
            or shutil.disk_usage(target).free < 8 * 1024**3):
        return ""
    # A restored .olean can predate changes to dependencies of most models.
    # Let Lake detect those changes before duplicating a full rebuild.
    ready = subprocess.run(["lake", "--no-build", "build", "CnLaw.Kernel.LegalModel.Attributes",
                            "CnLaw.Semantics.Shared.ActionVocabulary", "CnLaw.Generated.ValidityEvents"],
                           cwd=ROOT, stdout=subprocess.DEVNULL)
    if ready.returncode:
        print("Reusing the primary build for PR gates (shared dependencies need a rebuild).", flush=True)
        return ""
    # Copy into the empty private directory while the seed fetches its Git
    # objects. The primary build waits for this copy before opening Lake.
    subprocess.run(["cp", "-a", "--reflink=auto", build.parent, target], check=True)
    return str(target)


def check_repository():
    # Regeneration and the drift check have finished. These checks read
    # committed inputs and use private temporary directories for all builds.
    for stage in ("topic", "checks", "departments"):
        args = [sys.executable, "scripts/verify_all.py", "--stage", stage]
        if stage != "departments":
            args.append("--ci")
        subprocess.run(args, cwd=ROOT, check=True)


def run(lane, script, sha):
    if not script.strip() or not sha:
        raise ValueError("A primary verification command and a commit are required")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if sha != head:
        raise ValueError("The checkout must match the workflow commit")
    started = time.monotonic()
    with (
        tempfile.TemporaryDirectory(prefix="regression-seed-") as folder,
        tempfile.TemporaryDirectory(prefix="pr-gates-") as gates,
        ThreadPoolExecutor(max_workers=3) as pool,
    ):
        # Repository checks only read the already regenerated working tree.
        workers = [pool.submit(check_repository)] if lane == "core" else []
        gate = pool.submit(gate_checkout, lane, Path(gates))
        seed = Path(folder)
        checkout(ROOT, seed, sha)
        # Both copies only read the primary cache. Start the private tests
        # as soon as their small seed is ready, even if the full PR cache
        # is still being copied. Only the primary build can mutate ROOT.
        seed_lake(ROOT, seed)
        workers.append(pool.submit(run_regressions, lane, seed))
        gate_dir = gate.result()
        if gate_dir:
            checkout(ROOT, Path(gate_dir), sha)
        # Private regression fixtures may supply their own Lean command and
        # import root. Only the actual runner builds the native inventory.
        env = dict(os.environ, PR_GATE_DIR=gate_dir, CNLAW_NATIVE_INVENTORY="1")
        # Keep primary checks in the original checkout, including its Lake cache.
        # Pass the script as an argument so child commands cannot consume it.
        subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=ROOT, check=True, env=env)
        for worker in workers:
            worker.result()
    print(f"{lane} and shards {SHARDS[lane]} passed in {time.monotonic() - started:.1f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=SHARDS)
    run(parser.parse_args().lane, sys.stdin.read(), os.environ["GITHUB_SHA"])
