#!/usr/bin/env python3
"""Unit tests for repository scalability & governance infrastructure."""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_defect_ledger  # noqa: E402
import build_site  # noqa: E402


class RepoInfraTests(unittest.TestCase):
    def test_compute_repo_metrics_consistent(self) -> None:
        m = build_site.compute_repo_metrics()
        self.assertGreaterEqual(m["total_corpora"], 39)
        self.assertGreaterEqual(m["total_theorems"], 246)
        self.assertEqual(m["v02_theorems"], m["total_theorems"] - build_site.PHASE1_THEOREMS)
        self.assertEqual(m["v02_corpora"], m["total_corpora"] - build_site.PHASE1_CORPORA)
        self.assertEqual(m["v02_articles"], m["total_articles"] - build_site.PHASE1_ARTICLES)
        self.assertEqual(m["v02_refs"], m["live_refs"] - build_site.PHASE1_REFS)
        self.assertEqual(m["bankruptcy_total"], m["bankruptcy_semantic"] + m["bankruptcy_structure"])
        self.assertEqual(m["bankruptcy_structure"], 6)
        self.assertGreaterEqual(m["lean_files"], 53)

    def test_skeleton_proofs_chunked_without_max_rec_depth(self) -> None:
        skel = (ROOT / "CnLaw" / "Generated" / "SkeletonProofs.lean").read_text(encoding="utf-8")
        self.assertNotIn("maxRecDepth", skel)
        self.assertIn("resolvedRefs_chunk_0", skel)
        self.assertIn("allRefsOk_append", skel)
        self.assertIn("sections_chunk_0", skel)
        self.assertIn("articlesContiguousFrom_append", skel)
        self.assertIn("articlesContiguousFrom_go_append", skel)

    def test_company_law_cross_statute_ref_extracted(self) -> None:
        skel = (ROOT / "CnLaw" / "Generated" / "SkeletonProofs.lean").read_text(encoding="utf-8")
        self.assertTrue(
            any(
                "sec := CnLaw.Generated.EcologicalTortInterp.sec_14," in line
                and "sec := CnLaw.Generated.CompanyLaw.sec_21," in line
                for line in skel.splitlines()
            ),
            "Missing EcologicalTortInterp.sec_14 -> CompanyLaw.sec_21 edge in SkeletonProofs.lean",
        )

    def test_phase3_report_routes_only_stage3_text(self) -> None:
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        with TemporaryDirectory() as tmp:
            sandbox = Path(tmp)
            for lang, base in (("zh", sandbox / "docs"), ("en", sandbox / "docs" / "en")):
                base.mkdir(parents=True, exist_ok=True)
                for name in ("findings-for-public.md", "amendment-proposals.md", "legal-mapping.md"):
                    (base / name).write_text(
                        "## Earlier material\n\n<!-- phase:v0.2 -->\n\nOld material\n"
                        f"\n<!-- phase:v0.3 -->\n\n## Stage III {name} ({lang})\n", encoding="utf-8",
                    )
            with patch.multiple(build_site, ROOT=sandbox, RESEARCH_TOPICS={}):
                for lang in ("zh", "en"):
                    rendered = build_site.render_phase3_research(lang)
                    self.assertNotIn("Earlier material", rendered)
                    self.assertNotIn("Old material", rendered)
                    for name in ("findings-for-public.md", "amendment-proposals.md", "legal-mapping.md"):
                        self.assertIn(f"Stage III {name} ({lang})", rendered)

                # Sharded docs/{,en/}mapping/<dept>/<topic>.md entries render automatically in phase-3.html
                for lang, mdir in (("zh", sandbox / "docs/mapping/civil-commercial"), ("en", sandbox / "docs/en/mapping/civil-commercial")):
                    mdir.mkdir(parents=True, exist_ok=True)
                    (mdir / "demo.md").write_text(
                        f"# Shard Header\n\n## Sharded Civil Entry ({lang})\n\nBody text.\n",
                        encoding="utf-8",
                    )
                for lang in ("zh", "en"):
                    rendered = build_site.render_phase3_research(lang)
                    self.assertIn(f"Sharded Civil Entry ({lang})", rendered)
                    self.assertNotIn("Shard Header", rendered)

    def test_bilingual_governance_and_dev_docs_generated(self) -> None:
        for rel in (
            "docs/developer-guide.md",
            "docs/en/developer-guide.md",
            "site/docs/developer-guide.html",
            "site/en/docs/developer-guide.html",
            "docs/maintainer-playbook.md",
            "docs/en/maintainer-playbook.md",
            "site/docs/maintainer-playbook.html",
            "site/en/docs/maintainer-playbook.html",
            "site/docs/dashboard.html",
            "site/en/docs/dashboard.html",
            "site/defects/index.html",
            "site/en/defects/index.html",
            "site/theorem-map/index.html",
            "site/en/theorem-map/index.html",
            "site/assets/theorem-map/atlas-data.js",
            "site/assets/theorem-map/progress-data.js",
            "site/assets/theorem-map/explain-data.js",
            "site/assets/theorem-map/engine-core.js",
            "site/assets/theorem-map/engine-app.js",
            "site/assets/theorem-map/theorem-map.js",
            "site/assets/theorem-map/theorem-map.css",
            "site/assets/defects.js",
            "site/assets/defects_ledger.json",
        ):
            p = ROOT / rel
            self.assertTrue(p.exists(), f"Missing {rel}")
            raw = p.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Unexpected BOM in {rel}")
            self.assertNotIn(b"\r\n", raw, f"Unexpected CRLF in {rel}")
        self.assertEqual(
            (ROOT / "site/assets/defects_ledger.json").read_bytes(),
            (ROOT / "results/unified_defects_ledger.json").read_bytes(),
            "site/assets/defects_ledger.json and results/unified_defects_ledger.json must match; "
            "topic PRs should leave both untouched at base and let post-merge sync-status.yml refresh them.",
        )

    def test_all_tracked_text_files_committed_with_lf(self) -> None:
        listing = subprocess.run(
            ["git", "ls-files", "--eol", "-z"],
            cwd=ROOT, check=True, capture_output=True,
        )
        offenders = []
        for record in listing.stdout.decode("utf-8", "surrogateescape").split("\0"):
            if not record:
                continue
            meta, _, rel = record.partition("\t")
            index_eol = meta.split()[0] if meta.split() else ""
            if index_eol in ("i/crlf", "i/mixed"):
                offenders.append(f"{rel} ({meta.strip()})")
        self.assertEqual(
            offenders,
            [],
            "Tracked text files must be committed with LF line endings, as required by "
            "`.gitattributes` (`* text=auto eol=lf`). A CRLF blob here means the commit "
            "path bypassed git's clean filters (e.g. API or plumbing commit); rewrite the "
            "file with LF and commit it through a normal git commit.",
        )

    def test_agents_md_remains_timeless_constitution(self) -> None:
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        # AGENTS.md should not embed volatile corpus milestone counts or local untracked paths
        self.assertNotIn("1,269", agents)
        self.assertNotIn("xhs_promo", agents)
        self.assertIn("docs/developer-guide.md", agents)
        self.assertIn("docs/maintainer-playbook.md", agents)

    def test_standard_apache_2_0_license_and_notice(self) -> None:
        license_raw = (ROOT / "LICENSE").read_bytes()
        self.assertNotIn(b"\r\n", license_raw)
        self.assertFalse(license_raw.startswith(b"\xef\xbb\xbf"))
        license_text = license_raw.decode("utf-8")
        self.assertEqual(len(license_text.splitlines()), 201)
        self.assertIn("Version 2.0, January 2004", license_text)
        self.assertIn("END OF TERMS AND CONDITIONS", license_text)
        self.assertIn("APPENDIX: How to apply the Apache License to your work.", license_text)
        self.assertIn("limitations under the License.", license_text)

        notice_text = (ROOT / "NOTICE").read_text(encoding="utf-8")
        self.assertIn("Apache License", notice_text)
        self.assertIn("《中华人民共和国著作权法》第五条第（一）项", notice_text)

    def test_official_agent_skills_frontmatter_and_index(self) -> None:
        expected_skills = (
            "lean-cn-law-start",
            "lean-cn-law-legal-review",
            "lean-cn-law-formalize",
            "lean-cn-law-domain-lead",
            "lean-cn-law-pr-review",
            "lean-cn-law-pr-repair",
            "lean-cn-law-governance-rsi",
            "lean-cn-law-clear-writing",
        )
        readme = (ROOT / ".agents" / "skills" / "README.md").read_text(encoding="utf-8")
        for skill in expected_skills:
            skill_path = ROOT / ".agents" / "skills" / skill / "SKILL.md"
            self.assertTrue(skill_path.is_file(), f"Missing skill file: {skill_path}")
            raw = skill_path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"Unexpected BOM in {skill_path}")
            self.assertNotIn(b"\r\n", raw, f"Unexpected CRLF in {skill_path}")
            text = raw.decode("utf-8")
            fm_match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
            self.assertIsNotNone(fm_match, f"Missing YAML frontmatter in {skill_path}")
            fm = fm_match.group(1)
            self.assertRegex(fm, rf"(?m)^name:\s*{re.escape(skill)}\s*$")
            self.assertRegex(fm, r"(?m)^description:\s*.+$")
            self.assertIn(f"{skill}/SKILL.md", readme)

    def test_author_repair_route_and_pr_verification_commands(self) -> None:
        rel = ".agents/skills/lean-cn-law-pr-repair/SKILL.md"
        self.assertIn(f"]({rel})", (ROOT / "AGENTS.md").read_text(encoding="utf-8"))
        skill = (ROOT / rel).read_text(encoding="utf-8")
        self.assertTrue(skill.endswith("\n"))
        self.assertIn("../lean-cn-law-pr-review/SKILL.md", skill)
        commands = [shlex.split(line) for line in skill.splitlines() if line.startswith(("python ", "python3 "))]
        checks = [cmd for cmd in commands if cmd[1:2] == ["scripts/verify_all.py"]]
        self.assertTrue(any("--stage" not in cmd for cmd in checks), "Missing full pre-commit verification")
        for cmd in checks:
            self.assertIn("--base", cmd)
            self.assertNotIn("--no-base", cmd)
        norm = [cmd for cmd in commands if cmd[1:2] == ["scripts/build_norm_verify.py"]]
        for flag in ("--check", "--required-base", "--require-complete-base"):
            self.assertTrue(any(flag in cmd for cmd in norm), f"Missing NormVerify {flag}")
        self.assertTrue(any(cmd[1:2] == ["scripts/norm_verify_advisory.py"] for cmd in commands))

    def test_codeowners_anti_flood_policy(self) -> None:
        co_path = ROOT / ".github" / "CODEOWNERS"
        self.assertTrue(co_path.is_file())
        lines = [
            line.strip()
            for line in co_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        for line in lines:
            pattern = line.split()[0]
            self.assertNotEqual(pattern, "*", "Global '*' wildcard in CODEOWNERS causes review-email floods")
        patterns = {line.split()[0]: line.split()[1:] for line in lines}
        for dept_dir in (
            "/CnLaw/Semantics/Constitutional/",
            "/CnLaw/Semantics/CivilCommercial/",
            "/CnLaw/Semantics/Administrative/",
            "/CnLaw/Semantics/Economic/",
            "/CnLaw/Semantics/Social/",
            "/CnLaw/Semantics/Ecology/",
            "/CnLaw/Semantics/Criminal/",
            "/CnLaw/Semantics/Procedural/",
        ):
            self.assertIn(dept_dir, patterns, f"Missing department CODEOWNERS route: {dept_dir}")
            self.assertNotIn("@YinkaiYu", patterns[dept_dir], f"Owner should not be auto-pinged on {dept_dir}")
        owner_paths = {pat for pat, owners in patterns.items() if "@YinkaiYu" in owners}
        allowed_owner_paths = {
            "/AGENTS.md",
            "/GOVERNANCE.md",
            "/LICENSE",
            "/docs/decisions.md",
            "/docs/ROADMAP.md",
            "/docs/en/ROADMAP.md",
            "/.github/",
            "/.github/workflows/",
            "/.github/actions/",
        }
        self.assertTrue(
            owner_paths.issubset(allowed_owner_paths),
            f"@YinkaiYu unexpectedly routed on non-constitutional paths: {owner_paths - allowed_owner_paths}",
        )

    def test_status_sync_keeps_generated_commit_on_its_input_revision(self) -> None:
        workflow = (ROOT / ".github/workflows/sync-status.yml").read_text(encoding="utf-8")
        writeback = workflow.split("id: writeback", 1)[1]
        self.assertNotIn("git pull --rebase", writeback)
        self.assertNotIn("git rebase ", writeback)
        self.assertIn("generated_base=$(git rev-parse HEAD^)", writeback)
        before_push, fallback = writeback.split("if git push origin HEAD:main", 1)
        before_publish, _ = fallback.split("source scripts/publish_sync_branch.sh", 1)
        for stage in (before_push, before_publish):
            fetch = stage.index("git fetch origin main")
            remote = stage.index("remote_main=$(git rev-parse FETCH_HEAD)", fetch)
            guard = stage.index('if [ "$remote_main" != "$generated_base" ]', remote)
            self.assertIn("exit 0", stage[guard:].split("\n          fi", 1)[0])

    def test_sync_status_workflow_covers_unified_ledger_and_portal(self) -> None:
        wf = (ROOT / ".github" / "workflows" / "sync-status.yml").read_text(encoding="utf-8")
        idx_ledger = wf.find("python3 scripts/build_defect_ledger.py")
        idx_sync = wf.find("python3 scripts/sync_registry.py --all")
        idx_site = wf.find("python3 scripts/build_site.py")
        self.assertGreater(idx_ledger, 0)
        self.assertGreater(idx_sync, idx_ledger, "build_defect_ledger.py must run before sync_registry.py")
        self.assertGreater(idx_site, idx_sync, "sync_registry.py must run before build_site.py")
        for rel in (
            "results/unified_defects_ledger.json",
            "site/assets/defects_ledger.json",
            "site/docs/dashboard.html",
            "site/en/docs/dashboard.html",
            "site/defects/index.html",
            "site/en/defects/index.html",
            "site/theorem-map/index.html",
            "site/en/theorem-map/index.html",
            "site/assets/theorem-map/progress-data.js",
            "site/assets/theorem-map/explain-data.js",
        ):
            self.assertGreaterEqual(
                wf.count(rel), 2, f"Expected {rel} in both allowlist and git add in sync-status.yml"
            )

    def test_topic_isolation_for_defect_ledger_and_volatile_portal_pages(self) -> None:
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        self.assertEqual(build_defect_ledger.check_topic_ledger(ROOT), 0)
        with TemporaryDirectory() as tmp:
            sandbox = Path(tmp)
            for rel, base_text, rendered, edited in (
                ("site/docs/dashboard.html", "<html>base</html>\n", "<html>fresh</html>\n", "<html>hand-edited</html>\n"),
                ("site/assets/defects_ledger.json", '{"summary":{"total":732}}\n', '{"summary":{"total":733}}\n', '{"summary":{"total":999}}\n'),
            ):
                with self.subTest(rel=rel):
                    target = sandbox / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(base_text, encoding="utf-8", newline="\n")
                    with patch.object(build_site, "read_base_file", return_value=base_text):
                        self.assertEqual(
                            build_site.check_isolated_pages(sandbox, [(target, rel, rendered)], "a" * 40),
                            [],
                        )
                        target.write_text(rendered, encoding="utf-8", newline="\n")
                        self.assertEqual(
                            build_site.check_isolated_pages(sandbox, [(target, rel, rendered)], "a" * 40),
                            [],
                        )
                        target.write_text(edited, encoding="utf-8", newline="\n")
                        errors = build_site.check_isolated_pages(sandbox, [(target, rel, rendered)], "a" * 40)
                        self.assertEqual(len(errors), 1)
                        self.assertIn(rel, errors[0])


if __name__ == "__main__":
    unittest.main()
