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

# These are the integration fixtures for fast verification on shard 1.
# Ask Lake for their imports as well. The import graph can grow with
# new editions and co-owners, independently of the CI configuration.
FAST_TARGETS = (
    "CnLaw.Semantics.CivilCommercial.Contracts.PropertyBinding",
    "CnLaw.Semantics.Constitution.StateInstitutions.NationalPeopleCongress.StandingCommitteeTerm",
    "CnLaw.Semantics.Constitutional.GrassrootsAutonomy.Organizations",
    "CnLawNational.N.CivilCommercial.S001",
    "CnLawNational.N.Constitutional.S002",
    "CnLawNational.N.Constitutional.S035",
)


def lake_inputs(root, targets):
    """Project import paths used only to choose cached build artifacts."""
    try:
        output = subprocess.check_output(
            ["lake", "--no-build", "-q", "query", *(f"+{m}:transImports" for m in targets)],
            cwd=root, text=True, encoding="utf-8")
    except (OSError, ValueError, subprocess.CalledProcessError):
        return set()
    if not output.strip():
        return set()
    return {name.replace(".", "/") for name in (*targets, *output.splitlines())
            if name.startswith(("CnLaw.", "CnLawNational."))
            and all(part.isidentifier() for part in name.split("."))}


def seed_lake(root, seed, lane="core"):
    # Match individual source files first. This excludes deleted modules,
    # unrelated generated subtrees and stale cache entries without sources.
    sources = {source for pattern in SEED_PATTERNS for source in seed.glob(pattern + ".lean")}
    if lane == "national":
        sources.update(seed / (module + ".lean") for module in lake_inputs(seed, FAST_TARGETS))
    for source in sources:
        if not source.is_file() or source.is_symlink():
            continue
        module = source.relative_to(seed).with_suffix("")
        for tree in ("lib/lean", "ir"):
            directory = Path(".lake/build") / tree / module.parent
            for artifact in (root / directory).glob(module.name + ".*"):
                if artifact.is_file() and not artifact.is_symlink():
                    (seed / directory).mkdir(parents=True, exist_ok=True)
                    shutil.copy2(artifact, seed / directory / artifact.name)


def worker_groups(cpus, free, *, offline=False):
    if offline:
        return (("corpus",),)
    if cpus >= 8 and free >= 8 * 1024**3:
        return (("probes",), ("replays",), ("other",))
    return (("probes", "replays"), ("other",))


def regress(index, groups, seed):
    group = "+".join(groups)
    options = [arg for name in groups for arg in ("--group", name)]
    with tempfile.TemporaryDirectory(prefix=f"regression-{index}-{group}-") as folder:
        started = time.monotonic()
        # The seed has a fresh Git directory, no remote, and no credentials.
        # Copy on write where available. Never hardlink writable build files.
        subprocess.run(["cp", "-a", "--reflink=auto", str(seed) + "/.", folder], check=True)
        env = dict(os.environ, CNLAW_TEST_LEAN_HEADER="1")
        # Each probe already runs next to several independent compilers.
        # Avoid a thread pool per tiny fixture on the four-core runners.
        if "probes" in groups or "replays" in groups:
            env["LEAN_NUM_THREADS"] = "1"
        subprocess.run([sys.executable, "scripts/verification/run_regressions.py",
                        "--index", str(index), "--count", "4", *options],
                       cwd=folder, check=True, env=env)
        print(f"Shard {index} ({group}) passed in {time.monotonic() - started:.1f}s", flush=True)


def prepare_regressions(seed):
    # A missing or outdated cache should compile the common dependencies once,
    # not once per private checkout. Each suite still checks its own targets.
    subprocess.run(["lake", "build", "CnLawNormVerify.Inventory", "CnLawNormVerify.Conformance",
                    "CnLawNormVerify.Adapter", "CnLaw.Kernel.DatedReference",
                    "CnLaw.Semantics.Constitution.Editions"], cwd=seed, check=True)


def run_regressions(lane, seed, *, offline=False):
    if not offline:
        prepare_regressions(seed)
    cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    groups = worker_groups(cpus, shutil.disk_usage(seed).free, offline=offline)
    with ThreadPoolExecutor(max_workers=len(groups) * len(SHARDS[lane])) as pool:
        workers = [pool.submit(regress, i, group, seed)
                   for i in SHARDS[lane] for group in groups]
        for worker in workers:
            worker.result()


def parallel_gates(lane):
    # With a cold cache or stale common dependencies, let the primary
    # proofs populate the shared checkout before starting the gates.
    if (lane != "core" or os.environ.get("GITHUB_EVENT_NAME") != "pull_request"
            or not (ROOT / ".lake/build/lib/lean/CnLaw.olean").is_file()
            or not shutil.which("flock")):
        return False
    ready = subprocess.run(["lake", "--no-build", "build", "CnLaw.Kernel.LegalModel.Attributes",
                            "CnLaw.Semantics.Shared.ActionVocabulary", "CnLaw.Generated.ValidityEvents"],
                           cwd=ROOT, stdout=subprocess.DEVNULL)
    return ready.returncode == 0


def primary_env(folder, parallel):
    # Only the main PR commands use this launcher. Never put it on the
    # workflow PATH or pass it to the private regression checkouts.
    env = dict(os.environ, CNLAW_CI_LAKE="", CNLAW_NATIVE_INVENTORY="1")
    if parallel:
        lake = shutil.which("lake")
        if not lake:
            raise RuntimeError("Lake is required for the PR checks")
        launcher = Path(folder) / "lake"
        shutil.copyfile(Path(__file__).with_name("ci_lake.sh"), launcher)
        launcher.chmod(0o700)
        # Keep the name of the elan proxy instead of resolving its symlink.
        env["CNLAW_CI_LAKE"] = os.path.abspath(lake)
        env["PATH"] = str(folder) + os.pathsep + os.environ["PATH"]
    return env


def run(lane, script, sha, *, offline=False):
    if (not script.strip() and not offline) or not sha:
        raise ValueError("A primary verification command and a commit are required")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if sha != head:
        raise ValueError("The checkout must match the workflow commit")
    if offline:
        with tempfile.TemporaryDirectory(prefix="corpus-seed-") as folder:
            checkout(ROOT, Path(folder), sha)
            run_regressions(lane, Path(folder), offline=True)
        return
    started = time.monotonic()
    with (
        tempfile.TemporaryDirectory(prefix="regression-seed-") as folder,
        tempfile.TemporaryDirectory(prefix="pr-gates-") as gates,
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        gate = pool.submit(parallel_gates, lane)
        seed = Path(folder)
        checkout(ROOT, seed, sha)
        # The regression checkouts and build outputs remain private. Finish
        # reading the original cache before either primary check opens it.
        seed_lake(ROOT, seed, lane)
        regressions = pool.submit(run_regressions, lane, seed)
        env = primary_env(gates, gate.result())
        # Keep primary checks in the original checkout, including its Lake cache.
        # Pass the script as an argument so child commands cannot consume it.
        subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=ROOT, check=True, env=env)
        regressions.result()
    print(f"{lane} and shards {SHARDS[lane]} passed in {time.monotonic() - started:.1f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=SHARDS)
    parser.add_argument("--offline", action="store_true", help="Run the corpus and offline Git tests")
    args = parser.parse_args()
    run(args.lane, "" if args.offline else sys.stdin.read(), os.environ["GITHUB_SHA"], offline=args.offline)
