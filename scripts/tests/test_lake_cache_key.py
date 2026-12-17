"""Verify cache identity follows committed source inputs, not irrelevant changes."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "lake_cache_key", ROOT / "scripts/verification/lake_cache_key.py"
)
cache_key = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache_key)


class LakeCacheKeyTests(unittest.TestCase):
    def test_inputs_and_non_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                subprocess.run(["git", *args], cwd=root, check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            git("init")
            git("config", "user.email", "fixture@example.invalid")
            git("config", "user.name", "Fixture")
            for name in cache_key.INPUTS:
                path = root / name
                if path.suffix or name == "lean-toolchain":
                    path.write_text("fixture\n")
                else:
                    path.mkdir()
                    (path / "Fixture.lean").write_text("fixture\n")
            git("add", ".")
            git("commit", "-m", "baseline")
            first = cache_key.fingerprint(root)
            (root / "README.md").write_text("documentation only\n")
            git("add", "README.md")
            git("commit", "-m", "docs")
            self.assertEqual(cache_key.fingerprint(root), first)
            (root / "CnLawNormVerify/Fixture.lean").write_text("changed compiler tool\n")
            git("add", "CnLawNormVerify/Fixture.lean")
            git("commit", "-m", "verifier")
            second = cache_key.fingerprint(root)
            self.assertNotEqual(second, first)
            (root / "lean-toolchain").write_text("different Lean\n")
            git("add", "lean-toolchain")
            git("commit", "-m", "toolchain")
            self.assertNotEqual(cache_key.fingerprint(root), second)
            git("rm", "Main.lean")
            git("commit", "-m", "missing input")
            with self.assertRaisesRegex(ValueError, "Main.lean"):
                cache_key.fingerprint(root)

    def test_one_core_cache_restore_serves_proofs_and_advisory(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        key = "key: lake-${{ runner.os }}-v2-${{ steps.lake-key.outputs.key }}"
        self.assertEqual(workflow.count(key), 1)
        self.assertEqual(workflow.count("scripts/verification/lake_cache_key.py"), 1)
        self.assertEqual(workflow.count("lake-${{ runner.os }}-v2-\n"), 1)
        self.assertIn("key: lake-national-", workflow)


class CacheExtractionTests(unittest.TestCase):
    def test_only_the_four_cache_restores_use_the_decoder(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertEqual(workflow.count("bash scripts/verification/cache_restore_path.sh"), 2)
        steps = workflow.split("      - name:")
        restores = [step for step in steps if "uses: actions/cache@v5" in step
                    or "uses: actions/cache/restore@v5" in step]
        self.assertEqual(len(restores), 4)
        self.assertEqual([step for step in steps if "PATH: ${{ steps.decoder.outputs.path }}" in step],
                         restores)
        for step in restores:
            self.assertIn("if: steps.changes.outputs.docs_only != 'true'", step)

    @unittest.skipUnless(sys.platform == "linux", "Linux runner tools")
    def test_cache_decoder_reads_existing_archives(self):
        script = ROOT / "scripts/verification/cache_restore_path.sh"
        with tempfile.TemporaryDirectory() as tmp:
            output = subprocess.check_output(["bash", str(script)], text=True,
                                             env=dict(os.environ, RUNNER_TEMP=tmp))
            self.assertTrue(output.startswith("path="))
            path = output.removeprefix("path=").rstrip("\n")
            if not all(os.access(tool, os.X_OK) for tool in ("/usr/bin/pzstd", "/usr/bin/unzstd")):
                self.assertEqual(path, os.environ["PATH"])
                return
            directory, original = path.split(os.pathsep, 1)
            self.assertEqual(original, os.environ["PATH"])
            self.assertEqual(Path(directory).parent, Path(tmp))
            self.assertEqual([p.name for p in Path(directory).iterdir()], ["unzstd"])
            data = b"cached Lean artifacts\x00" * 1024
            archive = subprocess.check_output(["/usr/bin/zstd", "-c"], input=data)

            def decode(blob, *options):
                return subprocess.run(["unzstd", *options, "-d"], env=dict(os.environ, PATH=path),
                                      input=blob, capture_output=True, check=True).stdout

            self.assertEqual(decode(archive), data)
            self.assertEqual(decode(archive, "--long=30"), data)
            with self.assertRaises(subprocess.CalledProcessError):
                decode(archive[:len(archive) // 2])


if __name__ == "__main__":
    unittest.main()
