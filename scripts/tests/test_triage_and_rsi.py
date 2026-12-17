#!/usr/bin/env python3
"""Unit tests for CODEOWNERS anti-flood policy, triage workflow security, and RSI digest."""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import repo_rsi_digest as rsi  # noqa: E402


class CodeownersPolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.path = ROOT / ".github" / "CODEOWNERS"
        self.raw = self.path.read_bytes()
        self.text = self.raw.decode("utf-8")
        self.rules: list[tuple[str, list[str]]] = []
        for line in self.text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            parts = stripped.split()
            self.rules.append((parts[0], parts[1:]))

    def test_utf8_no_bom_and_lf(self) -> None:
        self.assertFalse(self.raw.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r\n", self.raw)

    def test_no_global_wildcard_and_community_lead_anti_flood(self) -> None:
        patterns = [pattern for pattern, _ in self.rules]
        self.assertNotIn("*", patterns)
        wechat_images = {
            "/site/assets/wechat-group-qr.png",
            "/site/wechat/uplocal/qrcode.png",
        }
        expected_crazywoola_routes = {
            "/AGENTS.md",
            "/GOVERNANCE.md",
            "/LICENSE",
            "/docs/decisions.md",
            "/docs/ROADMAP.md",
            "/docs/en/ROADMAP.md",
            "/.github/",
            "/.github/workflows/",
            "/.github/actions/",
            "/.agents/skills/",
            *wechat_images,
        }
        self.assertEqual(
            {p for p, owners in self.rules if "@crazywoola" in owners},
            expected_crazywoola_routes,
        )
        rules = dict(self.rules)
        for image in wechat_images:
            self.assertGreater(patterns.index(image), patterns.index("/site/"))
            self.assertEqual(set(rules[image]), set(rules["/site/"]) | {"@crazywoola"})
        expected_actions_owners = set(rules["/.github/"]) | {"@Acfufu", "@laazy"}
        for route in ("/.github/workflows/", "/.github/actions/"):
            self.assertGreater(patterns.index(route), patterns.index("/.github/"))
            self.assertEqual(
                set(rules[route]),
                expected_actions_owners,
                f"{route} must keep /.github/ governance reviewers plus co-technical leads only",
            )

    def test_owner_yinkaiyu_only_on_governance_paths(self) -> None:
        expected = {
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
        actual = {pattern for pattern, owners in self.rules if "@YinkaiYu" in owners}
        self.assertEqual(actual, expected)

    def test_taohuang_only_on_six_governance_paths(self) -> None:
        expected = {
            "/AGENTS.md",
            "/GOVERNANCE.md",
            "/LICENSE",
            "/docs/decisions.md",
            "/docs/ROADMAP.md",
            "/docs/en/ROADMAP.md",
        }
        actual = {
            pattern for pattern, owners in self.rules if "@taohuang1998th-droid" in owners
        }
        self.assertEqual(actual, expected)

    def test_alexfanzong_opted_out_of_taxation_override(self) -> None:
        patterns = [pattern for pattern, _ in self.rules]
        rule_map = dict(self.rules)
        self.assertEqual(
            {pattern for pattern, owners in self.rules if "@alexfanzong" in owners},
            {"/CnLaw/Semantics/Economic/", "/docs/"},
        )
        self.assertGreater(
            patterns.index("/CnLaw/Semantics/Economic/Taxation/"),
            patterns.index("/CnLaw/Semantics/Economic/"),
            "Taxation route must follow Economic so opt-out overrides parent rule",
        )
        self.assertNotIn("@alexfanzong", rule_map["/CnLaw/Semantics/Economic/Taxation/"])

    def test_only_mapping_subtrees_clear_documentation_owners(self) -> None:
        docs = [(p, owners) for p, owners in self.rules if p.startswith("/docs/")]
        general = dict(docs)["/docs/"]
        self.assertTrue(general)
        self.assertEqual(
            [p for p, owners in docs if not owners],
            ["/docs/mapping/", "/docs/en/mapping/"],
        )
        for folder in ("mapping", "en/mapping", "review", "research", "topics", "en/topics"):
            path = f"/docs/{folder}/example/page.md"
            with self.subTest(path=path):
                owners = next(o for p, o in reversed(docs) if p.endswith("/") and path.startswith(p))
                self.assertEqual(owners, [] if folder.endswith("mapping") else general)

    def test_constitutional_docs_override_general_docs_rule(self) -> None:
        patterns = [pattern for pattern, _ in self.rules]
        docs_idx = patterns.index("/docs/")
        for protected in ("/docs/decisions.md", "/docs/ROADMAP.md", "/docs/en/ROADMAP.md"):
            self.assertGreater(
                patterns.index(protected),
                docs_idx,
                f"{protected} must appear after /docs/ so GitHub last-match-wins applies",
            )

    def test_all_eight_departments_routed_without_owner(self) -> None:
        required_depts = (
            "/CnLaw/Semantics/Constitutional/",
            "/CnLaw/Semantics/CivilCommercial/",
            "/CnLaw/Semantics/Administrative/",
            "/CnLaw/Semantics/Economic/",
            "/CnLaw/Semantics/Social/",
            "/CnLaw/Semantics/Ecology/",
            "/CnLaw/Semantics/Criminal/",
            "/CnLaw/Semantics/Procedural/",
        )
        rule_map = dict(self.rules)
        for dept in required_depts:
            self.assertIn(dept, rule_map, f"Missing CODEOWNERS entry for {dept}")
            self.assertTrue(rule_map[dept], f"Empty owners list for {dept}")
            self.assertNotIn("@YinkaiYu", rule_map[dept])


class TriageWorkflowSecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.path = ROOT / ".github" / "workflows" / "triage-and-label.yml"
        self.raw = self.path.read_bytes()
        self.text = self.raw.decode("utf-8")

    def test_utf8_no_bom_and_lf(self) -> None:
        self.assertFalse(self.raw.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r\n", self.raw)

    def test_only_archive_job_uses_project_token(self) -> None:
        triage, marker, archive = self.text.partition("\n  archive-done:\n")
        self.assertTrue(marker)
        pattern = r"secrets\.([A-Za-z0-9_]+)"
        self.assertEqual(set(re.findall(pattern, triage)), {"GITHUB_TOKEN"})
        self.assertEqual(set(re.findall(pattern, archive)), {"PROJECT_ARCHIVE_TOKEN"})

    def test_fork_safety_guards_present(self) -> None:
        self.assertIn("ref: main", self.text)
        self.assertIn("persist-credentials: false", self.text)
        self.assertNotIn("pull_request_target:", self.text)
        self.assertIn("workflow_run:", self.text)
        self.assertIn("schedule:", self.text)
        self.assertNotIn("pull_request.head", self.text)
        self.assertNotIn("github.event.issue.title", self.text)
        self.assertNotIn("github.event.issue.body", self.text)
        self.assertNotIn("github.event.pull_request.title", self.text)
        self.assertNotIn("github.event.pull_request.body", self.text)
        self.assertIn("contents: read", self.text)
        self.assertIn("issues: write", self.text)
        self.assertIn("pull-requests: write", self.text)
        self.assertNotIn("contents: write", self.text)


class IssueAndPrTriageLogicTests(unittest.TestCase):
    def test_issue_form_department_dropdown_all_eight_departments(self) -> None:
        cases = [
            ("宪法与宪法相关法（Constitutional）", "dept:constitutional"),
            ("民法商法（Civil & Commercial）", "dept:civil-commercial"),
            ("行政法（Administrative）", "dept:administrative"),
            ("经济法（Economic）", "dept:economic"),
            ("社会法（Social）", "dept:social"),
            ("生态环境法（Ecological）", "dept:ecological"),
            ("刑法（Criminal）", "dept:criminal"),
            ("诉讼与非诉讼程序法（Procedural）", "dept:procedural"),
        ]
        for option, expected_dept in cases:
            body = (
                "### 所属法律部门 / Legal Department\n\n"
                f"{option}\n\n"
                "### 涉及的官方成文法条文与版本 / Official Statutory Text & Edition\n\n"
                "测试条文\n"
            )
            added = rsi.classify_issue("[漏洞线索] 示例", body, ["defect-lead"])
            self.assertIn(expected_dept, added, f"Failed mapping for {option}")
            self.assertIn(rsi.TRACK_CROSS, added)
            self.assertIn(rsi.LABEL_LEGAL_REVIEW, added)

    def test_issue_legal_review_infers_dept_from_path_without_false_positive(self) -> None:
        body = (
            "### 涉及的文件路径、发现编号或定理名 / Target File, Finding ID, or Theorem\n\n"
            "CnLaw/Semantics/Economic/Taxation/Basic.lean\n\n"
            "### 详细法学说明与权威依据 / Doctrinal Analysis & Authoritative Sources\n\n"
            "相关行政法规已有规定。\n"
        )
        added = rsi.classify_issue("[法学复核] 税法条款核对", body, ["legal-review"])
        self.assertIn("dept:economic", added)
        self.assertNotIn("dept:administrative", added)
        self.assertIn(rsi.TRACK_LEGAL, added)
        self.assertIn(rsi.LABEL_LEGAL_REVIEW, added)

    def test_live_issue_template_headings_and_dropdowns_match_triage(self) -> None:
        legal_tpl = (ROOT / ".github/ISSUE_TEMPLATE/legal_review.yml").read_text(encoding="utf-8")
        labels = re.findall(r'^\s*label:\s*"([^"]+)"', legal_tpl, flags=re.MULTILINE)
        self.assertGreaterEqual(len(labels), 3)
        target_heading = labels[0]
        analysis_heading = labels[2]
        body = (
            f"### {target_heading}\n\n"
            "《公司法》第252条\n\n"
            f"### {analysis_heading}\n\n"
            "另参《行政处罚法》相关条款。\n"
        )
        added = rsi.classify_issue("[法学复核] 公司法条款核对", body, ["legal-review"])
        self.assertIn("dept:civil-commercial", added)
        self.assertNotIn("dept:administrative", added)
        self.assertIn(rsi.TRACK_LEGAL, added)
        self.assertIn(rsi.LABEL_LEGAL_REVIEW, added)

        statute_tpl = (ROOT / ".github/ISSUE_TEMPLATE/statute_track.yml").read_text(encoding="utf-8")
        cross_opts = [
            m.group(1)
            for m in re.finditer(r'^\s*-\s*"([^"]*(?:跨省市|Cross-Province)[^"]*)"', statute_tpl, flags=re.MULTILINE)
        ]
        self.assertTrue(cross_opts, "Expected cross-province dropdown option in statute_track.yml")
        for opt in cross_opts:
            self.assertTrue(rsi._is_cross_dept_dropdown(opt), f"Not recognized as cross-dept: {opt}")

    def test_review_targets_route_full_and_short_titles_by_index_department(self) -> None:
        index = ROOT / "reports/national_300_skeleton_index.json"
        statutes = json.loads(index.read_text(encoding="utf-8"))["statutes"]
        departments = {
            "宪法": "dept:constitutional",
            "宪法相关法": "dept:constitutional",
            "民法商法": "dept:civil-commercial",
            "行政法": "dept:administrative",
            "经济法": "dept:economic",
            "社会法": "dept:social",
            "生态环境法": "dept:ecological",
            "刑法": "dept:criminal",
            "诉讼与非诉讼程序法": "dept:procedural",
        }
        self.assertEqual({law["department"] for law in statutes}, set(departments))
        heading = "### 涉及的文件路径、发现编号或定理名 / Target File, Finding ID, or Theorem\n\n"
        for law in statutes:
            expected = departments[law["department"]]
            for field in ("title_zh", "short_title"):
                target = f"《{law[field]}》"
                with self.subTest(target=target, field=field):
                    added = rsi.classify_issue("[法学复核] 示例", heading + target, ["legal-review"])
                    self.assertEqual(added, [expected, rsi.LABEL_LEGAL_REVIEW, rsi.TRACK_LEGAL])

    def test_statute_names_do_not_hide_other_references(self) -> None:
        self.assertEqual(rsi.infer_department_from_text("社会保险法第十条"), ["dept:social"])
        self.assertEqual(rsi.infer_department_from_text("《军人保险法》与《社会保险法》"), ["dept:social"])
        for text in ("《社会保险法》与《保险法》", "《社会保险法》与合同编"):
            with self.subTest(text=text):
                self.assertEqual(rsi.infer_department_from_text(text), ["dept:civil-commercial", "dept:social"])
                added = rsi.classify_issue("[法学复核] 示例", text, ["legal-review"])
                self.assertFalse(any(label.startswith("dept:") for label in added))
        self.assertEqual(rsi.infer_department_from_text("减刑法定条件"), [])

    def test_indexed_title_yields_to_path_dropdown_and_manual_department(self) -> None:
        target = "《社会保险法》 CnLaw/Semantics/Economic/Taxation/Basic.lean"
        self.assertEqual(rsi.infer_department_from_text(target), ["dept:economic"])
        body = "### 所属法律部门 / Legal Department\n\n刑法（Criminal）\n\n### 涉及的官方成文法\n\n《社会保险法》"
        added = rsi.classify_issue("[漏洞线索] 示例", body, ["defect-lead"])
        self.assertEqual([label for label in added if label.startswith("dept:")], ["dept:criminal"])
        added = rsi.classify_issue("[法学复核] 示例", "《社会保险法》", ["legal-review", "dept:economic"])
        self.assertFalse(any(label.startswith("dept:") for label in added))

    def test_issue_architecture_routes_to_lean_engineering(self) -> None:
        added = rsi.classify_issue("[技术故障] lake build timeout", "### 受影响子系统\n\nCI", ["bug", "architecture"])
        self.assertEqual(added, [rsi.TRACK_LEAN])

    def test_issue_non_destructive_respects_manual_labels(self) -> None:
        body = "### 所属法律部门 / Legal Department\n\n刑法（Criminal）\n"
        added = rsi.classify_issue(
            "[漏洞线索] 刑民交叉",
            body,
            ["defect-lead", "dept:civil-commercial", rsi.TRACK_LEGAL, rsi.LABEL_LEGAL_REVIEW],
        )
        self.assertEqual(added, [])

    def test_issue_cross_department_skips_single_dept_fallback(self) -> None:
        body = (
            "### 所属法律部门 / Legal Department\n\n"
            "跨部门 / 多法冲突（Cross-Department）\n\n"
            "### 涉及的官方成文法条文与版本 / Official Statutory Text & Edition\n\n"
            "《中华人民共和国刑法》与行政规范交叉情形。\n"
        )
        added = rsi.classify_issue("[漏洞线索] 跨部门衔接", body, ["defect-lead"])
        self.assertFalse(any(lbl.startswith("dept:") for lbl in added))
        self.assertIn(rsi.TRACK_CROSS, added)
        self.assertIn(rsi.LABEL_LEGAL_REVIEW, added)

    def test_issue_wechat_qr_ignored(self) -> None:
        added = rsi.classify_issue("社区微信群二维码失效，请更新", "二维码已失效", [])
        self.assertEqual(added, [])

    def test_pr_constitution_semantics_path(self) -> None:
        for path in (
            "CnLaw/Semantics/Constitution/StateInstitutions/InstitutionalPowers.lean",
            "CnLaw/Semantics/Constitutional/Organization/Authority.lean",
        ):
            with self.subTest(path=path):
                self.assertEqual(rsi.classify_pr([path], []), ["dept:constitutional", rsi.TRACK_CROSS])

    def test_pr_constitution_generated_path(self) -> None:
        for path in (
            "CnLaw/Generated/Constitution/NormVerify.lean",
            "CnLaw/Generated/Constitutional/NormVerify.lean",
        ):
            with self.subTest(path=path):
                self.assertEqual(rsi.classify_pr([path], []), ["dept:constitutional", rsi.TRACK_LEAN])

    def test_pr_classification_departments_tracks_and_escalations(self) -> None:
        # Pure economic semantics PR
        added_econ = rsi.classify_pr(
            [
                "CnLaw/Semantics/Economic/Taxation/Basic.lean",
                "docs/mapping/economic/taxation.md",
                "docs/findings-for-public.md",
            ],
            [],
        )
        self.assertEqual(added_econ, ["dept:economic", rsi.TRACK_CROSS])
        self.assertNotIn(rsi.LABEL_LEGAL_REVIEW, added_econ)

        # Backfilling existing evidence still needs cross-disciplinary review.
        self.assertEqual(rsi.classify_pr(["data/semantic_coverage/duties.json"], []), [rsi.TRACK_CROSS])

        # Pure kernel/tooling PR
        added_eng = rsi.classify_pr(
            ["CnLaw/Kernel/TimePeriod.lean", "scripts/repo_rsi_digest.py"],
            [],
        )
        self.assertEqual(added_eng, [rsi.TRACK_LEAN])

        # High-signal finding PR triggers needs-legal-review
        added_finding = rsi.classify_pr(
            ["CnLaw/Findings/CriminalCliff.lean", "docs/amendment-proposals.md"],
            [],
        )
        self.assertIn(rsi.TRACK_CROSS, added_finding)
        self.assertIn(rsi.LABEL_LEGAL_REVIEW, added_finding)

        # Pure doctrinal report review PR
        added_report = rsi.classify_pr(
            ["reports/national_300_semantic_audit/04_administrative.md"],
            [],
        )
        self.assertEqual(
            added_report,
            ["dept:administrative", rsi.LABEL_LEGAL_REVIEW, rsi.TRACK_LEGAL],
        )

        # Constitutional edit triggers needs-owner-decision — standalone dot-directory regression tests
        self.assertEqual(
            rsi.classify_pr([".github/CODEOWNERS"], []),
            [rsi.LABEL_OWNER_DECISION, rsi.TRACK_LEAN],
        )
        self.assertEqual(
            rsi.classify_pr(["./.github/workflows/triage-and-label.yml"], []),
            [rsi.TRACK_LEAN],
        )
        added_const = rsi.classify_pr([".github/CODEOWNERS", "AGENTS.md"], [])
        self.assertIn(rsi.LABEL_OWNER_DECISION, added_const)

        # Shared / cross-department does not assign single dept; bot PRs skipped
        self.assertEqual(rsi.classify_pr(["CnLaw/Semantics/Shared/Money.lean"], []), [rsi.TRACK_LEAN])
        self.assertEqual(rsi.classify_pr(["README.md"], [], head_ref="bot/sync-status"), [])

        # Repo-wide sweep touching >3 departments avoids noisy 8-dept flooding
        wide_added = rsi.classify_pr(
            [
                "CnLaw/Semantics/Constitutional/A.lean",
                "CnLaw/Semantics/CivilCommercial/B.lean",
                "CnLaw/Semantics/Administrative/C.lean",
                "CnLaw/Semantics/Economic/D.lean",
            ],
            [],
        )
        self.assertEqual(wide_added, [rsi.TRACK_CROSS])


class RSIComparisonTests(unittest.TestCase):
    def setUp(self):
        self.previous = {
            "generated_at": "2026-12-12T08:00:00+08:00",
            "open_prs": [{"number": 8, "draft": False, "labels": []},
                         {"number": 4, "draft": True, "labels": []},
                         {"number": 3, "draft": False, "labels": []}],
            "open_issues": [{"number": 11, "labels": ["needs-owner-decision"]},
                            {"number": 1, "labels": ["legal-review"]}],
        }
        self.current = {
            "generated_at": "2026-12-12T01:00:00Z",
            "open_prs": [{"number": 8, "draft": True, "labels": []}, {"number": 4, "draft": False, "labels": []},
                         {"number": 3, "draft": False, "mergeable": "CONFLICTING", "labels": ["needs-owner-decision"]}],
            "open_issues": [{"number": 11, "labels": [{"name": "needs-legal-review"}]},
                            {"number": 1, "labels": ["legal-review", "needs-legal-review"]}],
        }

    def test_cli_compares_membership_including_draft_and_label_changes(self):
        with TemporaryDirectory() as tmp:
            raw, md, first, second = [Path(tmp) / name for name in ("raw.json", "digest.md", "a.json", "b.json")]
            args = ["--input-json", str(raw), "--output", str(md)]
            raw.write_text(json.dumps(self.previous), encoding="utf-8")
            rsi.main(args + ["--json-out", str(first)])
            raw.write_text(json.dumps(self.current), encoding="utf-8")
            rsi.main(args + ["--hours", "168", "--baseline", str(first), "--json-out", str(second)])
            changes = json.loads(second.read_text(encoding="utf-8"))["queue_changes"]
            self.assertEqual(changes["generated_at"], "2026-12-12T00:00:00Z")
            self.assertEqual(changes["queues"], {
                "ready_prs": {"entered": [4], "both": [3], "left": [8]},
                "owner_decisions": {"entered": [3], "both": [], "left": [11]},
                "legal_review": {"entered": [11], "both": [1], "left": []},
            })
            report = md.read_text(encoding="utf-8")
            self.assertIn("Merge windows differ (24h vs 168h)", report)
            self.assertIn("does not prove resolution", report)
            self.assertIn(f"[#8](https://github.com/{rsi.DEFAULT_REPO}/pull/8)", report)
            with patch("sys.stderr"), self.assertRaises(SystemExit):
                rsi.main(["--input-json", str(second), "--baseline", str(first)])

    def test_first_json_export_validates_offline_and_live_before_recording_ready(self):
        bad = {"number": 1, "isDraft": True, "labels": []}
        with TemporaryDirectory() as tmp, patch("sys.stderr"):
            raw, md, first = [Path(tmp) / name for name in ("raw.json", "digest.md", "first.json")]
            raw.write_text(json.dumps(dict(self.previous, open_prs=[bad], open_issues=[])), encoding="utf-8")
            args = ["--input-json", str(raw), "--output", str(md)]
            with self.assertRaises(SystemExit):
                rsi.main(args + ["--json-out", str(first)])
            with patch.object(rsi, "_resolve_github_token", return_value="token"), patch.object(
                rsi, "_gh_paginate", side_effect=[[bad], []]
            ), self.assertRaises(SystemExit):
                rsi.main(["--json-out", str(first)])
            self.assertFalse(first.exists())
            self.assertFalse(md.exists())
            self.assertEqual(rsi.main(args), 0)  # Legacy display-only snapshots still work.

    def test_comparison_refuses_bad_raw_items_and_preserves_baseline(self):
        with TemporaryDirectory() as tmp, patch("sys.stderr"):
            raw, baseline, out = [Path(tmp) / name for name in ("raw.json", "old.json", "new.md")]
            original = json.dumps(vars(rsi.compute_rsi_metrics(self.previous)))
            baseline.write_text(original, encoding="utf-8")
            args = ["--input-json", str(raw), "--baseline", str(baseline)]
            pr = {"number": 9, "draft": False, "labels": []}
            for override in ({"open_prs": [dict(pr, number=True)]}, {"open_prs": [pr, pr]},
                             {"open_prs": [dict(pr, number=11)]}, {"open_prs": [dict(pr, draft="false")]},
                             {"open_prs": [{"number": 9, "labels": [], "isDraft": True}]},
                             {"open_issues": [{"number": 1}]}, {"open_issues": [{"number": 1, "labels": [{}]}]}):
                raw.write_text(json.dumps(self.current | override), encoding="utf-8")
                with self.subTest(override=override), self.assertRaises(SystemExit):
                    rsi.main(args + ["--output", str(out)])
                self.assertFalse(out.exists())
            raw.write_text(json.dumps(self.current), encoding="utf-8")
            for flag in ("--output", "--json-out"):
                with self.subTest(flag=flag), self.assertRaises(SystemExit):
                    rsi.main(args + [flag, str(baseline)])
                self.assertEqual(baseline.read_text(encoding="utf-8"), original)

    def test_live_comparison_checks_fields_before_normalization(self):
        with patch.object(rsi, "_gh_paginate", side_effect=[[{"number": 9, "draft": False}], []]):
            with self.assertRaisesRegex(ValueError, "labels"):
                rsi.fetch_live_snapshot(rsi.DEFAULT_REPO, "token", validate_queues=True)

    def test_legacy_digest_omits_unavailable_ready_ids(self):
        previous = vars(rsi.compute_rsi_metrics(self.previous))
        del previous["review_queue"]
        current = rsi.compute_rsi_metrics(self.current)
        current.queue_changes = rsi.compare_queues(current, previous)
        self.assertEqual(set(current.queue_changes["queues"]), {"owner_decisions", "legal_review"})
        self.assertIn("Ready PR comparison unavailable", rsi.render_rsi_markdown(current))

    def test_reject_unrelated_future_or_incomplete_baselines(self):
        previous = vars(rsi.compute_rsi_metrics(self.previous))
        current = rsi.compute_rsi_metrics(self.current)
        for override in ({"repo": "other/repo"}, {"generated_at": current.generated_at},
                         {"generated_at": "2026-12-14T00:00:00Z"}, {"generated_at": "invalid"},
                         {"review_queue": {}}, {"owner_decision_items": [{"number": True}]},
                         {"legal_review_items": None}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                rsi.compare_queues(current, previous | override)


class RSIDigestTests(unittest.TestCase):
    @staticmethod
    def _graphql_page(nodes, cursor=None):
        return {
            "data": {"repository": {"pullRequests": {
                "nodes": nodes,
                "pageInfo": {"hasNextPage": cursor is not None, "endCursor": cursor},
            }}},
        }, {}

    def test_live_mergeability_paginated(self) -> None:
        prs = [{"number": n, "head": {"sha": f"sha-{n}"}, "labels": ["track:lean"]}
               for n in range(1, 12)]
        prs[-1].pop("head")
        nodes = [{"number": n, "headRefOid": f"sha-{n}", "mergeable": "CONFLICTING"}
                 for n in range(1, 6)]
        nodes += [
            {"number": 6, "headRefOid": "sha-6", "mergeable": "MERGEABLE"},
            {"number": 7, "headRefOid": "sha-7", "mergeable": "UNKNOWN"},
            {"number": 9, "headRefOid": "changed", "mergeable": "CONFLICTING"},
            {"number": 10, "headRefOid": "sha-10"},
            {"number": 11, "headRefOid": "sha-11", "mergeable": "CONFLICTING"},
            {"number": 99, "headRefOid": "sha-99", "mergeable": "CONFLICTING"},
        ]
        with patch.object(rsi, "_gh_request", side_effect=[
            (prs, {}), ([], {}), ([], {}),
            self._graphql_page(nodes[:3], "page-2"),
            self._graphql_page(nodes[3:]),
        ]) as request:
            snapshot = rsi.fetch_live_snapshot(rsi.DEFAULT_REPO, "test-token", max_pr_file_fetches=0)
        self.assertEqual(request.call_count, 5)
        for call, cursor in zip(request.call_args_list[3:], (None, "page-2")):
            method, url, token, payload = call.args
            self.assertEqual((method, url, token), ("POST", f"{rsi.API_BASE}/graphql", "test-token"))
            self.assertEqual(payload["variables"], {
                "owner": "lean-cn-law", "name": "lean-cn-law", "cursor": cursor,
            })
            self.assertIn("first:40", payload["query"])
            self.assertIn("number headRefOid mergeable", payload["query"])
        self.assertEqual([pr["mergeable"] for pr in snapshot["open_prs"]],
                         ["CONFLICTING"] * 5 + ["MERGEABLE"] + ["UNKNOWN"] * 5)
        metrics = rsi.compute_rsi_metrics(snapshot)
        self.assertEqual(metrics.open_prs_total, 11)
        self.assertEqual(metrics.open_prs_conflicting, 5)
        self.assertEqual(metrics.open_prs_mergeability_unknown, 5)
        markdown = rsi.render_rsi_markdown(metrics)
        self.assertIn("Conflicting: 5, Mergeability unknown: 5", markdown)
        self.assertIn("5 open PRs report merge conflicts", markdown)

    def test_live_mergeability_partial_failure(self) -> None:
        prs = [{"number": n, "head": {"sha": f"sha-{n}"}} for n in (1, 2)]
        first = self._graphql_page(
            [{"number": 1, "headRefOid": "sha-1", "mergeable": "CONFLICTING"}], "next",
        )
        for failure in (
            RuntimeError("API unavailable"), ValueError("invalid JSON"), OSError("timeout"),
            ({"errors": [{"message": "denied"}], "data": None}, {}),
            ({"data": {"repository": None}}, {}),
            (None, {}),
        ):
            with self.subTest(failure=failure), patch.object(rsi, "_gh_request", side_effect=[
                (prs, {}), ([], {}), ([], {}), first, failure,
            ]) as request:
                snapshot = rsi.fetch_live_snapshot(rsi.DEFAULT_REPO, "test-token", max_pr_file_fetches=0)
                self.assertEqual(request.call_count, 5)
                metrics = rsi.compute_rsi_metrics(snapshot)
                self.assertEqual(metrics.open_prs_conflicting, 1)
                self.assertEqual(metrics.open_prs_mergeability_unknown, 1)

    def test_mergeability_unavailable_or_bad_cursor(self) -> None:
        with patch.object(rsi, "_gh_request") as request:
            self.assertEqual(rsi._fetch_open_pr_mergeability(rsi.DEFAULT_REPO, ""), {})
            request.assert_not_called()
        for response in (
            RuntimeError("denied"),
            ({"data": {"repository": {"pullRequests": {"nodes": []}}}}, {}),
            self._graphql_page([], ""),
        ):
            with self.subTest(response=response), patch.object(rsi, "_gh_request", side_effect=[response]) as request:
                self.assertEqual(rsi._fetch_open_pr_mergeability(rsi.DEFAULT_REPO, "test-token"), {})
                self.assertEqual(request.call_count, 1)
        repeated = self._graphql_page([], "same")
        with patch.object(rsi, "_gh_request", side_effect=[repeated, repeated]) as request:
            self.assertEqual(rsi._fetch_open_pr_mergeability(rsi.DEFAULT_REPO, "test-token"), {})
            self.assertEqual(request.call_count, 2)

    def test_offline_mergeability_and_conflict_threshold(self) -> None:
        values = [False, "false", "CONFLICTING", "conflicting",
                  True, "true", "MERGEABLE", "mergeable", None, "UNKNOWN", "invalid"]
        prs = [{"mergeable": value, "labels": ["track:lean"]} for value in values]
        prs.append({"labels": ["track:lean"]})
        for count in (4, 5):
            with self.subTest(count=count):
                metrics = rsi.compute_rsi_metrics({"open_prs": prs})
                self.assertEqual(metrics.open_prs_conflicting, count)
                self.assertEqual(metrics.open_prs_mergeability_unknown, 4)
                self.assertEqual(any("report merge conflicts" in rec for rec in metrics.recommendations), count >= 5)
                self.assertTrue(any("conflict count is incomplete" in rec for rec in metrics.recommendations))
                self.assertNotIn("Repository flow looks healthy", rsi.render_rsi_markdown(metrics))
            prs.append({"mergeable": False, "labels": ["track:lean"]})


    def test_queue_precedence_and_stale_head(self):
        pr = {"mergeable": "MERGEABLE", "checks": "SUCCESS", "approval_seen": True}
        self.assertEqual(rsi.review_stage(pr), "Re-review updated head")
        pr["approved_head"] = True
        self.assertEqual(rsi.review_stage(pr), "Recheck before merge")
        for label, stage in [("legal-review", "Legal review"), ("needs-owner-decision", "Owner decision")]:
            self.assertEqual(rsi.review_stage(dict(pr, labels=[label])), stage)
        self.assertEqual(rsi.review_stage(dict(pr, mergeable=False)), "Conflict after approval")
        self.assertEqual(rsi.review_stage(dict(pr, draft=True)), "Draft")
        self.assertEqual(rsi.review_stage(dict(pr, changes_requested=True)), "Changes requested")

    def test_fourth_closed_page_and_cutoff(self):
        pages = [([{"updated_at": f"2026-01-0{day}T00:00:00Z"}],
                  {"link": f'<https://api.github.com/{day}>; rel="next"'}) for day in (5,4,3,2)]
        with patch.object(rsi, "_gh_request", side_effect=pages):
            rows = rsi._gh_paginate("start", "token", updated_since=datetime(2026,1,3,tzinfo=timezone.utc))
        self.assertEqual(len(rows), 4)

    def test_workflow_run_matches_head_without_checkout(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "event.json"
            path.write_text(json.dumps({"workflow_run": {"event": "pull_request", "head_sha": "a"}}))
            rows = [{"number": n, "draft": n == 3, "head": {"sha": sha}}
                    for n, sha in enumerate(["b", "a", "c", "a"])]
            with patch.object(rsi, "_gh_paginate", return_value=rows), patch.object(
                rsi, "run_triage_item", return_value=["demo"]
            ) as item:
                rsi.run_triage_event(path, "workflow_run", "o/r", "token", dry_run=True)
                item.assert_called_once_with("o/r", 1, "token", dry_run=True)

    def test_live_merged_window_before_file_budget(self):
        now = datetime(2026, 12, 12, 22, 35, 27, 900000, tzinfo=timezone.utc)
        cutoff = "2026-12-11T22:35:27Z"
        upper = "2026-12-12T22:35:27Z"
        rows = [
            {"number": n, "merged_at": stamp, "user": {"login": author}}
            for n, stamp, author in [
                (1725, "2026-12-12T22:35:28Z", "future"),
                (1723, "2026-12-12T22:35:29Z", "future"),
                (1720, "2026-12-12T22:35:30Z", "future"),
                (100, "2026-12-11T22:35:26Z", "old"),
                (101, None, "closed"),
                (1, upper, "upper"),
                *((n, cutoff, "lower") for n in range(2, 21)),
            ]
        ]
        with patch.object(rsi, "datetime", wraps=datetime) as clock, patch.object(
            rsi, "_gh_paginate", side_effect=[[], [], rows]
        ) as paginate, patch.object(rsi, "fetch_pr_files", return_value=["CnLaw.lean"]) as files:
            clock.now.return_value = now
            snapshot = rsi.fetch_live_snapshot(rsi.DEFAULT_REPO, "token", max_pr_file_fetches=0)
        self.assertEqual(paginate.call_args.kwargs["updated_since"],
                         datetime(2026, 12, 11, 22, 35, 27, tzinfo=timezone.utc))
        self.assertEqual(snapshot["generated_at"], upper)
        self.assertEqual([pr["number"] for pr in snapshot["merged_prs"]], list(range(1, 21)))
        self.assertEqual([call.args[1] for call in files.call_args_list], list(range(1, 21)))
        metrics = rsi.compute_rsi_metrics(snapshot)
        self.assertEqual(metrics.merged_prs_window, 20)
        self.assertEqual(metrics.merged_pr_authors, ["lower", "upper"])
        self.assertEqual(metrics.known_hotspot_hits, 20)

    def test_offline_merged_window_and_legacy_missing_time(self):
        now = datetime(2026, 12, 12, 22, 35, 27, 900000, tzinfo=timezone.utc)
        upper = "2026-12-12T22:35:27Z"
        snapshot = {"generated_at": upper, "merged_prs": [
            {"author": "before", "merged_at": "2026-12-11T22:35:26.999999Z", "files": ["CnLaw.lean"]},
            {"author": "lower", "merged_at": "2026-12-11T22:35:27Z", "files": ["README.md"]},
            {"author": "upper", "merged_at": upper, "files": ["README.md"]},
            {"author": "after", "merged_at": "2026-12-12T22:35:27.000001Z", "files": ["CnLaw.lean"]},
            {"author": "missing"},
            {"author": "null", "merged_at": None},
        ]}
        with patch.object(rsi, "datetime", wraps=datetime) as clock:
            clock.now.return_value = now
            for metrics in (rsi.compute_rsi_metrics(snapshot),
                            rsi.compute_rsi_metrics(snapshot, now=now),
                            rsi.compute_rsi_metrics({"merged_prs": snapshot["merged_prs"]})):
                self.assertEqual(metrics.generated_at, upper)
                self.assertEqual(metrics.merged_prs_window, 4)
                self.assertEqual(metrics.merged_pr_authors, ["lower", "missing", "null", "upper"])
                self.assertEqual(metrics.top_hotspots, [("README.md", 2, True)])
                self.assertEqual(metrics.known_hotspot_hits, 2)

    def test_compute_metrics_and_render_markdown(self) -> None:
        now = datetime(2026, 12, 13, 6, 0, 0, tzinfo=timezone.utc)
        snapshot = {
            "repo": "lean-cn-law/lean-cn-law",
            "generated_at": "2026-12-13T06:00:00Z",
            "open_prs": [
                {
                    "number": 101,
                    "title": "feat(economic): 个人所得税法第3条",
                    "draft": False,
                    "mergeable": "MERGEABLE",
                    "author": "alice",
                    "url": "https://github.com/lean-cn-law/lean-cn-law/pull/101",
                    "labels": [],
                    "files": [
                        "CnLaw/Semantics/Economic/Tax3.lean",
                        "CnLaw.lean",
                    ],
                },
                {
                    "number": 102,
                    "title": "chore(gov): update AGENTS.md rule",
                    "draft": False,
                    "mergeable": "CONFLICTING",
                    "author": "bob",
                    "url": "https://github.com/lean-cn-law/lean-cn-law/pull/102",
                    "labels": ["needs-owner-decision"],
                    "files": ["AGENTS.md", "CnLaw.lean"],
                },
                {
                    "number": 103,
                    "title": "wip: draft findings",
                    "draft": True,
                    "mergeable": "MERGEABLE",
                    "author": "carol",
                    "url": "https://github.com/lean-cn-law/lean-cn-law/pull/103",
                    "labels": ["needs-legal-review"],
                    "files": ["CnLaw/Findings/Test.lean", "docs/STATUS.md"],
                },
            ],
            "open_issues": [
                {
                    "number": 201,
                    "title": "[认领] 民法典第500条",
                    "author": "dave",
                    "url": "https://github.com/lean-cn-law/lean-cn-law/issues/201",
                    "labels": ["claim-legacy"],
                },
                {
                    "number": 202,
                    "title": "[法学复核] 行政处罚法追责期限",
                    "author": "erin",
                    "url": "https://github.com/lean-cn-law/lean-cn-law/issues/202",
                    "labels": ["legal-review", "needs-legal-review"],
                },
                {
                    "number": 203,
                    "title": "Governance decision on license",
                    "author": "frank",
                    "url": "https://github.com/lean-cn-law/lean-cn-law/issues/203",
                    "labels": ["needs-owner-decision"],
                },
            ],
            "merged_prs": [
                {
                    "number": 99,
                    "title": "feat: recent merge",
                    "merged_at": "2026-12-13T01:00:00Z",
                    "author": "grace",
                    "files": ["CnLaw.lean"],
                },
                {
                    "number": 80,
                    "title": "feat: old merge outside 24h",
                    "merged_at": "2026-12-10T01:00:00Z",
                    "author": "heidi",
                    "files": ["README.md"],
                },
            ],
        }

        metrics = rsi.compute_rsi_metrics(snapshot, now=now, window_hours=24)
        self.assertEqual(metrics.open_prs_total, 3)
        self.assertEqual(metrics.open_prs_ready, 2)
        self.assertEqual(metrics.open_prs_draft, 1)
        self.assertEqual(metrics.open_prs_unlabeled, 1)
        self.assertEqual(metrics.open_prs_conflicting, 1)
        self.assertEqual(metrics.merged_prs_window, 1)
        self.assertEqual(metrics.merged_pr_authors, ["grace"])
        self.assertEqual(metrics.single_article_issue_count, 1)
        self.assertEqual(metrics.single_article_pr_count, 1)
        self.assertEqual(metrics.known_hotspot_hits, 4)  # CnLaw.lean x3 + docs/STATUS.md x1
        self.assertEqual(metrics.top_hotspots[0], ("CnLaw.lean", 3, True))
        self.assertEqual(len(metrics.owner_decision_items), 2)
        self.assertEqual(len(metrics.legal_review_items), 2)

        md = rsi.render_rsi_markdown(metrics)
        self.assertIn("Maintainer & Lead Governance Digest", md)
        self.assertIn("PR #102", md)
        self.assertIn("Issue #203", md)
        self.assertIn("`CnLaw.lean`", md)
        self.assertIn("Global hotspot churn detected", md)

        # CLI end-to-end offline test
        with TemporaryDirectory() as tmp:
            in_path = Path(tmp) / "snap.json"
            out_md = Path(tmp) / "digest.md"
            out_json = Path(tmp) / "digest.json"
            in_path.write_text(json.dumps(snapshot), encoding="utf-8")
            rc = rsi.main(
                [
                    "--input-json",
                    str(in_path),
                    "--output",
                    str(out_md),
                    "--json-out",
                    str(out_json),
                    "--hours",
                    "24",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertIn("PR #102", out_md.read_text(encoding="utf-8"))
            parsed = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(parsed["merged_prs_window"], 1)
            self.assertEqual(parsed["open_prs_mergeability_unknown"], 0)

    def test_known_hotspots_and_high_impact_infra_scope(self) -> None:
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
            self.assertIn(rel, rsi.KNOWN_HOTSPOT_FILES)

        for path in (
            ".github/workflows/ci.yml",
            "./.github/workflows/ci.yml",
            "scripts/verify_all.py",
            "scripts/check_semantics_conformance.py",
            "scripts/verification/verify.py",
            "scripts/sync_registry.py",
            "./scripts/sync_registry.py",
            "CnLaw/Kernel/TemporalValidity.lean",
            r".\CnLaw\Kernel\Norm.lean",
            ".agents/skills/lean-cn-law-pr-review/SKILL.md",
        ):
            self.assertTrue(rsi.is_high_impact_infra_path(path), path)
            self.assertNotIn(path, rsi.CONSTITUTIONAL_PATHS)
            self.assertNotIn(rsi.LABEL_OWNER_DECISION, rsi.classify_pr([path], []))

        for path in (
            "CnLaw/Semantics/Social/Labor.lean",
            "scripts/contribution_brief.py",
            "docs/mapping/social/labor.md",
        ):
            self.assertFalse(rsi.is_high_impact_infra_path(path), path)


class RSIBacklogTriageTests(unittest.TestCase):
    def test_four_backlog_triage_buckets_boundaries_and_author_concentration(self) -> None:
        now = datetime(2026, 12, 16, 23, 0, 0, tzinfo=timezone.utc)
        snapshot = {
            "repo": "other/repo",
            "generated_at": "2026-12-16T23:00:00Z",
            "transition_windows": [
                {
                    "name": "semantics_conformance_transition",
                    "expires_on": "2026-12-20",
                    "excluded_negative_controls": [1856],
                    "grandfathered_prs": [101, 1856, 301],
                },
                {
                    "name": "far_future_transition",
                    "expires_on": "2026-12-28",
                    "grandfathered_prs": [302],
                },
                {
                    "name": "already_expired_transition",
                    "expires_on": "2026-12-15",
                    "grandfathered_prs": [303],
                },
            ],
            "open_prs": [
                # 101: Ready GREEN MERGEABLE stale CR + current-HEAD converged + in expiring transition -> Bucket 1 & 4
                {
                    "number": 101,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "checks": "SUCCESS",
                    "changes_requested": True,
                    "stale_changes_requested_only": True,
                    "has_current_head_objection": False,
                    "current_head_audit_converged": True,
                    "unresolved_review_threads": 0,
                    "review_threads_complete": True,
                    "head_revised_at": "2026-12-15T10:00:00Z",
                    "latest_changes_requested_at": "2026-12-14T10:00:00Z",
                    "labels": [],
                },
                # 102: Bucket 1 negative — has needs-legal-review escalation label
                {
                    "number": 102,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "checks": "SUCCESS",
                    "changes_requested": True,
                    "stale_changes_requested_only": True,
                    "has_current_head_objection": False,
                    "approved_head": True,
                    "unresolved_review_threads": 0,
                    "review_threads_complete": True,
                    "labels": ["needs-legal-review"],
                },
                # 103: Bucket 1 negative — Draft PR
                {
                    "number": 103,
                    "draft": True,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "checks": "SUCCESS",
                    "changes_requested": True,
                    "stale_changes_requested_only": True,
                    "has_current_head_objection": False,
                    "approved_head": True,
                    "unresolved_review_threads": 0,
                    "review_threads_complete": True,
                    "labels": [],
                },
                # 201: Bucket 2 positive — author committed after CR, waiting 12h00m01s (>12h)
                {
                    "number": 201,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "checks": "SUCCESS",
                    "changes_requested": True,
                    "stale_changes_requested_only": True,
                    "has_current_head_objection": False,
                    "head_revised_at": "2026-12-16T10:59:59Z",
                    "latest_changes_requested_at": "2026-12-16T09:00:00Z",
                    "labels": [],
                },
                # 202: Bucket 2 boundary negative — waiting exactly 12h00m00s (not >12h)
                {
                    "number": 202,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "checks": "SUCCESS",
                    "changes_requested": True,
                    "stale_changes_requested_only": True,
                    "has_current_head_objection": False,
                    "head_revised_at": "2026-12-16T11:00:00Z",
                    "latest_changes_requested_at": "2026-12-16T09:00:00Z",
                    "labels": [],
                },
                # 203: Bucket 2 negative — head_revised_at <= latest_changes_requested_at
                {
                    "number": 203,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "checks": "SUCCESS",
                    "changes_requested": True,
                    "stale_changes_requested_only": True,
                    "has_current_head_objection": False,
                    "head_revised_at": "2026-12-15T08:00:00Z",
                    "latest_changes_requested_at": "2026-12-15T09:00:00Z",
                    "labels": [],
                },
                # 204: Bucket 2 negative — missing head_revised_at (fail-closed)
                {
                    "number": 204,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "checks": "SUCCESS",
                    "changes_requested": True,
                    "stale_changes_requested_only": True,
                    "has_current_head_objection": False,
                    "latest_changes_requested_at": "2026-12-15T09:00:00Z",
                    "labels": [],
                },
                # 251: Bucket 3 positive — Ready cross-repo ACTION_REQUIRED (even with UNKNOWN mergeable)
                {
                    "number": 251,
                    "draft": False,
                    "author": "bob",
                    "is_cross_repository": True,
                    "mergeable": "UNKNOWN",
                    "checks": "RECHECK",
                    "checks_detail": "ACTION_REQUIRED",
                    "labels": [],
                },
                # 252: Bucket 3 positive — Ready cross-repo MERGEABLE with MISSING check runs
                {
                    "number": 252,
                    "draft": False,
                    "author": "bob",
                    "is_cross_repository": True,
                    "mergeable": "MERGEABLE",
                    "checks": "RECHECK",
                    "checks_detail": "MISSING",
                    "labels": [],
                },
                # 253: Bucket 3 negative — cross-repo CONFLICTING with MISSING checks (GitHub skips merge commit)
                {
                    "number": 253,
                    "draft": False,
                    "author": "bob",
                    "is_cross_repository": True,
                    "mergeable": "CONFLICTING",
                    "checks": "RECHECK",
                    "checks_detail": "MISSING",
                    "head_revised_at": "2026-12-15T22:59:59Z",  # >24h -> Bucket 4 only!
                    "labels": [],
                },
                # 254: Bucket 3 negative — same-repo PR with MISSING checks
                {
                    "number": 254,
                    "draft": False,
                    "author": "alice",
                    "is_cross_repository": False,
                    "mergeable": "MERGEABLE",
                    "checks": "RECHECK",
                    "checks_detail": "MISSING",
                    "labels": [],
                },
                # 255: Bucket 3 negative — is_cross_repository unknown (fail-closed)
                {
                    "number": 255,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "checks": "RECHECK",
                    "checks_detail": "ACTION_REQUIRED",
                    "labels": [],
                },
                # 256: Bucket 3 negative — Draft cross-repo with ACTION_REQUIRED
                {
                    "number": 256,
                    "draft": True,
                    "author": "bob",
                    "is_cross_repository": True,
                    "mergeable": "MERGEABLE",
                    "checks": "RECHECK",
                    "checks_detail": "ACTION_REQUIRED",
                    "labels": [],
                },
                # 257: Bucket 3 negative — cross-repo with OTHER (already running/failed CI)
                {
                    "number": 257,
                    "draft": False,
                    "author": "alice",
                    "is_cross_repository": True,
                    "mergeable": "MERGEABLE",
                    "checks": "RECHECK",
                    "checks_detail": "OTHER",
                    "labels": [],
                },
                # 301: Bucket 4 expiring (4d left), Draft still warned on transition expiry, NOT stale conflicting
                {
                    "number": 301,
                    "draft": True,
                    "author": "carol",
                    "mergeable": "CONFLICTING",
                    "updated_at": "2026-12-10T00:00:00Z",
                    "labels": [],
                },
                # 1856: Negative control in excluded_negative_controls -> must NOT appear in expiring!
                {
                    "number": 1856,
                    "draft": False,
                    "author": "carol",
                    "mergeable": "MERGEABLE",
                    "labels": [],
                },
                # 302: Far-future transition (12d > 7d) + conflicting exactly 24h00m00s -> NOT in Bucket 4
                {
                    "number": 302,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "CONFLICTING",
                    "head_revised_at": "2026-12-15T23:00:00Z",
                    "labels": [],
                },
                # 303: Already expired transition (-1d) -> Bucket 4!
                {
                    "number": 303,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "labels": [],
                },
                # 304: Conflicting fallback to updated_at > 24h -> Bucket 4
                {
                    "number": 304,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "CONFLICTING",
                    "updated_at": "2026-12-15T20:00:00Z",
                    "labels": [],
                },
                # 305: Conflicting created > 48h ago, but author pushed rebase 1h ago -> NOT stale
                {
                    "number": 305,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "CONFLICTING",
                    "created_at": "2026-12-14T00:00:00Z",
                    "head_revised_at": "2026-12-16T22:00:00Z",
                    "labels": [],
                },
            ],
            "open_issues": [],
            "merged_prs": [],
        }

        metrics = rsi.compute_rsi_metrics(snapshot, now=now)
        self.assertEqual(
            metrics.backlog_triage,
            {
                "converged_blocked_by_stale_cr": [101],
                "author_revised_waiting_rereview": [201],
                "external_fork_awaiting_ci": [251, 252],
                "stale_conflicting_or_expiring": [101, 253, 301, 303, 304],
            },
        )
        self.assertEqual(metrics.stale_conflicting_prs, [253, 304])
        self.assertEqual(
            [(row["number"], row["days_remaining"]) for row in metrics.expiring_transition_prs],
            [(303, -1), (101, 4), (301, 4)],
        )
        # Ready authors: alice=13, bob=3, carol=1 (Draft PRs 103, 256, 301 excluded)
        self.assertEqual(metrics.ready_prs_by_author, [("alice", 13), ("bob", 3), ("carol", 1)])
        self.assertTrue(any("Ready PR concentration: `@alice`" in r for r in metrics.recommendations))
        self.assertTrue(any("blocked solely by stale old-SHA" in r for r in metrics.recommendations))
        self.assertTrue(any("waiting >12h for re-review" in r for r in metrics.recommendations))
        self.assertTrue(any("await security diff review and CI approval" in r for r in metrics.recommendations))
        self.assertTrue(any("approaching expiry" in r for r in metrics.recommendations))

        md = rsi.render_rsi_markdown(metrics)
        self.assertIn("## 6. Actionable PR Backlog Triage", md)
        self.assertIn("`converged_blocked_by_stale_cr` (1)", md)
        self.assertIn("`author_revised_waiting_rereview` (1)", md)
        self.assertIn("`external_fork_awaiting_ci` (2)", md)
        self.assertIn("`stale_conflicting_or_expiring` (5)", md)
        self.assertIn("expired 1d ago", md)
        self.assertIn("4d left", md)
        self.assertIn("### Ready PR Concentration by Author", md)
        self.assertIn("| `@alice` | 13 | 76.5% |", md)

    def test_default_repo_loads_checked_in_semantics_transition_manifest(self) -> None:
        now = datetime(2026, 12, 17, 0, 0, 0, tzinfo=timezone.utc)
        # #1070 is grandfathered in scripts/verification/semantics_conformance_transition.json (expires 2026-12-20);
        # #1856 is explicitly in excluded_negative_controls.
        snap_default = {
            "repo": rsi.DEFAULT_REPO,
            "generated_at": "2026-12-17T00:00:00Z",
            "open_prs": [
                {"number": 1070, "draft": False, "author": "alice", "mergeable": "MERGEABLE", "labels": []},
                {"number": 1856, "draft": False, "author": "alice", "mergeable": "MERGEABLE", "labels": []},
            ],
        }
        m_default = rsi.compute_rsi_metrics(snap_default, now=now)
        self.assertEqual(m_default.backlog_triage["stale_conflicting_or_expiring"], [1070])
        self.assertEqual(len(m_default.expiring_transition_prs), 1)
        self.assertEqual(m_default.expiring_transition_prs[0]["window"], "semantics_conformance_transition")
        self.assertEqual(m_default.expiring_transition_prs[0]["expires_on"], "2026-12-20")
        self.assertEqual(m_default.expiring_transition_prs[0]["days_remaining"], 3)

        # Unrelated repositories must not inherit lean-cn-law's checked-in PR numbers.
        m_other = rsi.compute_rsi_metrics({**snap_default, "repo": "someone/other"}, now=now)
        self.assertEqual(m_other.expiring_transition_prs, [])
        self.assertEqual(m_other.backlog_triage["stale_conflicting_or_expiring"], [])

    def test_live_snapshot_extracts_graphql_and_rest_triage_metadata(self) -> None:
        head = "b" * 40
        old = "1" * 40
        rest_prs = [
            {
                "number": 501,
                "draft": False,
                "title": "fork missing checks",
                "user": {"login": "ext1"},
                "head": {"sha": head, "repo": {"full_name": "ext1/lean-cn-law"}},
                "created_at": "2026-12-16T01:00:00Z",
                "updated_at": "2026-12-16T02:00:00Z",
                "labels": [],
            },
            {
                "number": 502,
                "draft": False,
                "title": "fork action required",
                "user": {"login": "ext2"},
                "head": {"sha": head, "repo": None},  # Deleted fork -> cross-repo
                "created_at": "2026-12-16T01:00:00Z",
                "updated_at": "2026-12-16T02:00:00Z",
                "labels": [],
            },
            {
                "number": 503,
                "draft": False,
                "title": "author revised after stale CR",
                "user": {"login": "dev1"},
                "head": {"sha": head, "repo": {"full_name": rsi.DEFAULT_REPO}},
                "created_at": "2026-12-14T01:00:00Z",
                "updated_at": "2026-12-15T05:00:00Z",
                "labels": [],
            },
        ]
        gql_nodes = [
            {
                "number": 501,
                "headRefOid": head,
                "mergeable": "MERGEABLE",
                "reviewDecision": None,
                "isCrossRepository": True,
                "createdAt": "2026-12-16T01:00:00Z",
                "updatedAt": "2026-12-16T02:00:00Z",
                "author": {"login": "ext1"},
                "latestOpinionatedReviews": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                "reviews": {"pageInfo": {"hasPreviousPage": False}, "nodes": []},
                "reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                "commits": {"nodes": [{"commit": {
                    "oid": head,
                    "committedDate": "2026-12-16T01:30:00Z",
                    "statusCheckRollup": None,
                }}]},
            },
            {
                "number": 502,
                "headRefOid": head,
                "mergeable": "UNKNOWN",
                "reviewDecision": None,
                "isCrossRepository": True,
                "createdAt": "2026-12-16T01:00:00Z",
                "updatedAt": "2026-12-16T02:00:00Z",
                "author": {"login": "ext2"},
                "latestOpinionatedReviews": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                "reviews": {"pageInfo": {"hasPreviousPage": False}, "nodes": []},
                "reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                "commits": {"nodes": [{"commit": {
                    "oid": head,
                    "committedDate": "2026-12-16T01:30:00Z",
                    "statusCheckRollup": {
                        "state": "FAILURE",
                        "contexts": {
                            "pageInfo": {"hasNextPage": False},
                            "nodes": [{"name": "verify", "status": "COMPLETED", "conclusion": "ACTION_REQUIRED"}],
                        },
                    },
                }}]},
            },
            {
                "number": 503,
                "headRefOid": head,
                "mergeable": "MERGEABLE",
                "reviewDecision": "CHANGES_REQUESTED",
                "isCrossRepository": False,
                "createdAt": "2026-12-14T01:00:00Z",
                "updatedAt": "2026-12-15T05:00:00Z",
                "author": {"login": "dev1"},
                "latestOpinionatedReviews": {
                    "pageInfo": {"hasNextPage": False},
                    "nodes": [{
                        "state": "CHANGES_REQUESTED",
                        "submittedAt": "2026-12-14T12:00:00Z",
                        "author": {"login": "rev1", "__typename": "User"},
                        "commit": {"oid": old},
                    }],
                },
                "reviews": {"pageInfo": {"hasPreviousPage": False}, "nodes": []},
                "reviewThreads": {"pageInfo": {"hasNextPage": False}, "nodes": []},
                "commits": {"nodes": [{"commit": {
                    "oid": head,
                    "committedDate": "2026-12-15T04:00:00Z",
                    "statusCheckRollup": {
                        "state": "SUCCESS",
                        "contexts": {
                            "pageInfo": {"hasNextPage": False},
                            "nodes": [
                                {"name": "verify", "status": "COMPLETED", "conclusion": "SUCCESS"},
                                {"name": "verify-national", "status": "COMPLETED", "conclusion": "SUCCESS"},
                            ],
                        },
                    },
                }}]},
            },
        ]
        graphql_resp = {"data": {"repository": {"pullRequests": {
            "nodes": gql_nodes, "pageInfo": {"hasNextPage": False},
        }}}}
        fixed_now = datetime(2026, 12, 16, 20, 0, 0, tzinfo=timezone.utc)
        self.assertNotIn("pushedDate", rsi._OPEN_QUERY)
        with patch.object(rsi, "datetime", wraps=datetime) as clock, patch.object(
            rsi, "_gh_paginate", side_effect=[rest_prs, [], []]
        ), patch.object(rsi, "_gh_request", return_value=(graphql_resp, {})):
            clock.now.return_value = fixed_now
            snap = rsi.fetch_live_snapshot(rsi.DEFAULT_REPO, "test-token", max_pr_file_fetches=0)
        by_num = {pr["number"]: pr for pr in snap["open_prs"]}
        self.assertEqual(by_num[501]["checks_detail"], "MISSING")
        self.assertEqual(by_num[502]["checks_detail"], "ACTION_REQUIRED")
        self.assertEqual(by_num[503]["head_revised_at"], "2026-12-15T04:00:00Z")
        self.assertTrue(by_num[503]["stale_changes_requested_only"])
        metrics = rsi.compute_rsi_metrics(snap, now=fixed_now)
        self.assertEqual(metrics.backlog_triage["external_fork_awaiting_ci"], [501, 502])
        self.assertEqual(metrics.backlog_triage["author_revised_waiting_rereview"], [503])

    def test_bucket2_rejects_equal_commit_and_cr_timestamps(self) -> None:
        now = datetime(2026, 12, 16, 23, 0, 0, tzinfo=timezone.utc)
        snap = {
            "repo": "other/repo",
            "generated_at": "2026-12-16T23:00:00Z",
            "open_prs": [
                {
                    "number": 205,
                    "draft": False,
                    "author": "alice",
                    "mergeable": "MERGEABLE",
                    "checks": "SUCCESS",
                    "changes_requested": True,
                    "stale_changes_requested_only": True,
                    "has_current_head_objection": False,
                    "head_revised_at": "2026-12-15T09:00:00Z",
                    "latest_changes_requested_at": "2026-12-15T09:00:00Z",
                    "labels": [],
                }
            ],
        }
        metrics = rsi.compute_rsi_metrics(snap, now=now)
        self.assertEqual(metrics.backlog_triage["author_revised_waiting_rereview"], [])

    def test_missing_author_renders_without_at_unknown(self) -> None:
        now = datetime(2026, 12, 16, 23, 0, 0, tzinfo=timezone.utc)
        snap = {
            "repo": "other/repo",
            "generated_at": "2026-12-16T23:00:00Z",
            "open_prs": [
                {"number": i, "draft": False, "mergeable": "MERGEABLE", "labels": []}
                for i in range(1, 12)
            ],
        }
        metrics = rsi.compute_rsi_metrics(snap, now=now)
        self.assertEqual(metrics.ready_prs_by_author, [("unknown", 11)])
        self.assertFalse(any("Ready PR concentration" in rec for rec in metrics.recommendations))
        md = rsi.render_rsi_markdown(metrics)
        self.assertIn("| 未知作者 | 11 | 100.0% |", md)
        self.assertNotIn("@unknown", md)

    def test_transition_manifests_fail_closed_on_missing_corrupt_or_invalid_entries(self) -> None:
        base_snap = {
            "repo": rsi.DEFAULT_REPO,
            "generated_at": "2026-12-17T00:00:00Z",
            "open_prs": [{"number": 1070, "draft": False, "author": "alice", "mergeable": "MERGEABLE", "labels": []}],
        }
        # 1. Missing checked-in transition manifest file
        with patch.object(
            rsi, "TRANSITION_WINDOW_FILES", (("missing_manifest", "scripts/verification/does_not_exist.json"),)
        ):
            with self.assertRaises(rsi.TransitionWindowError) as raised:
                rsi.compute_rsi_metrics(base_snap)
            self.assertIn("missing", str(raised.exception))

        with TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            # 2. Unreadable checked-in transition manifest file (OSError)
            unreadable_file = tmp / "unreadable.json"
            unreadable_file.write_text("{}", encoding="utf-8")
            with patch.object(rsi, "TRANSITION_WINDOW_FILES", (("unreadable_manifest", str(unreadable_file)),)), patch.object(
                Path, "read_text", side_effect=OSError("permission denied")
            ):
                with self.assertRaises(rsi.TransitionWindowError) as raised:
                    rsi.compute_rsi_metrics(base_snap)
                self.assertIn("unreadable", str(raised.exception))

            # 3. Corrupt JSON in checked-in transition manifest file
            corrupt_file = tmp / "corrupt.json"
            corrupt_file.write_text("{not valid json", encoding="utf-8")
            with patch.object(rsi, "TRANSITION_WINDOW_FILES", (("corrupt_manifest", str(corrupt_file)),)):
                with self.assertRaises(rsi.TransitionWindowError) as raised:
                    rsi.compute_rsi_metrics(base_snap)
                self.assertIn("invalid JSON", str(raised.exception))

            # 3. Non-object JSON in checked-in transition manifest file
            list_file = tmp / "list.json"
            list_file.write_text("[1, 2, 3]", encoding="utf-8")
            with patch.object(rsi, "TRANSITION_WINDOW_FILES", (("list_manifest", str(list_file)),)):
                with self.assertRaises(rsi.TransitionWindowError) as raised:
                    rsi.compute_rsi_metrics(base_snap)
                self.assertIn("JSON object", str(raised.exception))

            # 4. Malformed expires_on in checked-in transition manifest file
            bad_date_file = tmp / "bad_date.json"
            bad_date_file.write_text(
                json.dumps({"expires_on": "2026-13-45", "grandfathered_prs": [1070]}),
                encoding="utf-8",
            )
            with patch.object(rsi, "TRANSITION_WINDOW_FILES", (("bad_date_manifest", str(bad_date_file)),)):
                with self.assertRaises(rsi.TransitionWindowError) as raised:
                    rsi.compute_rsi_metrics(base_snap)
                self.assertIn("expires_on", str(raised.exception))

            # 5. CLI main() fails closed with non-zero exit on invalid transition_windows
            snap_file = tmp / "bad_snap.json"
            snap_file.write_text(
                json.dumps(
                    {
                        "repo": "other/repo",
                        "generated_at": "2026-12-17T00:00:00Z",
                        "transition_windows": [{"name": "bad", "expires_on": "not-a-date", "grandfathered_prs": [1]}],
                        "open_prs": [],
                    }
                ),
                encoding="utf-8",
            )
            with contextlib.redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit) as exited:
                    rsi.main(["--input-json", str(snap_file)])
            self.assertEqual(exited.exception.code, 2)
            self.assertIn("expires_on", err.getvalue())

        # 6. Snapshot override rejects non-list, non-object entry, missing/invalid expires_on, and bad PR lists
        invalid_overrides = [
            None,
            {"expires_on": "2026-12-20", "grandfathered_prs": [1]},
            ["not-a-dict"],
            [{"name": "bad", "expires_on": "2026/12/20", "grandfathered_prs": [1]}],
            [{"name": "bad", "grandfathered_prs": [1]}],
            [{"name": "bad", "expires_on": "2026-12-20"}],
            [{"name": "bad", "expires_on": "2026-12-20", "grandfathered_prs": [True]}],
            [{"name": "bad", "expires_on": "2026-12-20", "grandfathered_prs": [1], "excluded_negative_controls": ["1"]}],
        ]
        for override in invalid_overrides:
            with self.subTest(transition_windows=override):
                with self.assertRaises(rsi.TransitionWindowError):
                    rsi.compute_rsi_metrics(
                        {
                            "repo": "other/repo",
                            "generated_at": "2026-12-17T00:00:00Z",
                            "transition_windows": override,
                            "open_prs": [],
                        }
                    )

    def test_invalid_pr_triage_timestamps_fail_closed(self) -> None:
        for field in ("head_revised_at", "latest_changes_requested_at", "updated_at", "created_at"):
            with self.subTest(field=field):
                snap = {
                    "repo": "other/repo",
                    "generated_at": "2026-12-16T23:00:00Z",
                    "open_prs": [{"number": 1, "draft": False, field: "not-a-timestamp", "labels": []}],
                }
                with self.assertRaises(rsi.SnapshotTimestampError) as raised:
                    rsi.compute_rsi_metrics(snap)
                self.assertIn(f"open_prs[0].{field}", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
