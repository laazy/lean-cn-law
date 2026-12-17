"""Verify cache identity follows committed source inputs, not irrelevant changes."""
import importlib.util
from pathlib import Path
import subprocess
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


if __name__ == "__main__":
    unittest.main()
