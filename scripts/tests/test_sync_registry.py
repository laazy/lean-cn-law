"""Unit tests for scripts/sync_registry.py."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import sync_registry  # noqa: E402


class LeanScanTests(unittest.TestCase):
    def test_nested_comments_escapes_and_offsets(self):
        import verify

        text = ('-- /- ignored\nnamespace A\n/- outer\n/- " -/ nested\n-/theorem one : True := trivial\n'
                'def s := "a\\\n\\"/-\n--"\n/- closed -/ theorem two : True := trivial\n'
                'theorem three : True := trivial\nend A\n')
        continued, lines = {}, {}
        names = sync_registry.scan_public_theorems_in_source(
            text, lines=lines, continued_lines=continued)
        self.assertEqual(names, ["A.one", "A.two", "A.three"])
        self.assertEqual(lines, {"A.one": 5, "A.two": 9, "A.three": 10})
        self.assertEqual(continued, {4: None, 5: 2, 7: None, 8: 3})
        expected = ('\nnamespace A\n \n\ntheorem one : True := trivial\n'
                    'def s := "\n\n"\n  theorem two : True := trivial\n'
                    'theorem three : True := trivial\nend A\n')
        self.assertEqual(sync_registry.strip_lean_comments_and_strings(text), expected)
        self.assertEqual(verify.strip_lean_comments_and_strings(text), expected.replace('"\n\n"', '"\n"'))

    def test_first_line_and_continuations_without_theorems(self):
        lines = {}
        result = sync_registry.scan_public_theorems_in_source(
            "theorem first : True := trivial\r\nnamespace A\r\n@[simp] theorem last : True := trivial",
            lines=lines)
        self.assertEqual(result, ["first", "A.last"])
        self.assertEqual(lines, {"first": 1, "A.last": 3})
        continued = {}
        result = sync_registry.scan_public_theorems_in_source(
            "/- first\nsecond -/ def a := 1", continued_lines=continued)
        self.assertEqual(result, [])
        self.assertEqual(continued, {2: 9})

    def test_unterminated_spans_and_adjacent_tokens(self):
        strip = sync_registry.strip_lean_comments_and_strings
        for source, expected in [('a/-x-/b--c', 'a b'), ('a"b\\', 'a"'),
                                 ('a/-/-x-/\nignored', 'a \n'), ('a"b\\\n', 'a"\n'),
                                 ('a"\\\\"b', 'a""b'), ('a/-x-//-y-/b', 'a  b')]:
            self.assertEqual(strip(source), expected, source)


class TopicTargetTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.mappings = ("docs/legal-mapping.md", "docs/en/legal-mapping.md")
        self.base = {"CnLaw.lean": "", "CnLaw/AxiomAudit.lean": ""}
        for rel in self.mappings:
            self.base[rel] = "# Mapping\n<!-- mapping-shards:start -->\n<!-- mapping-shards:end -->\n"
        for rel, content in self.base.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
        for stub in (
            patch.object(sync_registry, "_git_show_optional", side_effect=lambda root, rev, rel: self.base[rel]),
            patch.object(sync_registry, "collect_live_metrics", return_value={}),
            patch.object(sync_registry, "render_snapshots", return_value={}),
        ):
            stub.start()
            self.addCleanup(stub.stop)

    def test_deleted_files_cannot_skip_validation(self) -> None:
        for rel, content in self.base.items():
            with self.subTest(deleted=rel):
                target = self.root / rel
                target.unlink()
                try:
                    for base in (None, "base"):
                        with self.assertRaisesRegex(FileNotFoundError, target.name):
                            sync_registry.check_topic(self.root, base=base)
                    if rel in self.mappings:
                        with self.assertRaisesRegex(FileNotFoundError, target.name):
                            sync_registry.run_sync(sync_mapping=True, check=True, root=self.root)
                    self.assertFalse(target.exists())
                finally:
                    target.write_text(content, encoding="utf-8", newline="\n")

    def test_existing_marker_pair_cannot_disappear(self) -> None:
        for rel in self.mappings:
            with self.subTest(mapping=rel):
                target = self.root / rel
                target.write_text("# Mapping\n", encoding="utf-8")
                try:
                    with self.assertRaisesRegex(ValueError, "mapping-shards"):
                        sync_registry.check_topic(self.root, base="base")
                finally:
                    target.write_text(self.base[rel], encoding="utf-8", newline="\n")

    def test_first_assembly_can_be_deferred_but_not_partially_installed(self) -> None:
        rel = self.mappings[0]
        target = self.root / rel
        self.base[rel] = "# Mapping\n"
        shard = target.parent / "mapping/social.md"
        shard.parent.mkdir()
        shard.write_text("## Topic\n", encoding="utf-8")
        # The current empty block omits a live topic.
        with self.assertRaisesRegex(ValueError, "mapping-shards"):
            sync_registry.check_topic(self.root, base="base")
        target.write_text(self.base[rel], encoding="utf-8")
        self.assertEqual(sync_registry.check_topic(self.root, base="base"), 0)
        target.write_text(sync_registry.render_legal_mapping(self.root, lang="zh"), encoding="utf-8")
        self.assertEqual(sync_registry.check_topic(self.root, base="base"), 0)

    def test_complete_assembly_can_repair_broken_base_markers(self) -> None:
        self.base[self.mappings[0]] = "# Mapping\n<!-- mapping-shards:start -->\n"
        self.assertEqual(sync_registry.check_topic(self.root, base="base"), 0)


class SyncRegistryTests(unittest.TestCase):
    def test_bad_snapshot_markers_fail_closed(self) -> None:
        start, end = sync_registry.PORTAL_PROGRESS_START, sync_registry.PORTAL_PROGRESS_END
        for text in (start, end, end + start, start + start + end, start + end + end):
            with self.subTest(text=text), self.assertRaises(ValueError):
                sync_registry.replace_marker_block(text, start, end, "new", "index.html")

    def test_topic_and_snapshot_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for rel in ("corpus/manifest.json", "reports/skeleton_audit.json", "results/summary.json"):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("{}", encoding="utf-8")
            lean = root / "CnLaw"
            (lean / "Semantics" / "CivilCommercial").mkdir(parents=True)
            (lean / "Semantics" / "Social").mkdir(parents=True)
            registry = root / "CnLaw.lean"
            audit = lean / "AxiomAudit.lean"
            registry.write_text(sync_registry.render_cnlaw_root(root), encoding="utf-8", newline="\n")
            audit.write_text(sync_registry.render_axiom_audit(root), encoding="utf-8", newline="\n")
            files = ("README.md", "README_EN.md", "docs/STATUS.md", "docs/en/STATUS.md",
                     "site/index.html", "site/en/index.html")
            original = {
                "CnLaw.lean": registry.read_bytes(),
                "CnLaw/AxiomAudit.lean": audit.read_bytes(),
            }
            for rel in files:
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / rel).read_bytes())
                original[rel] = path.read_bytes()
            for rel in ("docs/legal-mapping.md", "docs/en/legal-mapping.md"):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(
                    "# Mapping\n\n<!-- phase:v0.3 -->\n\n<!-- mapping-shards:start -->\n<!-- mapping-shards:end -->\n",
                    encoding="utf-8",
                    newline="\n",
                )
                original[rel] = path.read_bytes()

            def base_file(root, base, rel):
                return original[rel].decode("utf-8")

            # Two independent topic contributions before the next post-merge sync.
            # Neither touches CnLaw.lean, AxiomAudit.lean, legal-mapping.md, or the 6 dashboard snapshots.
            topic_specs = (
                ("CivilCommercial", "First", "civil-commercial", "first"),
                ("Social", "Second", "social", "second"),
            )
            with patch.object(sync_registry, "_git_show_optional", side_effect=base_file):
                for dept, mod, slug, topic in topic_specs:
                    (lean / "Semantics" / dept / f"{mod}.lean").write_text(
                        f"namespace CnLaw.Semantics.{mod}\ntheorem {topic}_ok : True := True.intro\nend CnLaw.Semantics.{mod}\n",
                        encoding="utf-8",
                        newline="\n",
                    )
                    for lang_dir in ("docs/mapping", "docs/en/mapping"):
                        shard = root / lang_dir / slug / f"{topic}.md"
                        shard.parent.mkdir(parents=True, exist_ok=True)
                        shard.write_text(
                            f"# Shard\n\n## Topic {mod}\n\nSee [source](../../../CnLaw/Semantics/{dept}/{mod}.lean).\n",
                            encoding="utf-8",
                            newline="\n",
                        )
                    self.assertEqual(sync_registry.check_topic(root), 0)
                    self.assertEqual(sync_registry.check_topic(root, base="base"), 0)
                    self.assertEqual({rel: (root / rel).read_bytes() for rel in files}, {r: original[r] for r in files})

                # Corrupting CnLaw.lean, AxiomAudit.lean, mapping-shards, or dashboard blocks fails closed against base.
                registry.write_text("-- bad manual edit\n", encoding="utf-8", newline="\n")
                with self.assertRaisesRegex(ValueError, "Restore base CnLaw.lean"):
                    sync_registry.check_topic(root, base="base")
                registry.write_bytes(original["CnLaw.lean"])

                audit.write_text("-- bad manual audit\n", encoding="utf-8", newline="\n")
                with self.assertRaisesRegex(ValueError, "Restore base CnLaw/AxiomAudit.lean"):
                    sync_registry.check_topic(root, base="base")
                audit.write_bytes(original["CnLaw/AxiomAudit.lean"])

                zh_map = root / "docs/legal-mapping.md"
                zh_map.write_text(
                    zh_map.read_text(encoding="utf-8").replace(
                        sync_registry.MAPPING_SHARDS_START,
                        sync_registry.MAPPING_SHARDS_START + "\nbad shard edit",
                    ),
                    encoding="utf-8",
                    newline="\n",
                )
                with self.assertRaisesRegex(ValueError, "Restore base mapping-shards"):
                    sync_registry.check_topic(root, base="base")
                zh_map.write_bytes(original["docs/legal-mapping.md"])

                portal = root / "site/index.html"
                portal.write_bytes(b"intro\n" + original["site/index.html"])
                self.assertEqual(sync_registry.check_topic(root, base="base"), 0)
                marker = sync_registry.PORTAL_PROGRESS_START.encode()
                portal.write_bytes(portal.read_bytes().replace(marker, marker + b"bad"))
                with self.assertRaisesRegex(ValueError, "Restore"):
                    sync_registry.check_topic(root, base="base")

                # Full post-merge sync updates every global file cleanly in one pass.
                self.assertEqual(
                    sync_registry.run_sync(
                        sync_imports=True,
                        sync_audit=True,
                        sync_mapping=True,
                        sync_status=True,
                        check=False,
                        root=root,
                    ),
                    0,
                )
                self.assertTrue(portal.read_bytes().startswith(b"intro\n"))
                self.assertEqual(sync_registry.check_topic(root, base="base"), 0)
                self.assertEqual(
                    sync_registry.run_sync(
                        sync_imports=True,
                        sync_audit=True,
                        sync_mapping=True,
                        sync_status=True,
                        check=True,
                        root=root,
                    ),
                    0,
                )
                self.assertIn("import CnLaw.Semantics.CivilCommercial.First", registry.read_text(encoding="utf-8"))
                self.assertIn("import CnLaw.Semantics.Social.Second", registry.read_text(encoding="utf-8"))
                audit_text = audit.read_text(encoding="utf-8")
                self.assertIn("#print axioms CnLaw.Semantics.First.first_ok", audit_text)
                self.assertIn("#print axioms CnLaw.Semantics.Second.second_ok", audit_text)
                zh_map_text = zh_map.read_text(encoding="utf-8")
                self.assertIn("## Topic First", zh_map_text)
                self.assertIn("## Topic Second", zh_map_text)
                self.assertIn("[source](../CnLaw/Semantics/CivilCommercial/First.lean)", zh_map_text)
                self.assertIn("5 / 2**", (root / "docs/en/STATUS.md").read_text(encoding="utf-8"))
                portal.unlink()
                with self.assertRaises(FileNotFoundError):
                    sync_registry.check_topic(root)

    def test_discover_cnlaw_modules_post_1248_layout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            for rel in (
                "CnLaw/Kernel/Basic.lean",
                "CnLaw/Kernel/Norm.lean",
                "CnLaw/Generated/CivilCommercial/CompanyLaw.lean",
                "CnLaw/Generated/CivilCommercial/CompanyLaw/Part001.lean",
                "CnLaw/Semantics/CivilCommercial/Bankruptcy/Basic.lean",
                "CnLaw/Semantics/Social/LaborContract/Basic.lean",
                "CnLaw/Examples/ExceptionCases.lean",
                "CnLaw/Findings/NationalSweepDiscoveries.lean",
                "CnLaw/AxiomAudit.lean",
            ):
                p = base / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("-- stub\n", encoding="utf-8")

            mods = sync_registry.discover_cnlaw_modules(base)
            self.assertEqual(
                mods,
                [
                    "CnLaw.Kernel.Basic",
                    "CnLaw.Kernel.Norm",
                    "CnLaw.Generated.CivilCommercial.CompanyLaw",
                    "CnLaw.Semantics.CivilCommercial.Bankruptcy.Basic",
                    "CnLaw.Semantics.Social.LaborContract.Basic",
                    "CnLaw.Examples.ExceptionCases",
                    "CnLaw.Findings.NationalSweepDiscoveries",
                ],
            )

    def test_renderers_keep_semantic_modules_named_like_generated_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sources = {
                "AxiomAudit.lean": "",
                "Generated/Part001.lean": "",
                "Generated/Nested/Part002.lean": "",
                "Semantics/Constitution/AxiomAudit.lean":
                    "theorem auditNamed : True := True.intro\n",
                "Semantics/Constitution/Definitions.lean":
                    "def definitionOnly : Nat := 1\n",
                "Semantics/Constitution/Ordinary.lean":
                    "theorem ordinary : True := True.intro\n",
                "Semantics/Constitution/Part001.lean":
                    "theorem partNamed : True := True.intro\n",
                "Semantics/Constitution/Advisory.lean":
                    "-- @norm-verify-advisory\n"
                    "theorem advisoryOnly : True := True.intro\n",
            }
            for relative, source in sources.items():
                path = root / "CnLaw" / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding="utf-8")

            self.assertEqual(
                [line for line in sync_registry.render_cnlaw_root(root).splitlines()
                 if line.startswith("import ")],
                [
                    "import CnLaw.Semantics.Constitution.AxiomAudit",
                    "import CnLaw.Semantics.Constitution.Definitions",
                    "import CnLaw.Semantics.Constitution.Ordinary",
                    "import CnLaw.Semantics.Constitution.Part001",
                ],
            )
            self.assertEqual(
                [line for line in sync_registry.render_axiom_audit(root).splitlines()
                 if line.startswith("#print axioms ")],
                [
                    "#print axioms auditNamed",
                    "#print axioms ordinary",
                    "#print axioms partNamed",
                ],
            )

    def test_scan_public_theorems_handles_lean_scopes_and_escapes(self) -> None:
        source = """namespace Outer.Inner
section LocalSec
-- theorem commented_out : True := True.intro
/- nested /- theorem block_comment : True := True.intro -/ -/
def s := "theorem in_string : True := True.intro"
mutual
  def a : Nat := 0
end
theorem
  multiline : True := True.intro
@[simp] theorem α : True := True.intro
theorem «中文定理» : True := True.intro
theorem «a.b» : True := True.intro
theorem a.b : True := True.intro
theorem «a b'» : True := True.intro
theorem «plain» : True := True.intro
theorem _root_.TopRoot : True := True.intro
open Outer in theorem inline_open : True := True.intro
private theorem hidden : True := True.intro
end LocalSec
end Inner
theorem outer_only : True := True.intro
end Outer
"""
        self.assertEqual(
            sync_registry.scan_public_theorems_in_source(source),
            [
                "Outer.Inner.multiline",
                "Outer.Inner.α",
                "Outer.Inner.«中文定理»",
                "Outer.Inner.«a.b»",
                "Outer.Inner.a.b",
                "Outer.Inner.«a b'»",
                "Outer.Inner.plain",
                "TopRoot",
                "Outer.Inner.inline_open",
                "Outer.outer_only",
            ],
        )

    def test_live_repository_passes_isolated_topic_check(self) -> None:
        self.assertEqual(sync_registry.check_topic(ROOT), 0)

    def test_render_legal_mapping_auto_appends_markers_when_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            mapping = root / "docs" / "legal-mapping.md"
            mapping.parent.mkdir(parents=True, exist_ok=True)
            mapping.write_text("# Mapping\n\nExisting section.\n", encoding="utf-8", newline="\n")

            rendered_empty = sync_registry.render_legal_mapping(root, lang="zh")
            self.assertIn(sync_registry.MAPPING_SHARDS_START, rendered_empty)
            self.assertIn(sync_registry.MAPPING_SHARDS_END, rendered_empty)
            mapping.write_text(rendered_empty, encoding="utf-8", newline="\n")
            self.assertEqual(sync_registry.render_legal_mapping(root, lang="zh"), rendered_empty)

            # Now test auto-append directly when markers are absent AND a shard has content.
            mapping.write_text("# Mapping\n\nExisting section.\n", encoding="utf-8", newline="\n")
            shard = root / "docs" / "mapping" / "social" / "demo.md"
            shard.parent.mkdir(parents=True, exist_ok=True)
            shard.write_text(
                "# Social\n\n## Demo Topic\n\nSee [source](../../../CnLaw/Semantics/Social/Demo.lean).\n",
                encoding="utf-8",
                newline="\n",
            )
            rendered = sync_registry.render_legal_mapping(root, lang="zh")
            self.assertIn(sync_registry.MAPPING_SHARDS_START, rendered)
            self.assertIn("## Demo Topic", rendered)
            self.assertIn("[source](../CnLaw/Semantics/Social/Demo.lean)", rendered)
            self.assertIn(sync_registry.MAPPING_SHARDS_END, rendered)
            mapping.write_text(rendered, encoding="utf-8", newline="\n")
            self.assertEqual(sync_registry.render_legal_mapping(root, lang="zh"), rendered)

    def test_replace_marker_block_is_idempotent(self) -> None:
        doc = "Intro\n<!-- status:start -->\nold\n<!-- status:end -->\nOutro\n"
        out1 = sync_registry.replace_marker_block(
            doc, sync_registry.STATUS_START, sync_registry.STATUS_END, "new table", "test.md"
        )
        out2 = sync_registry.replace_marker_block(
            out1, sync_registry.STATUS_START, sync_registry.STATUS_END, "new table", "test.md"
        )
        self.assertEqual(out1, out2)
        self.assertIn("new table", out1)
        self.assertNotIn("old", out1)

    def test_historical_refs_use_located_audit_total(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for rel in ("corpus/manifest.json", "results/summary.json", "CnLaw/AxiomAudit.lean"):
                path = root / rel
                path.parent.mkdir()
                path.write_text("{}" if path.suffix == ".json" else "", encoding="utf-8")
            audit = root / "reports" / "skeleton_audit.json"
            audit.parent.mkdir()
            for count in (0, 3):
                with self.subTest(count=count):
                    totals = {"located_historical_refs": count, "resolved_refs": 8, "external_refs": 1}
                    audit.write_text(json.dumps({"totals": totals}), encoding="utf-8")
                    metrics = sync_registry.collect_live_metrics(root)
                    self.assertEqual(metrics["historical_refs"], count)

    def test_normverify_readme_progress_bar_uses_verified_snapshot(self) -> None:
        snapshot = {"covered": 51, "total": 23249, "observedConclusions": 96, "revision": "fixture1"}
        metrics = sync_registry.collect_live_metrics(ROOT)
        metrics["normverify_article_coverage"] = snapshot
        for lang, label, render in (
            ("zh", "逐条机器对齐核验", sync_registry.render_readme_summary_zh),
            ("en", "Article-Level Machine Verification", sync_registry.render_readme_summary_en),
        ):
            row = next(line for line in render(metrics).splitlines() if label in line)
            self.assertIn("`█░░░░░░░░░` **0.22%**", row)
            self.assertIn("**51 / 23,249**", row)
        for lang, pending in (("zh", "待核验"), ("en", "Pending")):
            self.assertEqual(sync_registry.normverify_article_progress({}, lang), f"**{pending}**")
            self.assertEqual(sync_registry.normverify_article_progress(
                {"normverify_article_coverage": {"covered": 0, "total": 100}}, lang),
                "`░░░░░░░░░░` **0.00%**")

    def test_live_repository_metrics_parse_cleanly(self) -> None:
        metrics = sync_registry.collect_live_metrics(ROOT)
        self.assertGreaterEqual(metrics["corpora_count"], 70)
        self.assertGreaterEqual(metrics["distinct_national_laws"], 15)
        self.assertGreaterEqual(metrics["distinct_total_statutes"], 90)
        self.assertEqual(metrics["deep_departments_count"], 8)
        self.assertGreaterEqual(metrics["numbered_articles"], 3500)
        self.assertGreaterEqual(metrics["audited_theorems"], 5000)
        self.assertEqual(sync_registry.render_progress_bar(1.0), "██████████")
        self.assertEqual(sync_registry.render_progress_bar(0.0), "░░░░░░░░░░")
        self.assertEqual(sync_registry.render_progress_bar(0.03), "█░░░░░░░░░")
        zh_block = sync_registry.render_readme_summary_zh(metrics)
        en_block = sync_registry.render_readme_summary_en(metrics)
        zh_portal = sync_registry.render_portal_progress_html(metrics, lang="zh")
        en_portal = sync_registry.render_portal_progress_html(metrics, lang="en")
        self.assertIsNotNone(metrics["national_skeleton"])
        self.assertIsNotNone(metrics["national_norms"])
        self.assertGreaterEqual(metrics["national_audited_theorems"], 2000)
        self.assertGreater(metrics["national_norm_audited_theorems"], 0)
        self.assertLess(metrics["national_norm_audited_theorems"], metrics["national_audited_theorems"])

        # Public README and portal ledgers use plain language for general readers (zero internal jargon).
        self.assertIn("全国 300 部法律基础形式化", zh_block)
        self.assertIn("专题深度建模（Lean 4）", zh_block)
        self.assertIn("逐条机器对齐核验", zh_block)
        self.assertIn("疑似漏洞发现与人工复核", zh_block)
        self.assertIn("至少一个专题", zh_block)
        self.assertIn("详细进度仪表盘", zh_portal)
        self.assertIn("疑似漏洞复核中心", zh_portal)
        self.assertIn("300 National Laws: Baseline Formalization", en_block)
        self.assertIn("Topic-Level Modeling (Lean 4)", en_block)
        self.assertIn("Article-Level Machine Verification", en_block)
        self.assertIn("Defect Discovery & Human Legal Review", en_block)
        self.assertIn("at least one topic", en_block)
        self.assertIn("Progress Dashboard", en_portal)
        self.assertIn("Defect Review Center", en_portal)

        for zh_pub in (zh_block, zh_portal):
            for jargon in ("语料", "模块", "核心定理", "公开定理", "结构定理", "路径定理", "定理", "sorry", "Hohfeldian", "Layer-1", "Layer-2", "NormVerify", "每次合并自动同步", "结构化投影", "Z3 数值全扫"):
                self.assertNotIn(jargon, zh_pub)
        for en_pub in (en_block, en_portal):
            en_lower = en_pub.lower()
            for jargon in ("corpus", "module", "theorem", "sorry", "hohfeldian", "layer-1", "layer-2", "normverify", "auto-synced on merge", "structured projections"):
                self.assertNotIn(jargon, en_lower)

        self.assertIsNotNone(metrics["national_z3"])
        self.assertEqual(metrics["z3_lean_topics"], 10)
        self.assertEqual(metrics["z3_lean_theorems"], 38)
        self.assertIsNotNone(metrics["admin_regs"])
        self.assertIsNotNone(metrics["defect_ledger"])
        dl_summary = metrics["defect_ledger"]["summary"]
        self.assertIn(f"已人工复核确认 **{dl_summary['confirmed_total']} 项**", zh_block)
        self.assertIn(f"机器筛出待复核 **{dl_summary['candidate_to_review_total']} 项**", zh_block)
        self.assertIn(f"已人工复核确认 {dl_summary['confirmed_total']} 项", zh_portal)
        self.assertIn(f"**{dl_summary['confirmed_total']}** confirmed by legal review", en_block)
        self.assertIn(f"{dl_summary['candidate_to_review_total']} machine-screened", en_portal)

        norms_str = f"{metrics['national_norms']['totals']['norms_compiled']:,}"
        self.assertIn(norms_str, zh_portal)
        self.assertIn(norms_str, en_portal)
        coverage = metrics["semantic_coverage"]
        unique = {record["law_id"] for record in coverage["records"]}
        self.assertEqual(len(unique), sum(coverage["by_department"].values()))
        self.assertEqual(coverage["total"], 300)
        self.assertGreaterEqual(len(unique), 57)
        for text in (zh_block, en_block, zh_portal, en_portal):
            self.assertIn(f"{len(unique)} / 300", text)
            self.assertIn(f"{len(unique) / 300:.1%}", text)
            self.assertNotIn(f"{metrics['numbered_articles']:,}", text)
            self.assertIn(f"{metrics['audited_theorems']:,}", text)
        for text in (zh_block, zh_portal):
            self.assertIn(f"{metrics['distinct_ji_count']} 件司法解释", text)
            self.assertIn(f"{metrics['distinct_admin_reg_count']} 部行政法规", text)
            self.assertIn(f"{metrics['distinct_dept_local_count']} 件部门规章与地方细则", text)
        for text in (en_block, en_portal):
            self.assertIn(f"{metrics['distinct_ji_count']} judicial interpretations", text)
            self.assertIn(f"{metrics['distinct_admin_reg_count']} administrative regulations", text)
            self.assertIn(f"{metrics['distinct_dept_local_count']} departmental and local rules", text)

    def test_optional_national_json_fallbacks(self) -> None:
        base = sync_registry.collect_live_metrics(ROOT)
        norm_thms_str = f"{base['national_norm_audited_theorems']:,}"

        no_skel = dict(base, national_skeleton=None)
        status_no_skel = sync_registry.render_status_table_zh(no_skel)
        self.assertIn(f"{norm_thms_str} 条定理", status_no_skel)

        no_z3 = dict(base, national_z3=None)
        self.assertNotIn("NationalZ3Discoveries", sync_registry.render_status_table_zh(no_z3))
        self.assertNotIn("NationalZ3Discoveries", sync_registry.render_status_table_en(no_z3))

        no_admin = dict(base, admin_regs=None)
        self.assertNotIn("国务院行政法规", sync_registry.render_readme_summary_zh(no_admin))
        self.assertNotIn("State Council administrative regulations", sync_registry.render_readme_summary_en(no_admin))

        no_ledger = dict(base, defect_ledger=None)
        self.assertNotIn("跨来源去重后的疑似问题复核总清单", sync_registry.render_status_table_zh(no_ledger))
        self.assertIn("已人工复核确认", sync_registry.render_readme_summary_zh(no_ledger))
        self.assertIn("confirmed by legal review", sync_registry.render_readme_summary_en(no_ledger))

        no_norms = dict(base, national_norms=None)
        zh_no_norms = sync_registry.render_readme_summary_zh(no_norms)
        en_no_norms = sync_registry.render_readme_summary_en(no_norms)
        self.assertIn("**100%**", zh_no_norms)
        self.assertIn("baseline formalization and health checks", en_no_norms)
        self.assertNotIn("条规则", sync_registry.render_portal_progress_html(no_norms, lang="zh"))


class SemanticsReachabilityGuardTests(unittest.TestCase):
    def test_semantics_departments_synced_with_law_departments(self) -> None:
        from law_departments import DEPARTMENT_NAMES

        self.assertEqual(
            set(sync_registry.SEMANTICS_DEPARTMENTS),
            set(DEPARTMENT_NAMES) | {"Shared"},
        )
        for required in ("Constitution", "Constitutional", "Ecology", "Shared"):
            self.assertIn(required, sync_registry.SEMANTICS_DEPARTMENTS)

    def test_live_repository_semantics_reachability_in_rendered_root(self) -> None:
        # Topic PRs cannot hand-edit CnLaw.lean (AGENTS.md Art. 3.1), so check
        # layout + discovery + rendered root reachability here; strict on-disk
        # sync is enforced by `--check-semantics-imports` and synthetic tests below.
        mods = sync_registry.validate_semantics_reachability(ROOT, check_on_disk=False)
        self.assertGreaterEqual(len(mods), 900)
        self.assertTrue(any(m.startswith("CnLaw.Semantics.Constitution.") for m in mods))
        self.assertTrue(any(m.startswith("CnLaw.Semantics.Constitutional.") for m in mods))
        self.assertTrue(any(m.startswith("CnLaw.Semantics.Ecology.") for m in mods))

    def test_unknown_department_and_stray_file_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            typo = root / "CnLaw/Semantics/Constituion/Typo.lean"
            typo.parent.mkdir(parents=True)
            typo.write_text("theorem t : True := True.intro\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unknown semantics department 'Constituion'"):
                sync_registry.validate_semantics_reachability(root)

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            stray = root / "CnLaw/Semantics/Orphan.lean"
            stray.parent.mkdir(parents=True)
            stray.write_text("theorem t : True := True.intro\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must reside under a SEMANTICS_DEPARTMENTS subdirectory"):
                sync_registry.validate_semantics_reachability(root)

    def test_disk_import_must_be_active(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            module = root / "CnLaw/Semantics/Shared/Probe.lean"
            module.parent.mkdir(parents=True)
            module.write_text("def probe : Nat := 1\n", encoding="utf-8")
            entry = root / "CnLaw.lean"
            name = "CnLaw.Semantics.Shared.Probe"
            for text in (
                "import CnLaw.Semantics.Shared.Pr/- split -/obe\n",
                f"/- /- nested -/\nimport {name}\n-/\n",
                f'def note := "\nimport {name}\n"\n',
                f'def note := r#"open "more\nimport {name}\n"#\n',
            ):
                with self.subTest(text=text):
                    entry.write_text(text, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "Probe"):
                        sync_registry.validate_semantics_reachability(root, check_on_disk=True)
            for suffix in ("", " -- active", " /- active -/"):
                with self.subTest(suffix=suffix):
                    entry.write_text(f"import {name}{suffix}\n", encoding="utf-8")
                    self.assertEqual(
                        sync_registry.validate_semantics_reachability(root, check_on_disk=True), [name]
                    )

    def test_dropped_module_and_stale_on_disk_imports_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            good = root / "CnLaw/Semantics/Constitution/Demo.lean"
            good.parent.mkdir(parents=True)
            good.write_text("theorem demo_ok : True := True.intro\n", encoding="utf-8")
            advisory = root / "CnLaw/Semantics/Constitution/Advisory.lean"
            advisory.write_text("-- @norm-verify-advisory\ntheorem adv : True := True.intro\n", encoding="utf-8")
            (root / "CnLaw.lean").write_text("-- stale\n", encoding="utf-8")

            # Generation-level guard passes for valid layout and skips advisory files.
            self.assertEqual(
                sync_registry.validate_semantics_reachability(root),
                ["CnLaw.Semantics.Constitution.Demo"],
            )
            # Strict on-disk guard catches stale CnLaw.lean before sync.
            with self.assertRaisesRegex(ValueError, "CnLaw.Semantics.Constitution.Demo"):
                sync_registry.validate_semantics_reachability(root, check_on_disk=True)

            # Once synced, strict on-disk guard passes.
            self.assertEqual(sync_registry.run_sync(sync_imports=True, root=root), 0)
            self.assertEqual(
                sync_registry.validate_semantics_reachability(root, check_on_disk=True),
                ["CnLaw.Semantics.Constitution.Demo"],
            )

            # If discover_cnlaw_modules omits any non-advisory semantics module, guard fails closed.
            with patch.object(sync_registry, "discover_cnlaw_modules", return_value=[]):
                with self.assertRaisesRegex(ValueError, "omitted by discover_cnlaw_modules"):
                    sync_registry.validate_semantics_reachability(root)


if __name__ == "__main__":
    unittest.main()
