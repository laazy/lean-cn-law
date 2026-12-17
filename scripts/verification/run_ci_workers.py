"""Run a required check and two isolated regression shards on one CI runner."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import os
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
SHARDS = {"core": (0, 2), "national": (1, 3)}


def checkout(root, target, sha):
    # Independent refs, index and Lake outputs. In particular, never copy the
    # main worker's build directory while its compiler is writing to it.
    subprocess.run(["git", "init", "-q", str(target)], check=True)
    subprocess.run(["git", "fetch", "--quiet", "--no-tags", "--depth=2",
                    str(root), sha], cwd=target, check=True)
    subprocess.run(["git", "checkout", "-q", "--detach", sha], cwd=target, check=True)


def regress(index, sha):
    with tempfile.TemporaryDirectory(prefix=f"regression-{index}-") as folder:
        target = Path(folder)
        checkout(ROOT, target, sha)
        subprocess.run([sys.executable, "scripts/verification/run_regressions.py",
                        "--index", str(index), "--count", "4"], cwd=target, check=True)


def run(lane, script, sha):
    if not script.strip() or not sha:
        raise ValueError("A primary verification command and a commit are required")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if sha != head:
        raise ValueError("The checkout must match the workflow commit")
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=2) as pool:
        workers = [pool.submit(regress, i, sha) for i in SHARDS[lane]]
        # Keep primary checks in the original checkout, including its Lake cache.
        # Pass the script as an argument so child commands cannot consume it.
        subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=ROOT, check=True)
        for worker in workers:
            worker.result()
    print(f"{lane} and shards {SHARDS[lane]} passed in {time.monotonic() - started:.1f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=SHARDS)
    run(parser.parse_args().lane, sys.stdin.read(), os.environ["GITHUB_SHA"])
