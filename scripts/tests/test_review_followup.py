"""Offline replay acceptance tests; Git histories are real, Lean output is a fixture.

Run with ``python3 -m unittest discover -s scripts/tests -p test_review_followup.py -v``.
Nothing in this module contacts a remote, writes events, or invokes a Lean toolchain.
"""

from __future__ import annotations

from copy import deepcopy
from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import build_review as review
import review_exchange as exchange
import review_impact as impact
import sync_registry


def declaration(*deps, signature="a", value=None):
    return {"type": signature * 64, "value": value and value * 64, "deps": list(deps)}


def question(rid="main", roots=("Example.main",), **extra):
    row = dict(id=rid, edition="edition", dep="示例", title="公开依据",
               headline="原问题", summary="原材料", aliases=[], other=[],
               theorems=list(roots), evidence=dict(files=["CnLaw/Semantics/Shared/Demo.lean"],
                                                  sources=[["scan", rid]], theorems=list(roots)))
    row.update(extra)
    return row


def data(*rows):
    result = dict(edition="edition", groups=[deepcopy(list(rows)), [], [], []])
    for row in result["groups"][0]:
        row["key"] = review.question_key(row)
    return result


def snapshot(current, sha, graph=None):
    result = impact.snapshot(current, sha)
    result["declarations"] = deepcopy(graph)
    return impact.decode(impact.encode(result))


class GitFixture(unittest.TestCase):
    """Use explicit paths and a fixture-only Git identity for repeatable commits."""

    def new_home(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.repo = self.home / "repo"

    def setUp(self):
        self.new_home()
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Offline fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "core.autocrlf", "false")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo,
                                       text=True, encoding="utf-8", stderr=subprocess.PIPE).strip()

    def write(self, name, contents):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8", newline="\n")

    def commit(self, paths, message="fixture"):
        self.git("add", "--", *paths)
        self.git("commit", "-m", message)
        return self.git("rev-parse", "HEAD")


class ReplayFixture(GitFixture):
    """The real synchronizer/protocol sources are copied; only worker IO is mocked."""

    @classmethod
    def setUpClass(cls):
        # Only the initial Git fixture is identical within a concrete class.
        # Never share an index, object, working file or mutable test state.
        cls.seed = Path(cls.enterClassContext(tempfile.TemporaryDirectory())) / "seed"

    def setUp(self):
        import review_followup as followup
        if not followup.execution_supported():
            self.skipTest("plan/run require POSIX process groups; use Python inside WSL")
        self.current = data(question(), question("control", roots=("Example.control",)))
        self.graph = {"Example.main": declaration("Example.helper"),
                      "Example.helper": declaration(value="b"),
                      "Example.control": declaration()}
        self.calls = []
        if self.seed.exists():
            self.new_home()
            shutil.copytree(self.seed, self.repo)
            self.base = self.git("rev-parse", "HEAD")
            return
        super().setUp()
        # Copy the full endpoint protocol and its real import closure, plus
        # the unrelated script used to exercise changes outside that closure.
        # Synthetic Git replays need no other repository scripts.
        import review_followup_live as live
        scripts = {*followup.PROTOCOL_FILES, *live.PROTOCOL_FILES,
                   *followup.RUNNER_FILES, *live.RUNNER_FILES, "scripts/repo_rsi_digest.py"}
        for name in sorted(scripts):
            if name.startswith("scripts/"):
                target = self.repo / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SCRIPTS.parent / name, target)
        for name in ("lean-toolchain", "lakefile.toml", "lake-manifest.json",
                     "CnLawNormVerify/ReviewDeclarations.lean"):
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SCRIPTS.parent / name, target)
        self.write("CnLaw/Semantics/Shared/Demo.lean", "-- Initial public fixture\n")
        self.write("CnLaw.lean", sync_registry.render_cnlaw_root(self.repo))
        self.save_fixture()
        self.base = self.commit(["scripts", "lean-toolchain", "lakefile.toml", "lake-manifest.json",
                                 "CnLawNormVerify", "CnLaw", "CnLaw.lean", "data"])
        shutil.copytree(self.repo, self.seed)

    def save_fixture(self, **extra):
        self.write("data/replay-fixture.json", json.dumps(
            dict(current=self.current, graph=self.graph, **extra), ensure_ascii=False))

    def reopen_current(self, reason="PRIVATE_REASON"):
        """Use the production evidence/claim reader, not a status-only mock."""
        row = dict(kind="reopened", source="pull/12", reviewer="PRIVATE_PERSON",
                   reason=reason, edition="edition", ids=["main"])
        self.write("docs/review/links/reopened.jsonl", json.dumps(row) + "\n")
        records = deepcopy(self.current["groups"][0])
        for record in records:
            record.pop("links", None)
        review.evidence(self.repo, records, {"main": [dict(
            kind="claim", note="PRIVATE_CLAIM", issue=12, comment=34)]})
        self.current = data(*records)

    def changed(self, *, graph=True, source="-- A changed shared definition\n", **extra):
        if graph:
            self.graph["Example.helper"]["value"] = "c" * 64
        self.save_fixture(**extra)
        paths = ["data/replay-fixture.json"]
        if source is not None:
            self.write("CnLaw/Semantics/Shared/Demo.lean", source)
            paths.append("CnLaw/Semantics/Shared/Demo.lean")
        return self.commit(paths)

    def fake_worker(self, root, sha, mode, timeout, roots=None):
        root = Path(root)
        doc = json.loads((root / "data/replay-fixture.json").read_text(encoding="utf-8"))
        self.calls.append((root, sha, mode, tuple(roots or ())))
        if mode == "collect":
            if doc.get("collect_error"):
                import review_followup as followup
                raise followup.ReplayError("collect_failed", returncode=2,
                                           log_sha256="e" * 64)
            current = doc["current"]
            states = {
                row["id"]: dict(status=row.get("status", "open"), claimed=bool(row.get("claimed")),
                                available=review.available(row))
                for group in current["groups"] for row in group if "evidence" in row
            }
            return dict(snapshot=snapshot(current, sha), states=states,
                        packets=list(exchange.packets(current)))
        if mode == "declarations":
            if doc.get("build_error"):
                import review_followup as followup
                raise followup.ReplayError("declarations_failed", returncode=1,
                                           log_sha256="f" * 64)
            if doc.get("timeout_error"):
                import review_followup as followup
                raise followup.ReplayError("declarations_timeout", log_sha256="d" * 64)
            if doc.get("required_import"):
                self.assertIn("import " + doc["required_import"],
                              (root / "CnLaw.lean").read_text(encoding="utf-8"))
            graph = doc["graph"]
            if doc.get("input_file"):
                import review_followup as followup
                graph["Example.helper"]["value"] = followup.digest((root / doc["input_file"]).read_bytes())
            # Match the extractor's closure boundary, including missing public roots.
            names, todo = set(), list(roots or ())
            while todo:
                name = todo.pop()
                if name in names or name not in graph:
                    continue
                names.add(name)
                todo.extend(graph[name]["deps"])
            return dict(declarations={name: graph[name] for name in sorted(names)},
                        lean_version="Lean (version 4.36.0, test)")
        self.fail(f"Unknown worker operation: {mode}")

    def replay(self, before, after, *, name="output"):
        import review_followup as followup
        output = self.home / name
        planned = followup.plan(self.repo, before, after)
        with patch.object(followup, "worker", side_effect=self.fake_worker):
            report = followup.run_plan(self.repo, planned, output, timeout=30)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(json.loads((output / "report.json").read_text(encoding="utf-8")), report)
        return report, output

    def bundle(self, output):
        return json.loads((output / "bundle" / "manifest.json").read_text(encoding="utf-8"))

    def public_text(self, output):
        return "\n".join(path.read_text(encoding="utf-8") for path in output.rglob("*")
                         if path.is_file() and path.suffix in {".json", ".jsonl", ".md"})


class PlanTests(ReplayFixture):
    def test_exact_push_interval_covers_all_commits_and_has_stable_identity(self):
        import review_followup as followup
        middle = self.changed()
        self.write("CnLaw/Semantics/Shared/Demo.lean", "-- Last commit changes a comment only\n")
        after = self.commit(["CnLaw/Semantics/Shared/Demo.lean"])
        planned = followup.plan(self.repo, self.base, after)
        self.assertEqual((planned["before"], planned["after"]), (self.base, after))
        self.assertEqual(planned["status"], "ready")
        self.assertTrue(planned["needs_lean"])
        self.assertRegex(planned["artifact_key"], r"^[0-9a-f]{32}$")
        self.assertEqual(planned["artifact_key"], followup.plan(self.repo, self.base, after)["artifact_key"])
        self.assertNotEqual(planned["artifact_key"], followup.plan(self.repo, middle, after)["artifact_key"])

    def test_missing_zero_short_or_non_sha_baseline_is_not_no_change(self):
        import review_followup as followup
        for bad in ("", "0" * 40, "f" * 40, self.base[:8], "HEAD^", "main"):
            with self.subTest(before=bad):
                planned = followup.plan(self.repo, bad, self.base)
                self.assertEqual(planned["status"], "incomplete")
                self.assertTrue(planned["reason"])

    def test_missing_baseline_still_produces_a_downloadable_incomplete_report(self):
        report, output = self.replay("f" * 40, self.base)
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(report["reason"], "before_commit_missing")
        self.assertNotIn("compare", report)
        self.assertFalse(self.calls)
        self.assertTrue((output / "summary.md").is_file())
        self.assertTrue((output / "cost.json").is_file())

    def test_policy_only_changes_are_proven_unrelated_but_report_markdown_is_not(self):
        import review_followup as followup
        self.write("AGENTS.md", "# Fixture collaboration policy\n")
        policy = self.commit(["AGENTS.md"])
        planned = followup.plan(self.repo, self.base, policy)
        # Planning is only a hint; run_plan still proves normalized identity.
        self.assertEqual(planned["status"], "ready")
        self.assertFalse(planned["needs_lean"])
        report, _ = self.replay(self.base, policy)
        self.assertEqual(report["status"], "skipped")
        self.assertFalse(any(call[2] == "declarations" for call in self.calls))
        self.write("reports/national_300_semantic_audit/01_fixture.md", "# Review evidence\n")
        material = self.commit(["reports/national_300_semantic_audit/01_fixture.md"])
        self.assertEqual(followup.plan(self.repo, policy, material)["status"], "ready")

    def test_push_and_manual_event_replay_use_the_same_complete_interval(self):
        import review_followup as followup
        after = self.changed()
        keys = []
        events = (
            ("push", dict(ref="refs/heads/main", before=self.base, after=after,
                          commits=[dict(id=after)])),
            ("workflow_dispatch", dict(inputs=dict(before=self.base, after=after))),
        )
        for event_name, event in events:
            with self.subTest(event=event_name):
                path = self.home / (event_name + "-event.json")
                output = self.home / (event_name + "-plan.json")
                path.write_text(json.dumps(event), encoding="utf-8")
                with redirect_stdout(io.StringIO()):
                    result = followup.main(["plan", "--repo", str(self.repo),
                                            "--event-name", event_name, "--event-file", str(path),
                                            "--output", str(output)])
                self.assertEqual(result, 0)
                planned = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual((planned["before"], planned["after"]), (self.base, after))
                keys.append(planned["artifact_key"])
        self.assertEqual(keys[0], keys[1])

    def test_invalid_manual_event_is_written_as_incomplete_without_parent_fallback(self):
        import review_followup as followup
        for index, event in enumerate(({"inputs": {"after": self.base}},
                                       {"inputs": {"before": "main", "after": self.base}},
                                       [])):
            with self.subTest(event=event):
                path = self.home / f"invalid-event-{index}.json"
                output = self.home / f"invalid-plan-{index}.json"
                path.write_text(json.dumps(event), encoding="utf-8")
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    followup.main(["plan", "--repo", str(self.repo),
                                   "--event-name", "workflow_dispatch", "--event-file", str(path),
                                   "--output", str(output)])
                planned = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(planned["status"], "incomplete")
                self.assertNotEqual(planned.get("before"), self.base)


class ReplayTests(ReplayFixture):
    def test_multicommit_shared_definition_change_survives_final_comment(self):
        middle = self.changed()
        self.write("CnLaw/Semantics/Shared/Demo.lean", "-- Last commit is commentary\n")
        after = self.commit(["CnLaw/Semantics/Shared/Demo.lean"])
        report, output = self.replay(self.base, after)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["compare"]["affected"]["main"],
                         {"material": [], "paths": [["Example.main", "Example.helper"]]})
        self.assertNotIn("control", report["compare"]["affected"])
        self.assertEqual([row["id"] for row in self.bundle(output)["queue"]], ["main"])
        tail, _ = self.replay(middle, after, name="last-commit-only")
        self.assertEqual(tail["compare"]["affected"], {})

    def test_same_theorem_name_with_changed_premise_is_reported(self):
        self.graph["Example.main"]["type"] = "d" * 64
        after = self.changed(graph=False)
        report, _ = self.replay(self.base, after)
        self.assertEqual(report["compare"]["declaration_changes"]["Example.main"], ["type"])
        self.assertEqual(report["compare"]["affected"]["main"]["paths"], [["Example.main"]])

    def test_proof_strategy_or_comment_changes_do_not_create_evidence(self):
        for index, source in enumerate(("-- Added comment\n", "-- Fixture representing another proof strategy\n")):
            with self.subTest(source=source):
                after = self.changed(graph=False, source=source)
                report, output = self.replay(self.base, after, name=f"cosmetic-{index}")
                self.assertEqual(report["status"], "completed")
                self.assertEqual(report["compare"]["affected"], {})
                self.assertEqual(self.bundle(output)["queue"], [])

    def test_material_only_change_needs_at_most_one_lean_collection(self):
        self.current["groups"][0][0]["summary"] = "修订公开说明"
        self.current = data(*self.current["groups"][0])
        after = self.changed(graph=False, source=None)
        report, _ = self.replay(self.base, after)
        self.assertEqual(report["status"], "completed")
        self.assertIn("primary.summary", report["compare"]["affected"]["main"]["material"])
        self.assertEqual(sum(call[2] == "declarations" for call in self.calls), 1)

    def test_confirmed_claimed_reopened_and_removed_keep_their_existing_semantics(self):
        self.current = data(question("confirmed", status="confirmed"),
                            question("claimed", claimed=True),
                            question("reopened", status="reopened", claimed=True),
                            question("removed"), question("ordinary"))
        self.save_fixture()
        before = self.commit(["data/replay-fixture.json"])
        self.current = data(*[row for row in self.current["groups"][0] if row["id"] != "removed"])
        after = self.changed()
        report, output = self.replay(before, after)
        self.assertEqual(report["status"], "completed")
        self.assertEqual({row["id"] for row in self.bundle(output)["queue"]}, {"ordinary", "reopened"})
        self.assertFalse(report["states"]["after"]["confirmed"]["available"])
        self.assertFalse(report["states"]["after"]["claimed"]["available"])
        self.assertTrue(report["states"]["after"]["reopened"]["available"])
        self.assertIn("removed", report["removed"])
        self.assertTrue(report["per_question"]["confirmed"]["exclusion"])
        self.assertTrue(report["per_question"]["claimed"]["exclusion"])

    def test_status_only_changes_do_not_invent_material_changes_or_new_claims(self):
        self.current["groups"][0][0]["claimed"] = True
        after = self.changed(graph=False, source=None)
        report, output = self.replay(self.base, after)
        self.assertEqual(report["compare"]["affected"], {})
        self.assertEqual(self.bundle(output)["queue"], [])
        self.assertFalse(report["states"]["before"]["main"]["claimed"])
        self.assertTrue(report["states"]["after"]["main"]["claimed"])

    def test_missing_root_is_incomplete_and_distinct_from_unlinked(self):
        import review_followup as followup
        self.current = data(question("missing"), question("unlinked", roots=()))
        self.graph = {}
        after = self.changed(graph=False)
        report, output = self.replay(self.base, after)
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(report["compare"]["unresolved"]["missing"], {"after": ["Example.main"]})
        self.assertEqual(report["compare"]["unlinked"]["unlinked"], ["after"])
        self.assertNotIn("unlinked", report["compare"]["unresolved"])
        self.assertEqual(report["per_question"]["missing"]["exclusion"], "unresolved_root")
        self.assertNotIn("missing", {row["id"] for row in self.bundle(output)["queue"]})
        self.assertEqual(followup.recompute(output), report["compare"])

    def test_force_push_uses_dangling_before_object_instead_of_branch_parent(self):
        before = self.changed()
        # This reset affects only this disposable fixture repository. The old
        # endpoint remains an object but is no longer reachable through any ref.
        self.git("reset", "--hard", self.base)
        self.graph["Example.helper"]["value"] = "d" * 64
        after = self.changed(graph=False, source="-- Divergent replacement main\n")
        self.assertEqual(self.git("for-each-ref", "--contains", before, "--format=%(refname)"), "")
        report, output = self.replay(before, after)
        self.assertEqual(report["status"], "completed")
        self.assertFalse(report["interval"]["fast_forward"])
        self.assertEqual((report["before"], report["after"]), (before, after))
        public = json.loads((output / "before.json").read_text(encoding="utf-8"))
        self.assertEqual(impact.decode(json.dumps(public["evidence"]))["head"], before)
        self.assertEqual(report["compare"]["affected"]["main"]["paths"],
                         [["Example.main", "Example.helper"]])

    def test_both_endpoints_are_isolated_and_source_checkout_stays_clean(self):
        after = self.changed()
        original_root = (self.repo / "CnLaw.lean").read_bytes()
        report, _ = self.replay(self.base, after)
        roots = {call[0] for call in self.calls if call[2] == "collect"}
        self.assertEqual(len(roots), 2)
        self.assertNotIn(self.repo, roots)
        self.assertEqual(report["status"], "completed")
        self.assertEqual((self.repo / "CnLaw.lean").read_bytes(), original_root)
        self.assertFalse((self.repo / ".lake").exists())

    def test_repeated_replay_has_identical_public_evidence_and_packets(self):
        after = self.changed()
        first, one = self.replay(self.base, after, name="one")
        second, two = self.replay(self.base, after, name="two")
        self.assertEqual(first, second)
        self.assertEqual((one / "bundle" / "questions.jsonl").read_bytes(),
                         (two / "bundle" / "questions.jsonl").read_bytes())
        self.assertEqual((one / "bundle" / "manifest.json").read_bytes(),
                         (two / "bundle" / "manifest.json").read_bytes())

    def test_public_bundle_recomputes_and_modified_transfer_is_rejected(self):
        import review_followup as followup
        after = self.changed()
        report, output = self.replay(self.base, after)
        self.assertEqual(followup.recompute(output), report["compare"])
        comparison = output / "comparison.json"
        comparison.write_text("{}\n", encoding="utf-8")
        with self.assertRaises(followup.ReplayError):
            followup.recompute(output)

    def test_existing_output_cannot_be_overwritten_on_retry(self):
        import review_followup as followup
        after = self.changed()
        _, output = self.replay(self.base, after)
        original = {p.relative_to(output).as_posix(): p.read_bytes()
                    for p in output.rglob("*") if p.is_file()}
        with patch.object(followup, "worker", side_effect=self.fake_worker), self.assertRaises(FileExistsError):
            followup.run_plan(self.repo, followup.plan(self.repo, self.base, after), output, 30)
        self.assertEqual({p.relative_to(output).as_posix(): p.read_bytes()
                          for p in output.rglob("*") if p.is_file()}, original)

    def test_side_paths_belong_to_each_endpoint_and_never_join_disjoint_versions(self):
        import review_followup as followup
        old = {"root": declaration("left"), "left": declaration("changed"),
               "changed": declaration()}
        new = {"root": declaration("right"), "right": declaration("changed"),
               "changed": declaration()}
        self.assertEqual(followup.side_paths(old, {"root"}, {"changed"}), [["root", "left", "changed"]])
        self.assertEqual(followup.side_paths(new, {"root"}, {"changed"}), [["root", "right", "changed"]])
        old = {"root": declaration("middle"), "middle": declaration()}
        new = {"root": declaration(), "middle": declaration("changed"), "changed": declaration()}
        self.assertEqual(followup.side_paths(old, {"root"}, {"changed"}), [])
        self.assertEqual(followup.side_paths(new, {"root"}, {"changed"}), [])
        self.assertEqual(followup.side_paths(new, {"absent"}, {"changed"}), [])


class RegistrationAndFailureTests(ReplayFixture):
    def test_quoted_audit_imports_keep_data_only_definition_changes(self):
        for index, (module, spelling) in enumerate((
            ("CnLaw", "«CnLaw».AxiomAudit"),
            ("CnLaw", "CnLaw.«AxiomAudit»"),
            ("CnLawNational", "«CnLawNational».«AxiomAudit»"),
        )):
            with self.subTest(import_module=spelling):
                audit = module + "/AxiomAudit.lean"
                self.write("CnLaw/Semantics/Shared/Demo.lean", "import " + spelling + "\n")
                self.write(audit, "def Example.helper : Nat := 5\n")
                self.save_fixture(input_file=audit)
                before = self.commit([audit, "CnLaw/Semantics/Shared/Demo.lean", "data/replay-fixture.json"])
                self.write(audit, "def Example.helper : Nat := 6\n")
                after = self.commit([audit])
                self.calls.clear()
                report, _ = self.replay(before, after, name=f"quoted-audit-{index}")
                self.assertEqual(report["status"], "completed")
                self.assertEqual(report["compare"]["affected"]["main"]["paths"],
                                 [["Example.main", "Example.helper"]])
                for side in report["sides"].values():
                    self.assertIn(audit, side["inputs"]["compile"])
                    self.assertNotIn(audit, side["inputs"]["omitted_build_files"])
                self.assertEqual(sum(call[2] == "declarations" for call in self.calls), 2)

    def test_standalone_audit_headers_do_not_disable_pure_sync_optimization(self):
        audits = ["CnLaw/AxiomAudit.lean", "CnLawNational/AxiomAudit.lean"]
        for name in audits:
            self.write(name, "/- AxiomAudit standalone generated commands -/\n#print axioms Example.main\n")
        after = self.commit(audits)
        report, _ = self.replay(self.base, after)
        self.assertEqual(report["status"], "skipped")
        self.assertEqual(set(report["sides"]["after"]["inputs"]["omitted_build_files"]), set(audits))
        self.assertFalse(any(call[2] == "declarations" for call in self.calls))

    def test_lake_audit_reference_prevents_omission(self):
        self.write("lakefile.toml", (self.repo / "lakefile.toml").read_text(encoding="utf-8") +
                   '\n# Root may be "CnLaw.AxiomAudit"\n')
        self.write("CnLaw/AxiomAudit.lean", "-- old audit\n")
        before = self.commit(["lakefile.toml", "CnLaw/AxiomAudit.lean"])
        self.write("CnLaw/AxiomAudit.lean", "-- new audit\n")
        after = self.commit(["CnLaw/AxiomAudit.lean"])
        report, _ = self.replay(before, after)
        self.assertIn("CnLaw/AxiomAudit.lean", report["sides"]["after"]["inputs"]["compile"])
        self.assertEqual(sum(call[2] == "declarations" for call in self.calls), 2)

    def test_referenced_audit_file_cannot_be_omitted_from_build_identity(self):
        self.write("CnLaw/Semantics/Shared/Demo.lean", "-- Deliberate reference: CnLaw.AxiomAudit\n")
        self.write("CnLaw/AxiomAudit.lean", "-- Older audit command list\n")
        before = self.commit(["CnLaw/Semantics/Shared/Demo.lean", "CnLaw/AxiomAudit.lean"])
        self.write("CnLaw/AxiomAudit.lean", "-- Changed audit command list\n")
        after = self.commit(["CnLaw/AxiomAudit.lean"])
        report, _ = self.replay(before, after)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["compare"]["affected"], {})
        self.assertIn("CnLaw/AxiomAudit.lean", report["sides"]["after"]["inputs"]["compile"])
        self.assertEqual(report["sides"]["after"]["inputs"]["omitted_build_files"], {})
        self.assertEqual(sum(call[2] == "declarations" for call in self.calls), 2)

    def test_late_registration_is_derived_before_extraction_and_pure_sync_does_not_repeat(self):
        module = "CnLaw.Semantics.CivilCommercial.SecuritiesFunds.PublicOffering"
        path = module.replace(".", "/") + ".lean"
        self.write(path, "-- New module, deliberately absent from the committed root\n")
        self.graph["Example.publicOffering"] = declaration()
        self.current = data(*self.current["groups"][0], question("fund", roots=("Example.publicOffering",)))
        self.save_fixture(required_import=module)
        added = self.commit([path, "data/replay-fixture.json"])
        self.assertNotIn(module, (self.repo / "CnLaw.lean").read_text(encoding="utf-8"))
        report, _ = self.replay(self.base, added)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["compare"]["unresolved"], {})
        self.write("CnLaw.lean", sync_registry.render_cnlaw_root(self.repo))
        self.write("CnLaw/AxiomAudit.lean", "-- Standalone generated audit list\n#print axioms Example.publicOffering\n")
        self.write("docs/STATUS.md", "# Generated status refresh\n")
        synchronized = self.commit(["CnLaw.lean", "CnLaw/AxiomAudit.lean", "docs/STATUS.md"])
        self.calls.clear()
        following, output = self.replay(added, synchronized, name="pure-sync")
        self.assertEqual(following["status"], "skipped")
        self.assertEqual(following["compare"]["affected"], {})
        self.assertEqual(sum(call[2] == "declarations" for call in self.calls), 0)
        self.assertEqual(following["sides"]["after"]["inputs"]["omitted_build_files"],
                         {"CnLaw/AxiomAudit.lean": "unreferenced_standalone_audit_commands"})
        self.assertEqual(self.bundle(output)["queue"], [])

    def test_toolchain_or_protocol_mismatch_is_explicitly_incomplete(self):
        for index, name in enumerate(("lean-toolchain", "CnLawNormVerify/ReviewDeclarations.lean",
                                      "scripts/review_impact.py")):
            with self.subTest(name=name):
                previous = self.git("rev-parse", "HEAD")
                text = (self.repo / name).read_text(encoding="utf-8")
                replacement = ("leanprover/lean4:v4.35.0\n" if name == "lean-toolchain" else
                               text + ("\n# protocol fixture\n" if name.endswith(".py") else "\n-- changed\n"))
                self.write(name, replacement)
                after = self.commit([name])
                self.calls.clear()
                report, _ = self.replay(previous, after, name=f"incompatible-{index}")
                self.assertEqual(report["status"], "incomplete")
                self.assertEqual(report["reason"], "incompatible_toolchain" if name == "lean-toolchain"
                                 else "incompatible_protocol")
                self.assertFalse(self.calls)  # Neither endpoint's collector may execute.
                self.write(name, text)
                self.commit([name])

    def test_collection_build_parse_and_timeout_failures_are_not_no_change(self):
        for index, failure in enumerate(("collect_error", "build_error", "timeout_error", "bad_graph", "missing_dependency")):
            with self.subTest(failure=failure):
                self.graph = {"Example.main": declaration("Example.helper"),
                              "Example.helper": declaration(value="b"),
                              "Example.control": declaration()}
                if failure == "bad_graph":
                    self.graph["Example.main"]["type"] = "not-a-sha256"
                if failure == "missing_dependency":
                    self.graph["Example.main"]["deps"] = ["Example.missing"]
                after = self.changed(graph=False, **({} if failure in {"bad_graph", "missing_dependency"}
                                                     else {failure: True}))
                report, output = self.replay(self.base, after, name=f"failure-{index}")
                self.assertEqual(report["status"], "incomplete")
                self.assertTrue(report["reason"])
                self.assertNotIn("FIXTURE_PRIVATE_", self.public_text(output))

    def test_packet_only_personal_metadata_is_quarantined_without_changing_key(self):
        self.current["groups"][0][0]["links"] = [dict(kind="work", source="pull/12", reviewer="PRIVATE_PERSON")]
        self.current = data(*self.current["groups"][0])
        after = self.changed()
        report, output = self.replay(self.base, after)
        self.assertIn("main", report["compare"]["affected"])
        self.assertNotIn("PRIVATE_PERSON", self.public_text(output))
        self.assertNotIn("main", {row["id"] for row in self.bundle(output)["queue"]})
        self.assertIn("privacy", str(report["per_question"]["main"]["exclusion"]))

    def test_real_reopened_claim_retains_full_impact_and_separates_distribution(self):
        import review_followup as followup
        self.reopen_current()
        self.graph["Example.control"]["type"] = "e" * 64
        self.graph["Example.helper"]["value"] = "c" * 64
        self.save_fixture()
        self.write("CnLaw/Semantics/Shared/Demo.lean", "-- changed shared definition\n")
        after = self.commit(["docs/review/links/reopened.jsonl", "data/replay-fixture.json",
                             "CnLaw/Semantics/Shared/Demo.lean"])
        report, output = self.replay(self.base, after)
        self.assertEqual(report["status"], "completed")
        self.assertTrue(report["states"]["after"]["main"]["available"])
        for private in ("PRIVATE_PERSON", "PRIVATE_REASON", "PRIVATE_CLAIM"):
            self.assertNotIn(private, self.public_text(output))
        self.assertEqual(set(report["compare"]["affected"]), {"main", "control"})
        self.assertEqual(report["counts"], dict(affected=2, eligible_affected=2,
                                               original_packets=1, anonymous_only=1))
        detail = report["per_question"]["main"]
        self.assertEqual(detail["eligibility"], dict(available=True, reason=None))
        self.assertEqual(detail["distribution"]["status"], "anonymous_only")
        self.assertEqual(detail["before_paths"], [["Example.main", "Example.helper"]])
        self.assertEqual(detail["after_paths"], detail["before_paths"])
        self.assertEqual(self.bundle(output)["queue"][0]["id"], "control")
        basis = self.bundle(output)["evidence"]["main"]["after"]
        self.assertNotIn("key", basis)
        self.assertEqual(basis["original_material_sha256"],
                         followup.identity(review.evidence_material(self.current["groups"][0][0])))
        self.assertEqual(report["coverage"]["public_questions"], [2, 2])
        self.assertEqual(followup.recompute(output), report["compare"])
        self.assertIn("受影响主编号 2", (output / "summary.md").read_text(encoding="utf-8"))
        # A witness envelope cannot be imported as an original #1832 snapshot.
        with self.assertRaises(ValueError):
            impact.decode((output / "after.json").read_text(encoding="utf-8"))

    def test_permanent_reopened_history_does_not_poison_later_intervals(self):
        import review_followup as followup
        self.reopen_current()
        self.save_fixture()
        history = self.commit(["docs/review/links/reopened.jsonl", "data/replay-fixture.json"])
        comment = self.changed(graph=False)
        report, output = self.replay(history, comment)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["compare"]["affected"], {})
        self.assertEqual(report["anonymous_hints"], {})
        self.assertEqual(followup.recompute(output), report["compare"])
        self.graph["Example.control"]["type"] = "e" * 64
        other = self.changed(graph=False, source="-- control changed\n")
        report, _ = self.replay(comment, other, name="other")
        self.assertEqual(report["status"], "completed")
        self.assertEqual(set(report["compare"]["affected"]), {"control"})
        self.assertEqual(report["packet_count"], 1)
        self.assertEqual(report["anonymous_hints"], {})
        self.write("AGENTS.md", "# unrelated documentation\n")
        policy = self.commit(["AGENTS.md"])
        report, _ = self.replay(other, policy, name="policy")
        self.assertEqual(report["status"], "skipped")
        self.assertEqual(report["counts"]["affected"], 0)

    def test_private_history_only_change_and_all_private_questions_still_recompute(self):
        import review_followup as followup
        self.current = data(question())
        self.reopen_current()
        self.save_fixture()
        before = self.commit(["docs/review/links/reopened.jsonl", "data/replay-fixture.json"])
        self.reopen_current(reason="PRIVATE_NEW_REASON")
        self.save_fixture()
        after = self.commit(["docs/review/links/reopened.jsonl", "data/replay-fixture.json"])
        report, output = self.replay(before, after)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["compare"]["affected"]["main"], dict(material=["changes"], paths=[]))
        self.assertEqual(report["counts"]["affected"], 1)
        self.assertEqual(report["packet_count"], 0)
        self.assertEqual(report["coverage"]["public_questions"], [1, 1])
        self.assertEqual(followup.recompute(output), report["compare"])
        self.assertNotIn("PRIVATE_", self.public_text(output))
        # Changed public explanations are also recomputed, beyond file checksums.
        report["counts"]["affected"] = 0
        (output / "report.json").write_text(json.dumps(report), encoding="utf-8")
        sums = json.loads((output / "checksums.json").read_text(encoding="utf-8"))
        sums["report.json"] = followup.digest((output / "report.json").read_bytes())
        (output / "checksums.json").write_text(json.dumps(sums), encoding="utf-8")
        with self.assertRaisesRegex(followup.ReplayError, "recomputed_evidence_mismatch"):
            followup.recompute(output)

    def test_private_history_never_overrides_closed_state_or_removal(self):
        self.reopen_current()
        self.save_fixture()
        before = self.commit(["docs/review/links/reopened.jsonl", "data/replay-fixture.json"])
        self.current["groups"][0][0]["status"] = "confirmed"
        after = self.changed()
        report, _ = self.replay(before, after)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["per_question"]["main"]["eligibility"],
                         dict(available=False, reason="already_reviewed"))
        self.assertEqual(report["counts"]["eligible_affected"], 0)
        self.current = data(question("control", roots=("Example.control",)))
        removed = self.changed(graph=False)
        report, output = self.replay(after, removed, name="removed")
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["removed"], ["main"])
        self.assertEqual(report["per_question"]["main"]["distribution"]["status"], "removed")
        self.assertNotIn("PRIVATE_", self.public_text(output))


class ExternalInputTests(ReplayFixture):
    def test_documentation_examples_in_real_git_do_not_block_plan_or_later_intervals(self):
        import review_followup as followup
        examples = '''-- Documentation example: (include_str "draft-input.txt")
/- Outer (include_str "outer-draft.txt") /- nested (include_str "nested-draft.txt") -/ -/
def documentation := "example: (include_str \\"quoted-draft.txt\\")"
def rawDocumentation := r#"example: (include_str "raw-draft.txt")"#
'''
        self.write("CnLaw/Semantics/Shared/Demo.lean", examples)
        after = self.commit(["CnLaw/Semantics/Shared/Demo.lean"])
        planned = followup.plan(self.repo, self.base, after)
        self.assertEqual(planned["status"], "ready")
        self.assertEqual(planned["external_inputs"]["after"]["literal_files"], [])
        self.assertTrue(planned["external_inputs"]["after"]["reuse_allowed"])
        report, _ = self.replay(self.base, after)
        self.assertEqual(report["status"], "completed")
        self.write("README.md", "An unrelated following interval\n")
        following = self.commit(["README.md"])
        self.calls.clear()
        report, _ = self.replay(after, following, name="following")
        self.assertEqual(report["status"], "skipped")
        self.assertFalse(any(call[2] == "declarations" for call in self.calls))

    def input_baseline(self, *, target="data/included.txt", opaque=False, late=False):
        module = ("CnLaw/Semantics/CivilCommercial/SecuritiesFunds/PublicOffering.lean"
                  if late else "CnLaw/Semantics/Shared/Demo.lean")
        relative = "../" * (len(Path(module).parts) - 1) + target
        term = f'include_str "{relative}"' if opaque else f'(include_str "{relative}")'
        self.write(module, "def included : String := " + term + "\n")
        self.write(target, "before input\n")
        self.save_fixture(input_file=target)
        return self.commit([module, target, "data/replay-fixture.json"])

    def test_data_only_change_cannot_take_zero_build_path(self):
        before = self.input_baseline()
        self.write("data/included.txt", "after input\n")
        after = self.commit(["data/included.txt"])
        report, output = self.replay(before, after)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["compare"]["affected"]["main"]["paths"],
                         [["Example.main", "Example.helper"]])
        self.assertEqual(json.loads((output / "cost.json").read_text())["lean_builds"], 2)
        self.assertNotEqual(report["sides"]["before"]["inputs"]["compile_sha256"],
                            report["sides"]["after"]["inputs"]["compile_sha256"])

    def test_data_and_material_change_cannot_reuse_one_declaration_graph(self):
        before = self.input_baseline()
        self.write("data/included.txt", "after input\n")
        self.current["groups"][0][0]["summary"] = "changed public material"
        self.current = data(*self.current["groups"][0])
        self.save_fixture(input_file="data/included.txt")
        after = self.commit(["data/included.txt", "data/replay-fixture.json"])
        report, output = self.replay(before, after)
        row = report["compare"]["affected"]["main"]
        self.assertTrue(row["material"])
        self.assertEqual(row["paths"], [["Example.main", "Example.helper"]])
        cost = json.loads((output / "cost.json").read_text())
        self.assertEqual((cost["lean_builds"], cost["declaration_reuses"]), (2, 0))

    def test_whitelisted_document_read_by_lean_still_installs_and_builds(self):
        import review_followup as followup
        before = self.input_baseline(target="README.md")
        self.write("README.md", "changed document used by Lean\n")
        after = self.commit(["README.md"])
        planned = followup.plan(self.repo, before, after)
        self.assertTrue(planned["needs_lean"])
        self.assertEqual(planned["relevant_paths"], ["README.md"])
        report, _ = self.replay(before, after)
        self.assertEqual(report["status"], "completed")
        self.assertIn("main", report["compare"]["affected"])
        self.assertEqual(sum(call[2] == "declarations" for call in self.calls), 2)

    def test_external_input_of_late_registered_module_is_hashed_after_derivation(self):
        before = self.input_baseline(late=True)
        self.write("data/included.txt", "after late module input\n")
        after = self.commit(["data/included.txt"])
        report, _ = self.replay(before, after)
        self.assertIn("main", report["compare"]["affected"])
        for side in report["sides"].values():
            self.assertEqual(side["derived"]["paths"], ["CnLaw.lean"])
            self.assertIn("data/included.txt", side["inputs"]["compile"])
        self.assertEqual(sum(call[2] == "declarations" for call in self.calls), 2)

    def test_unread_document_control_still_skips_with_known_literal_input(self):
        import review_followup as followup
        before = self.input_baseline()
        self.write("README.md", "not used by this Lean module\n")
        after = self.commit(["README.md"])
        self.assertFalse(followup.plan(self.repo, before, after)["needs_lean"])
        report, _ = self.replay(before, after)
        self.assertEqual(report["status"], "skipped")
        self.assertFalse(any(call[2] == "declarations" for call in self.calls))

    def test_standalone_verifier_reads_only_excluded_while_module_unmentioned(self):
        import review_followup as followup
        self.write("scripts/norm_verify_witnesses.lean", 'def text := include_str ("README.md")\n')
        before = self.commit(["scripts/norm_verify_witnesses.lean"])
        self.write("README.md", "unrelated document\n")
        after = self.commit(["README.md"])
        report, _ = self.replay(before, after)
        self.assertEqual(report["status"], "skipped")
        self.write("CnLaw/Semantics/Shared/Demo.lean", "-- possible import scripts.«norm_verify_witnesses»\n")
        referenced = self.commit(["CnLaw/Semantics/Shared/Demo.lean"])
        planned = followup.plan(self.repo, after, referenced)
        self.assertFalse(planned["external_inputs"]["after"]["reuse_allowed"])
        report, _ = self.replay(after, referenced, name="mentioned")
        self.assertEqual(report["status"], "completed")
        self.assertEqual(sum(call[2] == "declarations" for call in self.calls), 2)

    def test_opaque_include_uses_all_tracked_inputs_and_disables_reuse(self):
        import review_followup as followup
        before = self.input_baseline(target="README.md", opaque=True)
        self.write("README.md", "after input\n")
        after = self.commit(["README.md"])
        self.assertTrue(followup.plan(self.repo, before, after)["needs_lean"])
        report, _ = self.replay(before, after)
        self.assertIn("main", report["compare"]["affected"])
        inputs = report["sides"]["after"]["inputs"]
        self.assertEqual(inputs["external"]["scope"], "all_tracked")
        self.assertFalse(inputs["external"]["reuse_allowed"])
        self.assertIn("README.md", inputs["compile"])
        self.calls.clear()
        same, _ = self.replay(after, after, name="opaque-same")
        self.assertEqual(same["status"], "completed")
        self.assertEqual(same["compare"]["affected"], {})
        self.assertEqual(sum(call[2] == "declarations" for call in self.calls), 2)

    def test_literal_input_unchanged_allows_one_build_and_pure_sync_zero_builds(self):
        before = self.input_baseline(late=True)
        self.current["groups"][0][0]["summary"] = "changed public material"
        self.current = data(*self.current["groups"][0])
        module = "CnLaw.Semantics.CivilCommercial.SecuritiesFunds.PublicOffering"
        self.save_fixture(input_file="data/included.txt", required_import=module)
        after = self.commit(["data/replay-fixture.json"])
        report, output = self.replay(before, after)
        self.assertEqual(report["status"], "completed")
        self.assertIn("CnLaw.lean", report["sides"]["after"]["derived"]["paths"])
        self.assertIn("data/included.txt", report["sides"]["after"]["inputs"]["compile"])
        cost = json.loads((output / "cost.json").read_text())
        self.assertEqual((cost["lean_builds"], cost["declaration_reuses"]), (1, 1))
        self.write("CnLaw.lean", sync_registry.render_cnlaw_root(self.repo))
        self.write("CnLaw/AxiomAudit.lean", "-- synchronized audit\n#print axioms Example.main\n")
        self.write("docs/STATUS.md", "# synchronized status\n")
        synchronized = self.commit(["CnLaw.lean", "CnLaw/AxiomAudit.lean", "docs/STATUS.md"])
        self.calls.clear()
        report, _ = self.replay(after, synchronized, name="pure-sync")
        self.assertEqual(report["status"], "skipped")
        self.assertFalse(any(call[2] == "declarations" for call in self.calls))

    def test_untracked_literal_external_input_is_incomplete_before_endpoint_execution(self):
        before = self.input_baseline()
        (self.repo / "data/included.txt").unlink()
        after = self.commit(["data/included.txt"])
        report, _ = self.replay(before, after)
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(report["reason"], "external_input_not_tracked")
        self.assertFalse(self.calls)

    def test_both_pins_and_protocols_are_preflighted_before_registry_or_collect(self):
        import review_followup as followup
        for index, name in enumerate(("lean-toolchain", "scripts/review_queue.py")):
            old = (self.repo / name).read_text(encoding="utf-8")
            replacement = ("leanprover/lean4:v4.35.0\n" if name == "lean-toolchain"
                           else old + "\nraise AssertionError('must never import this endpoint')\n")
            self.write(name, replacement)
            after = self.commit([name])
            for reverse in (False, True):
                endpoints = (after, self.base) if reverse else (self.base, after)
                with patch.object(followup, "prepare_endpoint", side_effect=AssertionError("endpoint executed")):
                    report, _ = self.replay(*endpoints, name=f"preflight-{index}-{reverse}")
                self.assertEqual(report["reason"], "incompatible_toolchain" if index == 0 else "incompatible_protocol")
                self.assertFalse(self.calls)
            self.write(name, old)
            self.commit([name])


class InputLexingTests(unittest.TestCase):
    def scan(self, source, *files):
        import review_followup as followup
        return followup.external_inputs({"Sample.lean": source}, ["Sample.lean", *files])

    def test_examples_are_not_reads_but_real_literal_paths_survive(self):
        examples = (
            '-- Documentation example: (include_str "draft-input.txt")\n',
            '/- outer (include_str "draft.txt") /- nested "--" -/ end -/\n',
            r'def text := "example: (include_str \"draft-input.txt\")"' + "\n",
            'def text := r##"example: (include_str "draft-input.txt")"##\n',
            'def c : Char := \'"\'\ndef text := r#"(include_str "draft.txt")"#\n',
            r'def text := transfer"example: (include_str \"draft.txt\")"' + "\n",
            r'def text := Example.r"example: (include_str \"draft.txt\")"' + "\n",
        )
        for example in examples:
            with self.subTest(example=example):
                result = self.scan(example + '(include_str /- path -/ "real.txt")', "real.txt")
                self.assertEqual(result["literal_files"], ["real.txt"])
                self.assertTrue(result["reuse_allowed"])

    def test_unknown_or_unfinished_forms_require_builds_instead_of_guessing(self):
        for source in (
            '(include_str ("prefix" / "file.txt"))',
            's! /- prefix comment -/ "value: {(include_str "file.txt")}"',
            r'(include_str "escaped\u0020path.txt")',
            '(include_str r#"raw-path.txt"#)',
            '/- unfinished (include_str "draft.txt")',
            'def text := "unfinished include_str',
            '`((include_str "quotation-example.txt"))',
        ):
            with self.subTest(source=source):
                result = self.scan(source)
                self.assertEqual(result["scope"], "all_tracked")
                self.assertFalse(result["reuse_allowed"])

    def test_actual_missing_file_is_still_incomplete_after_examples(self):
        import review_followup as followup
        with self.assertRaisesRegex(followup.ReplayError, "external_input_not_tracked"):
            self.scan('-- (include_str "example.txt")\n(include_str "missing.txt")')


class PlatformTests(unittest.TestCase):
    def test_execution_entries_reject_before_starting_processes(self):
        import review_followup as followup
        from types import SimpleNamespace
        for name in ("nt", "posix"):
            with patch.object(followup, "os", SimpleNamespace(name=name)):
                self.assertFalse(followup.execution_supported())  # Also require killpg.
                with patch.object(followup.subprocess, "Popen") as popen:
                    with self.assertRaisesRegex(followup.ReplayError, "unsupported_execution_platform"):
                        followup.command([sys.executable, "-c", "pass"], ".")
                    popen.assert_not_called()
        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(followup, "execution_supported", return_value=False), \
                patch.object(followup.subprocess, "Popen") as popen:
            root = Path(temporary)
            planned = followup.plan(root, "a" * 40, "b" * 40)
            self.assertEqual(planned["reason"], "unsupported_execution_platform")
            report = followup.run_plan(root, planned, root / "report")
            self.assertEqual(report["reason"], "unsupported_execution_platform")
            for args in (["plan", "--before", "a" * 40, "--after", "b" * 40,
                          "--output", str(root / "plan.json")],
                         ["run", "--plan", str(root / "missing.json"), "--output", str(root / "run")]):
                with redirect_stderr(io.StringIO()) as errors:
                    self.assertEqual(followup.main(args), 2)
                self.assertIn("unsupported_execution_platform", errors.getvalue())
            self.assertFalse((root / "plan.json").exists())
            self.assertFalse((root / "run").exists())
            popen.assert_not_called()

    def test_offline_recompute_remains_available_without_execution_support(self):
        import review_followup as followup
        current = data(question())
        sides = [dict(snapshot=snapshot(current, sha, {"Example.main": declaration()}),
                      states={"main": dict(status="open", claimed=False, available=True)},
                      packets=list(exchange.packets(current))) for sha in ("a" * 40, "b" * 40)]
        public = followup.public_result(*sides)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name, snap in zip(("before", "after"), public["pair"]):
                followup.write_json(root / (name + ".json"), dict(format=followup.PUBLIC_SNAPSHOT,
                    purpose="comparison_only", evidence=json.loads(impact.encode(snap)),
                    withheld=public["projections"][name]))
            followup.review_queue.write_bundle(root / "bundle", public["manifest"], public["packets"])
            for name, value in (("comparison", public["comparison"]), ("distribution-inputs", public["context"]),
                                ("anonymous-hints", public["anonymous_hints"])):
                followup.write_json(root / (name + ".json"), value)
            report = {key: public[key] for key in ("per_question", "coverage", "counts", "anonymous_hints", "removed")}
            report.update(format=followup.FORMAT, purpose="human_follow_up", status="completed", reason="compared",
                          before="a" * 40, after="b" * 40, states=public["context"]["states"],
                          compare=public["comparison"], packet_count=len(public["packets"]),
                          evidence_sha256=followup.evidence_identity(
                              public["pair"], public["context"], public["projections"], public))
            followup.write_json(root / "report.json", report)
            followup.write_json(root / "cost.json", dict(wall_seconds=0))
            (root / "summary.md").write_text(followup.summary(report), encoding="utf-8", newline="\n")
            followup.write_json(root / "checksums.json", {
                p.relative_to(root).as_posix(): followup.digest(p.read_bytes())
                for p in root.rglob("*") if p.is_file()})
            with patch.object(followup, "execution_supported", return_value=False), \
                    patch.object(followup.subprocess, "Popen") as popen, redirect_stdout(io.StringIO()):
                self.assertEqual(followup.recompute(root), public["comparison"])
                self.assertEqual(followup.main(["recompute", str(root)]), 0)
                popen.assert_not_called()


class WorkerBoundaryTests(unittest.TestCase):
    def test_failed_command_and_timeout_expose_only_fixed_codes_and_hashes(self):
        import review_followup as followup
        if not followup.execution_supported():
            self.skipTest("timeout/process-group execution requires POSIX; run inside WSL")
        processes, original_popen = [], subprocess.Popen

        def capture(*args, **kwargs):
            process = original_popen(*args, **kwargs)
            processes.append(process)

            def cleanup():
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=5)

            self.addCleanup(cleanup)
            return process

        with tempfile.TemporaryDirectory() as temporary, patch.object(followup.subprocess, "Popen", side_effect=capture):
            for script, timeout, code in (
                ("import sys; sys.stderr.write('PRIVATE_DIAGNOSTIC'); sys.exit(7)", 2, "fixture_failed"),
                ("import time; time.sleep(20)", 0.1, "fixture_timeout"),
            ):
                with self.subTest(code=code), self.assertRaises(followup.ReplayError) as raised:
                    followup.command([sys.executable, "-c", script], temporary,
                                     timeout, stage="fixture")
                self.assertEqual(raised.exception.details["code"], code)
                self.assertRegex(raised.exception.details["log_sha256"], r"^[0-9a-f]{64}$")
                self.assertNotIn("PRIVATE_DIAGNOSTIC", str(raised.exception.details))
                self.assertIsNotNone(processes[-1].poll())

    def test_runtime_lean_version_must_match_the_pinned_toolchain(self):
        import review_followup_worker as worker
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "lean-toolchain").write_text("leanprover/lean4:v4.36.0\n", encoding="utf-8")
            for version, valid in (("Lean (version 4.36.0, fixture)", True),
                                   ("Lean (version 4.35.0, fixture)", False),
                                   ("Lean (version 4.36.0, fixture)\nextra", False)):
                with self.subTest(version=version), patch.object(worker.subprocess, "run") as run:
                    run.return_value = subprocess.CompletedProcess([], 0, stdout=version, stderr="")
                    if valid:
                        self.assertEqual(worker.runtime_version(root), version)
                    else:
                        with self.assertRaises(ValueError):
                            worker.runtime_version(root)

if __name__ == "__main__":
    unittest.main()
