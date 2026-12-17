"""Regression probes for the compiled architecture audit, using isolated fixture modules."""
import os
import json
import re
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODULE = "CnLaw.Semantics.Shared.ArchitectureTestFixture"


ATTRIBUTES_HEADER = "import CnLaw.Kernel.LegalModel.Attributes\n"
FIXTURE_HEADER = ATTRIBUTES_HEADER + """import CnLaw.Semantics.Shared.ActionVocabulary
import CnLaw.Generated.ValidityEvents
"""


class ConformanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(["lake", "build", "CnLawNormVerify.Conformance", "CnLawNormVerify.Discovery", "CnLawNormVerify.Adapter", "CnLaw.Kernel.LegalModel.Attributes", "CnLaw.Kernel.DatedReference"], cwd=ROOT, check=True)
        # The search path belongs to the same pinned workspace throughout the
        # class; each fixture still has its own isolated prefix.
        cls.lean_path = subprocess.check_output(
            ["lake", "env", sys.executable, "-c", "import os; print(os.environ.get('LEAN_PATH', ''))"],
            cwd=ROOT, text=True).strip()

        cls.headers = {}
        cls.catalogs = {}

    @classmethod
    def header_args(cls, imports):
        # Never snapshot fixture bodies, imports of other temporary modules
        # or the audit driver, which must import a new .olean each time.
        if sys.platform != "linux" or os.environ.get("CNLAW_TEST_LEAN_HEADER") != "1":
            return []
        if imports not in (ATTRIBUTES_HEADER, FIXTURE_HEADER,
                           FIXTURE_HEADER + "import CnLaw.Generated.EditionHistory\n"):
            return []
        if imports not in cls.headers:
            directory = cls.enterClassContext(tempfile.TemporaryDirectory())
            header = Path(directory) / "fixture.header"
            subprocess.run(["lean", f"--incr-header-save={header}", "--stdin"],
                           cwd=ROOT, env={**os.environ, "LEAN_PATH": cls.lean_path},
                           check=True, input=imports, text=True, encoding="utf-8")
            cls.headers[imports] = header
        return [f"--incr-load={cls.headers[imports]}"]

    @classmethod
    def catalog_module(cls, literal):
        # Strict and advisory drivers repeatedly elaborate the same list of
        # registered IDs and titles. Only share this exact input, never a
        # model, audit invocation or result.
        if literal not in cls.catalogs:
            root = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
            source = root / "AuditCatalog.lean"
            source.write_text(f"def AuditCatalog.entries : List (String × String) := {literal}\n",
                              encoding="utf-8")
            target = source.with_suffix(".olean")
            subprocess.run(["lean", "--root=" + str(root), "-o", str(target), str(source)],
                           cwd=ROOT, env={**os.environ, "LEAN_PATH": cls.lean_path}, check=True)
            cls.catalogs[literal] = target
        return cls.catalogs[literal]

    def audit(self, body, discover=False, strict_validity=False, extra_modules=(), structures=None, complete_sources=None, new_gate_advisory=False, registered_catalog=None, anti_bypass_advisory=False):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / (MODULE.replace(".", "/") + ".lean")
            source.parent.mkdir(parents=True)
            for entry in (ROOT / ".lake/build/lib/lean/CnLaw").iterdir():
                if entry.name != "Semantics":
                    dest = root / "CnLaw" / entry.name
                    try:
                        dest.symlink_to(entry, target_is_directory=entry.is_dir())
                    except OSError:
                        shutil.copytree(entry, dest) if entry.is_dir() else shutil.copy2(entry, dest)
            action_source = ROOT / ".lake/build/lib/lean/CnLaw/Semantics/Shared/ActionVocabulary.olean"
            action_dest = source.parent / "ActionVocabulary.olean"
            try:
                action_dest.symlink_to(action_source)
            except OSError:
                shutil.copy2(action_source, action_dest)
            # Additional actual Semantics dependencies used by a particular
            # cross-file fixture must share its isolated module root.
            for module in extra_modules:
                rel = Path(*module.split(".")).with_suffix(".olean")
                origin = ROOT / ".lake/build/lib/lean" / rel
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(origin, target)
            user_imports = []
            while body.startswith("import "):
                line, _, body = body.partition("\n")
                user_imports.append(line + "\n")
            imports = FIXTURE_HEADER + "".join(user_imports)
            source.write_text(imports + "open CnLaw\n" + body, encoding="utf-8")
            header_args = [] if extra_modules else self.header_args(imports)
            subprocess.run(["lean", *header_args, "--root=" + tmp, "-o", str(source.with_suffix(".olean")), str(source)],
                           cwd=ROOT, env={**os.environ, "LEAN_PATH": self.lean_path},
                           check=True, capture_output=True, text=True, encoding="utf-8")
            driver = root / "Audit.lean"
            catalog_import = ""
            if registered_catalog is not None and os.environ.get("CNLAW_TEST_LEAN_HEADER") == "1":
                shutil.copy2(self.catalog_module(registered_catalog), root / "AuditCatalog.olean")
                catalog_import = "import AuditCatalog\n"
                registered_catalog = "AuditCatalog.entries"
            driver.write_text("import " + MODULE + "\n" +
                              "import CnLawNormVerify.Discovery\n#eval discoverNormVerify\n" if discover else
                              "import " + MODULE + "\n" +
                              "import CnLawNormVerify.Conformance\n" + catalog_import +
                              f'\n#eval auditSemantics ["{MODULE}"] {json.dumps(str(root.as_posix()))}' + (" true true" if strict_validity else " false false" if structures is not None else "")
                              + (" " + structures if structures is not None else "")
                              + (" " + complete_sources if complete_sources is not None else "")
                              + (" [] [] true" if new_gate_advisory else "")
                              + (f" (registeredCatalog := {registered_catalog})" if registered_catalog is not None else "")
                              + (" (antiBypassAdvisory := true)" if anti_bypass_advisory else "") + "\n", encoding="utf-8")
            env = os.environ.copy()
            env["LEAN_PATH"] = tmp + os.pathsep + self.lean_path
            return subprocess.run(["lean", str(driver)], cwd=ROOT, env=env,
                                  capture_output=True, text=True, encoding="utf-8")

    def test_printed_items_keep_exact_delimiters_and_reject_combined_quotations(self):
        source = """import CnLawNormVerify.Comparison
open NormSemanticsPilot
#guard singlePrintedItem? "（一）例（备注）" == some 1
#guard singlePrintedItem? "(十)例" == some 10
#guard singlePrintedItem? "（十一）例" == some 11
#guard singlePrintedItem? "(九十九)例" == some 99
#guard printedItemOrdinal? "（二）例(九十九)例" == some 2
#guard singlePrintedItem? "（二）例(九十九)例" == none
#guard singlePrintedItem? "(十)例（十一）例" == none
#guard singlePrintedItem? "（一百）例" == none
#guard singlePrintedItem? "（一)例" == none
#guard singlePrintedItem? " （一）例" == none
"""
        subprocess.run(["lean", "--stdin"], cwd=ROOT, input=source, text=True, encoding="utf-8",
                       env={**os.environ, "LEAN_PATH": self.lean_path}, check=True)

    def test_normverify_deferral_is_compiled_request_not_approval(self):
        source = """
namespace DeferralDiscoveryFixture
@[legal_model, norm_verify_defer "manual review required"] def requested : LegalModel Nat :=
  ⟨{ source := ⟨⟨.registered "fixture", "v1", 96, "1"⟩, "fixture quotation"⟩,
     methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }, 1⟩
@[legal_model] def ordinary : LegalModel Nat :=
  ⟨{ source := ⟨⟨.registered "fixture", "v1", 97, "1"⟩, "ordinary quotation"⟩,
     methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }, 2⟩
end DeferralDiscoveryFixture
"""
        result = self.audit(source, discover=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = {r["declaration"].split(".")[-1]: r for r in
                (json.loads(line) for line in result.stdout.splitlines() if line.startswith("{"))
                if r.get("directModel")}
        self.assertEqual(rows["requested"]["normDeferralRequest"], "manual review required")
        self.assertIsNone(rows["ordinary"]["normDeferralRequest"])

    def test_article_identity_new_constructors_and_legacy_pair_gate(self):
        good = """
namespace ArticleIdentityFixture
@[legal_auxiliary "unrelated data pair"] def pair : Nat × Nat := ⟨96, 0⟩
@[legal_model] def ordinaryRule : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 96, "2"⟩, "ordinary"⟩,
     methods := [.literal], conclusion := "ordinary", scopeNote := "fixture" }, 1⟩
@[legal_model] def insertedRule : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", .inserted 91 3, "1"⟩, "inserted"⟩,
     methods := [.literal], conclusion := "inserted", scopeNote := "fixture" }, 2⟩
@[legal_model] def dottedRule : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", .dotted 91 "03", "1"⟩, "dotted"⟩,
     methods := [.literal], conclusion := "dotted", scopeNote := "fixture" }, 3⟩
end ArticleIdentityFixture
"""
        result = self.audit(good, strict_validity=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        records = self.audit(good, discover=True)
        self.assertEqual(records.returncode, 0, records.stdout + records.stderr)
        found = {r["declaration"].split(".")[-1]: (r["article"], r["suffix"])
                 for r in (json.loads(line) for line in records.stdout.splitlines() if line.startswith("{"))
                 if r.get("directModel")}
        self.assertEqual(found, {"ordinaryRule": (96, 0), "insertedRule": (91, 3),
                                 "dottedRule": ("91.03", 0)})
        bad = self.audit(good.replace(' "v1", 96, "2"', ' "v1", ⟨96, 0⟩, "2"'),
                         strict_validity=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("ordinaryRule: use ArticleId.ordinary", bad.stdout)
        bad_inserted = self.audit(good.replace(".inserted 91 3", "⟨91, 3⟩"),
                                  strict_validity=True)
        self.assertNotEqual(bad_inserted.returncode, 0)
        self.assertIn("insertedRule: use ArticleId.ordinary", bad_inserted.stdout)
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit(good.replace('.dotted 91 "03"', '.dotted 91 "3.1"'))
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit(good.replace(".inserted 91 3", ".inserted 91 0"))

    def test_organization_identity_requires_bound_name_owner(self):
        good = """
namespace OrganizationFixture
open CnLaw.Organization
@[legal_model] def organ : OrgId := ⟨"fixture-organ"⟩
@[legal_model] def identity : LegalModel OrgId :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "1"⟩, "Fixture organ, also called A."⟩,
     methods := [.literal], conclusion := "one identity", scopeNote := "fixture only" }, organ⟩
@[legal_model, legal_organization] def names : IdentityNames identity :=
  ⟨["Fixture organ", "A"], by decide, by decide, by decide, false, []⟩
@[legal_model] def matchesActor (actor : OrgId) := actor == organ
@[legal_model] def matchesBinding : LegalModel (OrgId → Bool) :=
  ⟨identity.reading, matchesActor⟩
end OrganizationFixture
"""
        result = self.audit(good, strict_validity=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        discovered = self.audit(good, discover=True)
        self.assertEqual(discovered.returncode, 0, discovered.stdout + discovered.stderr)
        self.assertTrue(any(row.get("kind") == "organization_mapping"
                            for row in (json.loads(line) for line in discovered.stdout.splitlines() if line.startswith("{"))))
        coordinated = good.replace("Fixture organ, also called A.", "Fixture and another organ.")
        coordinated = coordinated.replace('["Fixture organ", "A"]', '["Fixture organ"]')
        coordinated = coordinated.replace("false, []⟩", 'false, [("Fixture organ",["Fixture ","organ"])]⟩')
        result = self.audit(coordinated, strict_validity=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        result = self.audit(coordinated.replace('["Fixture ","organ"]','["Missing ","organ"]'), strict_validity=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("organization mapping requires", result.stdout + result.stderr)
        for body, expected in [
            (good.replace(", legal_organization", ""), "missing source-bound legal_organization"),
            (good.replace('"Fixture organ", "A"', '"not in quote", "A"'), "organization mapping requires"),
            (good.replace("actor == organ", 'actor == (⟨"fixture-organ"⟩ : OrgId)'),
             "raw organization identity/category construction"),
            (good.replace("end OrganizationFixture", """
@[legal_auxiliary "not an owner"] def raw : OrgType := ⟨"new-class"⟩
end OrganizationFixture"""), "raw organization identity/category construction"),
        ]:
            with self.subTest(expected=expected):
                result = self.audit(body, strict_validity=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stdout + result.stderr)
        raw = good.replace("actor == organ", 'actor == (⟨"fixture-organ"⟩ : OrgId)')
        transitional = self.audit(raw, strict_validity=True, new_gate_advisory=True)
        self.assertEqual(transitional.returncode, 0, transitional.stdout + transitional.stderr)
        self.assertIn("REVIEW transition #2074", transitional.stdout)
        old_error = self.audit(raw.replace('"v1", 1, "1"', '"v1", ⟨1,0⟩, "1"'),
                               strict_validity=True, new_gate_advisory=True)
        self.assertNotEqual(old_error.returncode, 0)
        self.assertIn("legacy pair constructor", old_error.stdout)
        duplicate = good.replace("end OrganizationFixture", """
@[legal_model] def copy : OrgId := ⟨"fixture-organ"⟩
@[legal_model] def copyIdentity : LegalModel OrgId := ⟨identity.reading, copy⟩
@[legal_model, legal_organization] def copyNames : IdentityNames copyIdentity :=
  ⟨["Fixture organ"], by decide, by decide, by decide, false, []⟩
end OrganizationFixture""")
        result = self.audit(duplicate)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("organization mapping requires", result.stdout + result.stderr)

    def test_organization_duplicate_across_unrelated_modules(self):
        def owner(namespace):
            return f"""import CnLaw.Kernel.LegalModel.Attributes
open CnLaw CnLaw.Organization
namespace {namespace}
@[legal_model] def organ : OrgId := ⟨"same-identity"⟩
@[legal_model] def identity : LegalModel OrgId :=
  ⟨{{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "1"⟩, "Organ"⟩,
      methods := [.literal], conclusion := "identity", scopeNote := "fixture" }}, organ⟩
@[legal_model, legal_organization] def names : IdentityNames identity :=
  ⟨["Organ"], by decide, by decide, by decide, false, []⟩
end {namespace}
"""
        left, right = "CnLaw.Semantics.Shared.OrgOwnerA", "CnLaw.Semantics.Shared.OrgOwnerB"
        results = self.audit_edition_cases([(left, owner("OrgOwnerA")), (right, owner("OrgOwnerB"))],
                                            [([left], False), ([right], False)])
        for result in results:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("duplicate organization key", result.stdout + result.stderr)

    def test_registered_organization_names_require_reused_typed_roles(self):
        owner = "CnLaw.Semantics.Shared.KnownOrganization"
        consumer = "CnLaw.Semantics.Shared.OrganizationConsumer"
        owner_body = """import CnLaw.Kernel.LegalModel.Attributes
open CnLaw CnLaw.Organization
namespace KnownOrganization
@[legal_model] def organ : OrgId := ⟨"canonical-identity"⟩
@[legal_model] def identity : LegalModel OrgId :=
  ⟨{ source := ⟨⟨.pending "a" "Fixture A", "v1", 1, "1"⟩, "Named institution"⟩,
     methods := [.literal], conclusion := "identity", scopeNote := "fixture" }, organ⟩
@[legal_model, legal_organization] def names : IdentityNames identity :=
  ⟨["Named institution"], by decide, by decide, by decide, false, []⟩
end KnownOrganization
"""
        consumer_body = f"""import {owner}
open CnLaw CnLaw.Organization
namespace OrganizationConsumer
@[legal_model, legal_non_action] inductive Actor where | named deriving DecidableEq
@[legal_model] def actors : LegalModel (List Actor) :=
  ⟨{{ source := ⟨⟨.pending "b" "Fixture B", "v2", 2, "1"⟩, "Named institution"⟩,
     methods := [.literal], conclusion := "actor", scopeNote := "fixture" }}, [.named]⟩
@[legal_model] def labels : LegalModel.EnumerationMapping actors :=
  ⟨[("Named institution",[.named])], by decide, by decide, by decide, by decide⟩
"""
        good = """@[legal_model, legal_organization_use] def uses : OrganizationReferences labels :=
  ⟨fun | .named => some (.organization KnownOrganization.organ)⟩
"""
        for adapter, passes in [("",False),(good,True),
                                (good.replace("some (.organization KnownOrganization.organ)","none"),False)]:
            with self.subTest(adapter=adapter):
                result = self.audit_edition_modules([(owner,owner_body),(consumer,consumer_body+adapter+"end OrganizationConsumer")],[consumer])
                if passes:
                    self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                else:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn("requires a source-bound legal_organization_use",result.stdout+result.stderr)
        # A new edition can legitimately name the same canonical identity by
        # explicit projection. It does not maintain another raw string key.
        reuse = consumer_body[:consumer_body.index("@[legal_model, legal_non_action]")]+"""
@[legal_model] def reused : LegalModel OrgId :=
  ⟨{ source := ⟨⟨.pending "b" "Fixture B", "v2", 2, "1"⟩, "Named institution"⟩,
     methods := [.literal], conclusion := "same legal identity", scopeNote := "fixture" }, KnownOrganization.identity.expected⟩
@[legal_model, legal_organization] def reusedNames : IdentityNames reused :=
  ⟨["Named institution"], by decide, by decide, by decide, false, []⟩
end OrganizationConsumer
"""
        result = self.audit_edition_modules([(owner,owner_body),(consumer,reuse)],[consumer])
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        # A new key cannot evade the existing concrete name registration.
        duplicate = consumer_body[:consumer_body.index("@[legal_model, legal_non_action]")]+"""
@[legal_model] def duplicate : OrgId := ⟨"different-key"⟩
@[legal_model] def duplicateIdentity : LegalModel OrgId :=
  ⟨{ source := ⟨⟨.pending "b" "Fixture B", "v2", 2, "1"⟩, "Named institution"⟩,
     methods := [.literal], conclusion := "identity", scopeNote := "fixture" }, duplicate⟩
@[legal_model, legal_organization] def duplicateNames : IdentityNames duplicateIdentity :=
  ⟨["Named institution"], by decide, by decide, by decide, false, []⟩
"""
        result = self.audit_edition_modules([(owner,owner_body),(consumer,duplicate+"end OrganizationConsumer")],[consumer])
        self.assertNotEqual(result.returncode,0)
        self.assertIn("registered organization name",result.stdout+result.stderr)
        distinction = """@[legal_model] def distinction : LegalModel (OrgId × OrgId) :=
  ⟨{ source := ⟨⟨.pending "b" "Fixture B", "v2", 3, "1"⟩, "Two distinct same-named institutions in separate jurisdictions"⟩,
     methods := [.literal], conclusion := "distinct identities", scopeNote := "synthetic separate territories" },
    (KnownOrganization.organ,duplicate)⟩
@[legal_model, legal_organization_distinction] def difference : IdentityDistinction distinction := ⟨by decide⟩
"""
        result = self.audit_edition_modules([(owner,owner_body),(consumer,duplicate+distinction+"end OrganizationConsumer")],[consumer])
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_shared_requires_classification_and_bound_models(self):
        result = self.audit('''
namespace Probe
def unbound : Nat := 3
@[legal_auxiliary "pure arithmetic"] def helper (x : Nat) := x + 1
@[legal_model] def markedButUnbound : Nat := 7
private def privateUnbound : Nat := 8
end Probe
''')
        self.assertNotEqual(result.returncode, 0)
        for message in ("Probe.unbound: unclassified", "Probe.markedButUnbound: no complete",
                        "privateUnbound: unclassified", "REVIEW auxiliary Probe.helper"):
            self.assertIn(message, result.stdout)

    def test_pending_source_and_pure_helper(self):
        result = self.audit('''
namespace Probe
@[legal_auxiliary "pure arithmetic"] def helper (x : Nat) := x + 1
@[legal_source] def pendingSource : LawSource.SourceText :=
  ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "Synthetic text"⟩
end Probe
''')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_complete_model_and_missing_reading(self):
        body = """
namespace Probe
@[legal_model] def threshold : Nat := 3
@[legal_model] def binding : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "Synthetic text"⟩
     methods := [.literal]
     conclusion := "Synthetic threshold"
     scopeNote := "Synthetic scope" }, threshold⟩
end Probe
"""
        good = self.audit(body)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        bad = self.audit(body.replace('conclusion := "Synthetic threshold"', 'conclusion := ""'))
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("incomplete interpretation/source", bad.stdout)

    def test_enumeration_requires_exact_source_bound_mapping(self):
        body = """
namespace Probe
@[legal_model] def listed : List Nat := [1, 2]
@[legal_model] def binding : LegalModel (List Nat) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "one and two"⟩
     methods := [.literal]
     conclusion := "Two enumerated values"
     scopeNote := "Synthetic scope" }, listed⟩
"""
        mapping = """
@[legal_model] def completeMap : LegalModel.EnumerationMapping binding :=
  { entries := [("one", [1]), ("two", [2])]
    termsPresent := by decide
    distinctTerms := by decide
    distinctValues := by decide
    complete := by decide }
"""
        good = self.audit(body + mapping + "end Probe")
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        absent = self.audit(body + "end Probe")
        self.assertNotEqual(absent.returncode, 0)
        self.assertIn("missing complete EnumerationMapping", absent.stdout)
        alias = self.audit(body.replace("@[legal_model] def binding : LegalModel (List Nat) :=",
            '@[legal_auxiliary "type alias"] abbrev Values := List Nat\n@[legal_model] def binding : LegalModel Values :=') + "end Probe")
        self.assertNotEqual(alias.returncode, 0)
        self.assertIn("missing complete EnumerationMapping", alias.stdout)
        wrong = self.audit(body + mapping.replace('"two"', '"three"') + "end Probe")
        self.assertNotEqual(wrong.returncode, 0)
        self.assertIn("canonical terms missing from model quotation", wrong.stdout)
        # The Lean kernel rejects a partial table before the architecture audit.
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit(body + mapping.replace(', ("two", [2])', '') + "end Probe")
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit(body + mapping.replace('("two", [2])', '("two", [1])') + "end Probe")
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit(body.replace("[1, 2]", "[1, 1]") + mapping.replace('("two", [2])', '("two", [1])') + "end Probe")
        wrong_model = body + """
@[legal_model] def secondBinding : LegalModel (List Nat) :=
  ⟨binding.reading, [1, 2]⟩
"""
        wrong = self.audit(wrong_model + mapping + "end Probe")
        self.assertNotEqual(wrong.returncode, 0)
        self.assertIn("Probe.secondBinding: missing complete EnumerationMapping", wrong.stdout)

    def test_mapping_support_must_be_same_law_and_edition(self):
        body = """
@[legal_model] def binding : LegalModel (List Nat) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "heading"⟩
     methods := [.literal]
     conclusion := "The item is in a supporting paragraph"
     scopeNote := "Synthetic scope"
     supporting := [⟨⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "2"⟩,
       "one"⟩, .relatedProvision, "item paragraph"⟩] }, [1]⟩
@[legal_model] def mapping : LegalModel.EnumerationMapping binding :=
  { entries := [("one", [1])]
    termsPresent := by decide
    distinctTerms := by decide
    distinctValues := by decide
    complete := by decide }
"""
        good = self.audit(body)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        bad = self.audit(body.replace('"2020-01-01", (.ordinary 1), "2"', '"2019-01-01", (.ordinary 1), "2"'))
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("canonical terms missing", bad.stdout)

    def test_inductive_constructors_require_source_bound_slices(self):
        body = """
namespace Probe
@[legal_model, legal_non_action] inductive Office where | first | second | outside
  deriving DecidableEq
@[legal_model] def binding : LegalModel (List Office) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "first and second"⟩
     methods := [.literal]
     conclusion := "Two enumerated offices"
     scopeNote := "Synthetic scope" }, [.first,.second]⟩
@[legal_model] def mapping : LegalModel.EnumerationMapping binding :=
  { entries := [("first", [.first]), ("second", [.second])]
    termsPresent := by decide
    distinctTerms := by decide
    distinctValues := by decide
    complete := by decide }
"""
        outside = 'attribute [legal_auxiliary "outside the statutory list"] Office.outside\n'
        good = self.audit(body + outside + "end Probe")
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        bad = self.audit(body + "end Probe")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("Office.outside: missing source-bound enumeration constructor mapping", bad.stdout)
        bad = self.audit(body.replace(" | outside", " | outside | fourth") + outside + "end Probe")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("Office.fourth: missing source-bound enumeration constructor mapping", bad.stdout)
        bad = self.audit(body + outside + 'attribute [legal_auxiliary "not statutory"] Office.first\nend Probe')
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("Office.first: mapped statutory constructor cannot be auxiliary", bad.stdout)

    def test_action_roles_require_interpretation_bound_shared_adapter(self):
        body = """
@[legal_model, legal_action] inductive Verb where | decide | approve deriving DecidableEq
@[legal_model] def binding : LegalModel (List Verb) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "decide and approve"⟩
     methods := [.literal], conclusion := "Two distinct actions", scopeNote := "Synthetic scope" }, [.decide,.approve]⟩
@[legal_model] def mapping : LegalModel.EnumerationMapping binding :=
  { entries := [("decide", [.decide]), ("approve", [.approve])]
    termsPresent := by decide
    distinctTerms := by decide
    distinctValues := by decide
    complete := by decide }
"""
        adapter = """
@[legal_model] def concepts : LegalModel (Verb → List CnLaw.Semantics.Shared.ActionVocabulary.Action) :=
  ⟨binding.reading, fun | .decide => [.decide] | .approve => [.approve]⟩
"""
        good = self.audit(body + adapter)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        missing = self.audit(body)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("missing unique source-bound Shared action adapter", missing.stdout)
        empty = self.audit(body + adapter.replace("| .approve => [.approve]", "| .approve => []"))
        self.assertNotEqual(empty.returncode, 0)
        self.assertIn("unmapped shared action value", empty.stdout)
        wrong_law_adapter = adapter.replace("binding.reading,", """{ binding.reading with
    source := ⟨⟨.pending "other" "Other law", "2030-01-01", (.ordinary 2), "1"⟩, "unrelated"⟩ },""")
        wrong_law = self.audit(body + wrong_law_adapter)
        self.assertNotEqual(wrong_law.returncode, 0)
        self.assertIn("lacks exact source", wrong_law.stdout)
        wrong_version_adapter = adapter.replace("binding.reading,", """{ binding.reading with
    source := { binding.reading.source with
      provision := { binding.reading.source.provision with edition := "2030-01-01" } } },""")
        wrong_version = self.audit(body + wrong_version_adapter)
        self.assertNotEqual(wrong_version.returncode, 0)
        self.assertIn("lacks exact source", wrong_version.stdout)
        with_history = wrong_version_adapter.replace('edition := "2030-01-01" } } },',
          'edition := "2030-01-01" } }, supporting := [⟨binding.reading.source, .historicalText, "retained action"⟩] },')
        good_history = self.audit(body + with_history)
        self.assertEqual(good_history.returncode, 0, good_history.stdout + good_history.stderr)
        unclassified = self.audit(body.replace(", legal_action", ""))
        self.assertNotEqual(unclassified.returncode, 0)
        self.assertIn("choose exactly one legal_action or legal_non_action", unclassified.stdout)

    def test_nested_enum_pair_mapping_must_preserve_association(self):
        body = """
@[legal_model, legal_non_action] inductive Seat where | chair | deputy deriving DecidableEq
@[legal_model, legal_non_action] inductive Count where | one | several deriving DecidableEq
@[legal_model] def binding : LegalModel (List (Seat × Count)) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "chair and deputies"⟩
     methods := [.literal], conclusion := "paired values", scopeNote := "synthetic" }, [(.chair,.one),(.deputy,.several)]⟩
@[legal_model] def mapping : LegalModel.EnumerationMapping binding :=
  { entries := [("chair", [(.chair,.one)]), ("deputies", [(.deputy,.several)])]
    termsPresent := by decide
    distinctTerms := by decide
    distinctValues := by decide
    complete := by decide }
"""
        good = self.audit(body)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        bad = self.audit(body.replace("| several deriving", "| several | unknown deriving"))
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("Count.unknown: missing source-bound enumeration constructor mapping", bad.stdout)
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit(body.replace('("chair", [(.chair,.one)]), ("deputies", [(.deputy,.several)])',
                                    '("chair", [(.chair,.several)]), ("deputies", [(.deputy,.one)])'))

    def test_payload_constructor_heads_require_explicit_slice(self):
        body = """
@[legal_model, legal_non_action] inductive Office where | appointed (level : Nat) | elected
  deriving DecidableEq
@[legal_model] def binding : LegalModel (List Office) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "appointed and elected"⟩
     methods := [.literal], conclusion := "two cases", scopeNote := "synthetic" }, [.appointed 1,.elected]⟩
@[legal_model] def mapping : LegalModel.EnumerationMapping binding :=
  { entries := [("appointed", [.appointed 1]), ("elected", [.elected])]
    termsPresent := by decide
    distinctTerms := by decide
    distinctValues := by decide
    complete := by decide }
"""
        good = self.audit(body)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        bad = self.audit(body.replace("| elected", "| elected | removed (level : Nat)"))
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("Office.removed: missing source-bound enumeration constructor mapping", bad.stdout)

    def test_discovery_retains_every_source_and_model_across_batch_boundaries(self):
        body = "".join(f"""
@[legal_source] def evidence{i} : LawSource.SourceText :=
  ⟨⟨.registered "fixture", "v1", (.ordinary {i}), "1"⟩, "quote {i}"⟩
@[legal_model] def reading{i} : LegalModel Nat :=
  ⟨{{ source := evidence{i}, methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }}, {i}⟩
""" for i in range(1, 66))
        result = self.audit(body, discover=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        for kind, prefix in (("source", "evidence"), ("value", "reading")):
            self.assertCountEqual(
                [(row["declaration"], row["quotation"]) for row in rows if row["kind"] == kind],
                [(f"{prefix}{i}", f"quote {i}") for i in range(1, 66)],
            )

    def test_discovery_recognizes_aliased_model_and_mapping(self):
        body = """
@[legal_auxiliary "type alias"] abbrev Values := List Nat
@[legal_auxiliary "model alias"] abbrev Model := LegalModel Values
@[legal_model] def binding : Model :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "one"⟩
     methods := [.literal]
     conclusion := "One value"
     scopeNote := "Synthetic scope" }, [1]⟩
@[legal_auxiliary "inner type alias"] abbrev MyNat := Nat
@[legal_model] def innerAlias : LegalModel (List MyNat) := ⟨binding.reading, binding.expected⟩
@[legal_auxiliary "mapping alias"] abbrev Mapping := LegalModel.EnumerationMapping binding
@[legal_model] def mapping : Mapping :=
  { entries := [("one", [1])]
    termsPresent := by decide
    distinctTerms := by decide
    distinctValues := by decide
    complete := by decide }
"""
        result = self.audit(body, discover=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        import json
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        row = next(row for row in rows if row["declaration"] == "binding" and row["kind"] == "scope")
        self.assertEqual(row["enumerationMappings"], ["mapping"])
        alias = next(r for r in rows if r["declaration"] == "innerAlias" and r["kind"] == "scope")
        self.assertEqual(alias["meaningType"], row["meaningType"])

    def test_review_projection_has_distinct_classification_and_still_bound(self):
        body = """
@[legal_model] def binding : LegalModel (List Nat) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "one"⟩
     methods := [.literal], conclusion := "one", scopeNote := "synthetic" }, [1]⟩
@[legal_model] def mapping : LegalModel.EnumerationMapping binding :=
  { entries := [("one", [1])], termsPresent := by decide, distinctTerms := by decide
    distinctValues := by decide, complete := by decide }
@[norm_projection]
def projection : LegalModel.EnumerationProjection binding :=
  { relation := .authority, paragraphRelations := [.authority], actor := "actor", prerequisites := []
    decode := fun _ => some [1] }
"""
        good = self.audit(body)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        discovered = self.audit(body, discover=True)
        self.assertEqual(discovered.returncode, 0, discovered.stdout + discovered.stderr)
        import json
        rows = [json.loads(line) for line in discovered.stdout.splitlines()]
        row = next(row for row in rows if row["declaration"] == "binding" and row["kind"] == "scope")
        self.assertEqual(row["enumerationProjections"], ["projection"])
        wrong = self.audit(body.replace('@[norm_projection]', '@[legal_model]'))
        self.assertNotEqual(wrong.returncode, 0)
        self.assertIn("review projection must use norm_projection, not legal_model", wrong.stdout)
        wrong_aux = self.audit(body.replace('@[norm_projection]', '@[legal_auxiliary "not a legal rule"]'))
        self.assertNotEqual(wrong_aux.returncode, 0)
        self.assertIn("incompatible classification", wrong_aux.stdout)
        alias = body.replace('@[norm_projection]\ndef projection : LegalModel.EnumerationProjection binding',
                             '@[legal_auxiliary "abbreviation only"] abbrev ProjectionAlias := LegalModel.EnumerationProjection binding\n@[norm_projection]\ndef projection : ProjectionAlias')
        valid_alias = self.audit(alias)
        self.assertEqual(valid_alias.returncode, 0, valid_alias.stdout + valid_alias.stderr)
        wrong_alias = self.audit(alias.replace('@[norm_projection]', '@[legal_auxiliary "wrong marker"]'))
        self.assertNotEqual(wrong_alias.returncode, 0)
        self.assertIn("incompatible classification", wrong_alias.stdout)
        # A reference occurring only in an auxiliary mutation cannot satisfy
        # the legal-model source association requirement.
        smuggled = body.replace('@[norm_projection]', '@[legal_model] def syntheticOnly : Nat := 123\n@[norm_projection]')
        smuggled = smuggled.replace('decode := fun _ => some [1] }',
            'decode := fun _ => some [1]\n    variants := [(fun s => if syntheticOnly == 123 then s else "wrong", some true)] }')
        rejected = self.audit(smuggled)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("syntheticOnly: no complete LegalModel association", rejected.stdout)
        discovery = self.audit(smuggled, discover=True)
        self.assertEqual(discovery.returncode, 0, discovery.stdout + discovery.stderr)
        rows = [json.loads(line) for line in discovery.stdout.splitlines()]
        row = next(row for row in rows if row["declaration"] == "binding" and row["kind"] == "scope")
        self.assertNotIn("syntheticOnly", row["coveredModels"])


    def test_projection_equivalence_requires_real_mutation(self):
        source = """
import CnLawNormVerify.Adapter
open CnLaw CnLawNormVerify
def model : LegalModel (List Nat) :=
  ⟨{ source := ⟨⟨.registered "fixture", "2020-01-01", (.ordinary 1), "1"⟩, "one and two"⟩
     methods := [.literal], conclusion := "synthetic", scopeNote := "synthetic" }, [1,2]⟩
def probeSec : Sec :=
  { id := "fixture1", lawId := "fixture", articleNo := 1, status := .inForce, subs := [("1",.inForce)] }
def probeItem : Item :=
  { loc := ⟨probeSec, "1", some 0⟩
    rules := [{ kind := .power, who := "actor", what := "one and two", quote := "one and two" }] }
def probeSnapshot : Snapshot := { law := "fixture", edition := "2020-01-01", items := [probeItem] }
def projection : LegalModel.EnumerationProjection model :=
  { relation := .authority, paragraphRelations := [.authority], actor := "actor", prerequisites := []
    decode := fun s => if s == "one and two" then some [1,2] else if s == "two and one" then some [2,1] else none
    variants := [(fun s => s.replace "one and two" "two and one", some true)] }
#guard (enumerationProjectionRegressions model projection probeSnapshot).all id
#guard !(enumerationProjectionRegressions model {projection with variants := [(id, some true)]} probeSnapshot).all id
def wrongQuoteSnapshot : Snapshot :=
  { probeSnapshot with items := [{probeItem with rules := probeItem.rules.map (fun r => {r with quote := "wrong quote"})}] }
#guard !(enumerationProjectionRegressions model projection wrongQuoteSnapshot).all id
-- Generic synthetic relationship case: changing pair alignment preserves both
-- marginal sets, but actual changed Norm expression disagrees with the paired model.
def pairModel : LegalModel (List (Nat × Nat)) := ⟨model.reading, [(1,1),(2,2)]⟩
def pairProjection : LegalModel.EnumerationProjection pairModel :=
  { relation := .authority, paragraphRelations := [.authority], actor := "actor", prerequisites := []
    decode := fun s => if s == "one and two" then some [(1,1),(2,2)]
      else if s == "swapped attributes" then some [(1,2),(2,1)] else none
    variants := [(fun _ => "swapped attributes", some false)] }
#guard (enumerationProjectionRegressions pairModel pairProjection probeSnapshot).all id
#guard decide (([(1,1),(2,2)] : List (Nat × Nat)).map Prod.fst |>.Perm ([(1,2),(2,1)].map Prod.fst))
#guard decide (([(1,1),(2,2)] : List (Nat × Nat)).map Prod.snd |>.Perm ([(1,2),(2,1)].map Prod.snd))

"""
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "Projection.lean"
            file.write_text(source, encoding="utf-8")
            result = subprocess.run(["lake", "env", "lean", str(file)], cwd=ROOT,
                                    capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_theorem_statement_must_trace_to_model_or_auxiliary_reason(self):
        orphan = self.audit("theorem orphan : (1 : Nat) = 1 := rfl")
        self.assertNotEqual(orphan.returncode, 0)
        self.assertIn("theorem statement has no bound legal model", orphan.stdout)
        good = self.audit('@[legal_auxiliary "pure arithmetic lemma"] theorem helper : (1 : Nat) = 1 := rfl')
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        model = self.audit("""
@[legal_model] def threshold : Nat := 3
@[legal_model] def binding : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "Synthetic text"⟩
     methods := [.literal]
     conclusion := "Synthetic threshold"
     scopeNote := "Synthetic scope" }, threshold⟩
theorem boundProperty : threshold = 3 := rfl
""")
        self.assertEqual(model.returncode, 0, model.stdout + model.stderr)
        source_only = self.audit("""
@[legal_source] def source : LawSource.SourceText :=
  ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "one"⟩
@[legal_model] def binding : LegalModel Nat :=
  ⟨{ source := source, methods := [.literal], conclusion := "one", scopeNote := "fixture" }, 1⟩
theorem notModel : source.quotation = "one" := rfl
""")
        self.assertNotEqual(source_only.returncode, 0)
        self.assertIn("theorem statement has no bound legal model", source_only.stdout)

    def test_registered_validity_cannot_bypass_canonical_constructor(self):
        text = (ROOT / "CnLaw/Generated/ValidityEvents.lean").read_text(encoding="utf-8")
        names = re.findall(r"^def (review_[A-Za-z0-9_]+) : ReviewedValidity :=", text, re.M)
        self.assertTrue(names)
        # One isolated module per variant, rather than restarting Lean for each
        # registered event. The individual declaration names in the diagnostics
        # are checked below so a single rejection cannot hide missed events.
        self.assertEqual(len(names), len(set(names)))
        variants = {"good": [], "raw": [], "unmarked": [], "wrong_edition": []}
        for name in names:
            ref = "CnLaw.Generated.ValidityEvents." + name
            decl = "bound_" + name
            reading = f'{{ source := {ref}.source, methods := [.literal], conclusion := "reviewed effect", scopeNote := "fixture" }}'
            correct = f'@[legal_model, legal_validity_event] def {decl} : LegalModel TemporalValidity.Directive := LegalModel.validity {reading} {ref} rfl\n'
            raw = f'@[legal_model, legal_validity_event] def {decl} : LegalModel TemporalValidity.Directive := ⟨{reading}, {ref}.expected⟩\n'
            wrong_edition = reading.replace(f"{ref}.source,", f'{{ {ref}.source with provision := {{ {ref}.source.provision with edition := "unregistered-edition" }} }},')
            variants["good"].append(correct)
            variants["raw"].append(raw)
            variants["unmarked"].append(correct.replace(", legal_validity_event", ""))
            variants["wrong_edition"].append(raw.replace(reading, wrong_edition))
        # Keep the Lean workload bounded as the registry grows; do not
        # increase the proof budget or drop cases to accommodate more events.
        for start in range(0, len(names), 64):
            end = start + 64
            good = self.audit("".join(variants["good"][start:end]))
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
            for variant, diagnostic in (
                ("raw", "validity model must use LegalModel.validity"),
                ("unmarked", "registered validity clause requires legal_validity_event"),
                ("wrong_edition", "unregistered validity edition"),
            ):
                result = self.audit("".join(variants[variant][start:end]))
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                for name in names[start:end]:
                    with self.subTest(variant=variant, event=name):
                        self.assertIn(f"bound_{name}: {diagnostic}", result.stdout)

    def test_validity_attribute_cannot_mark_unrelated_helper(self):
        result = self.audit("""
@[legal_model, legal_validity_event] def fakeDate : Nat := 123
@[legal_model] def binding : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture only", "2020-01-01", (.ordinary 1), "1"⟩, "ordinary"⟩
     methods := [.literal], conclusion := "ordinary", scopeNote := "fixture" }, fakeDate⟩
""")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("legal_validity_event requires a directly marked LegalModel", result.stdout)

    def test_deprecated_validity_entrypoint_is_rejected_incrementally(self):
        result = self.audit('import CnLaw.Kernel.DatedReference\n@[legal_auxiliary "fixture"] def old := 1')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("direct import of deprecated module", result.stdout)

    def test_old_advisory_window_does_not_waive_independent_validity_gate(self):
        ordinary = self.audit("def ordinaryOldHelper : Nat := 1", strict_validity=True)
        self.assertEqual(ordinary.returncode, 0, ordinary.stdout + ordinary.stderr)
        self.assertIn("unclassified authored declaration", ordinary.stdout)
        missing = self.audit("""
@[legal_source] def missingEdition : LawSource.SourceText :=
  ⟨⟨.pending "fixture" "Fixture only", "", (.ordinary 1), "1"⟩, "Synthetic text"⟩
""", strict_validity=True)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("independent edition/validity", missing.stdout)
        old_import = self.audit('import CnLaw.Kernel.DatedReference\n@[legal_auxiliary "fixture"] def old := 1', strict_validity=True)
        self.assertNotEqual(old_import.returncode, 0)
        self.assertIn("direct import of deprecated module", old_import.stdout)
        generated = (ROOT / "CnLaw/Generated/ValidityEvents.lean").read_text(encoding="utf-8")
        name = re.search(r"^def (review_[A-Za-z0-9_]+) : ReviewedValidity :=", generated, re.M).group(1)
        bad = self.audit(f"""
@[legal_model] def incomplete : LegalModel Nat :=
  ⟨{{ source := CnLaw.Generated.ValidityEvents.{name}.source, methods := [.literal], conclusion := "", scopeNote := "fixture" }}, 123⟩
""", strict_validity=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("validity model has incomplete interpretation/source", bad.stdout)
        unclassified = self.audit(f"""
def unclassified : LegalModel Nat :=
  ⟨{{ source := CnLaw.Generated.ValidityEvents.{name}.source, methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }}, 123⟩
""", strict_validity=True)
        self.assertNotEqual(unclassified.returncode, 0)
        self.assertIn("unclassified direct legal model", unclassified.stdout)
        conflicting = self.audit("""
@[legal_model, legal_source] def missingEdition : LawSource.SourceText :=
  ⟨⟨.pending "fixture" "Fixture only", "", (.ordinary 1), "1"⟩, "Synthetic text"⟩
""", strict_validity=True)
        self.assertNotEqual(conflicting.returncode, 0)
        self.assertIn("missing or unregistered explicit edition", conflicting.stdout)

    def audit_edition_modules(self, sources, changed, advisory=False):
        return self.audit_edition_cases(sources, [(changed, advisory)])[0]

    def audit_edition_cases(self, sources, cases):
        """Compile identical fixture sources once, then audit each change set
        in a separate fresh Lean process. Never reuse compiled mutated sources."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "CnLaw").mkdir()
            for entry in (ROOT / ".lake/build/lib/lean/CnLaw").iterdir():
                if entry.name != "Semantics":
                    dest = root / "CnLaw" / entry.name
                    try:
                        dest.symlink_to(entry, target_is_directory=entry.is_dir())
                    except OSError:
                        shutil.copytree(entry, dest) if entry.is_dir() else shutil.copy2(entry, dest)
            dest = root / "CnLaw/Semantics/Shared/ActionVocabulary.olean"
            dest.parent.mkdir(parents=True)
            shutil.copy2(ROOT / ".lake/build/lib/lean/CnLaw/Semantics/Shared/ActionVocabulary.olean", dest)
            env = os.environ.copy()
            env["LEAN_PATH"] = tmp + os.pathsep + self.lean_path
            for module, body in sources:
                path = root.joinpath(*module.split(".")).with_suffix(".lean")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(body, encoding="utf-8")
                header = self.header_args(ATTRIBUTES_HEADER) if body.startswith(ATTRIBUTES_HEADER + "open ") else []
                compiled = subprocess.run(["lean", *header, "--root=" + tmp, "-o", str(path.with_suffix(".olean")), str(path)],
                                          cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            results = []
            for index, (changed, advisory) in enumerate(cases):
                driver = root / f"Audit{index}.lean"
                driver.write_text("".join(f"import {name}\n" for name, _ in sources) +
                    "import CnLawNormVerify.Conformance\n" +
                    f"#eval auditSemantics {json.dumps(changed)} {json.dumps(root.as_posix())}" +
                    (" true true" if advisory else "") + "\n", encoding="utf-8")
                results.append(subprocess.run(["lean", str(driver)], cwd=ROOT, env=env,
                                              capture_output=True, text=True, encoding="utf-8"))
            return results

    def edition_family_fixture(self):
        def central(namespace, law):
            return f"""
import CnLaw.Kernel.LegalModel.Attributes
open CnLaw
namespace {namespace}
inductive Version where | earlier | later deriving DecidableEq
@[legal_edition_family]
def family : Edition.Family Version :=
  ⟨"{law}", [(.earlier, ⟨⟨"{law}", "earlier"⟩, "Fixture law"⟩), (.later, ⟨⟨"{law}", "later"⟩, "Fixture law"⟩)],
   by decide, by decide, by decide, by decide, []⟩
end {namespace}
""".lstrip()
        def topic(module, namespace, law):
            return f"""
import {module}
open CnLaw {namespace}
@[legal_auxiliary "verified slice"]
abbrev Scoped := Edition.Selection [Version.earlier]
@[legal_auxiliary "selected evidence"]
def selected : Scoped := ⟨.earlier, by decide⟩
@[legal_model] def rule : LegalModel Nat :=
  ⟨{{ source := LawSource.SourceText.fromFamily family Version.earlier (.ordinary 1) "1" "fixture",
     methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }},
   if selected.val = Version.earlier then 1 else 2⟩
""".lstrip()
        one = "CnLaw.Semantics.EditionFixture.One.Editions"
        two = "CnLaw.Semantics.EditionFixture.Two.Editions"
        t1 = "CnLaw.Semantics.EditionFixture.One.Topic"
        t2 = "CnLaw.Semantics.EditionFixture.One.OtherTopic"
        # Two topics import exactly one common family; different law with the
        # same constructor/type names remains separate.
        source = [(one, central("FixtureOne", "fixture_a")),
                  (two, central("FixtureTwo", "fixture_b")),
                  (t1, topic(one, "FixtureOne", "fixture_a")),
                  (t2, topic(one, "FixtureOne", "fixture_a").replace("Scoped", "ScopedOther").replace("selected", "selectedOther").replace("def rule", "def otherRule"))]
        return central, one, two, t1, t2, source

    def test_central_edition_family_rejects_raw_references(self):
        central, one, two, t1, t2, source = self.edition_family_fixture()
        good = self.audit_edition_modules(source, [one, two, t1, t2])
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        raw = list(source)
        raw[2] = (t1, source[2][1].replace("SourceText.fromFamily family Version.earlier",
            'SourceText.inEdition ⟨"fixture_a", "earlier"⟩'))
        rejected, legacy = self.audit_edition_cases(raw, [([t1], True), ([one], True)])
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("use the centralized edition family", rejected.stdout)
        # The same legacy module is advisory when unchanged, as checked in
        # a separate Lean audit of the identical compiled fixture.
        self.assertEqual(legacy.returncode, 0, legacy.stdout + legacy.stderr)
        raw_provision = list(source)
        raw_provision[2] = (t1, source[2][1].replace(
            'LawSource.SourceText.fromFamily family Version.earlier (.ordinary 1) "1" "fixture"',
            '⟨⟨.registered "fixture_a", "earlier", (.ordinary 1), "1"⟩, "fixture"⟩'))
        rejected = self.audit_edition_modules(raw_provision, [t1], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("use the centralized edition family", rejected.stdout)
        alias = list(raw)
        alias[2] = (t1, raw[2][1].replace('@[legal_model] def rule',
            '@[legal_auxiliary "fixture alias"] def localLawId := "fixture_a"\n@[legal_model] def rule'
        ).replace('⟨"fixture_a", "earlier"⟩', '⟨localLawId, "earlier"⟩'))
        rejected = self.audit_edition_modules(alias, [t1], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("use the centralized edition family", rejected.stdout)

    def test_duplicate_edition_family_owners_are_rejected(self):
        central, one, two, t1, t2, source = self.edition_family_fixture()
        duplicate = list(source)
        duplicate[1] = (two, central("FixtureTwo", "fixture_a"))
        # Both changed, and only the new owner changed against an older owner.
        for rejected in self.audit_edition_cases(duplicate, [([one, two], True), ([two], True)]):
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("one owning module", rejected.stdout)
        raw_owner = [(one, central("FixtureOne", "fixture_a")),
                     (two, """import CnLaw.Kernel.LegalModel.Attributes
open CnLaw
@[legal_auxiliary "parallel raw metadata"] def secondVersion : Edition.Reference := ⟨"fixture_a", "earlier"⟩
""")]
        rejected = self.audit_edition_modules(raw_owner, [two], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("multiple edition owners for instrument fixture_a", rejected.stdout)

    def test_malformed_edition_family_identity_is_rejected(self):
        central, one, two, t1, t2, source = self.edition_family_fixture()
        malformed = [(one, central("FixtureOne", "fixture_a").replace(
            "Edition.Family Version", "Edition.Family (Option Version)").replace(
            "(.earlier,", "(none,").replace("(.later,", "(some .later,"))]
        rejected = self.audit_edition_modules(malformed, [one], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("requires a named identity type", rejected.stdout)
        blank_key = [(one, central("FixtureOne", "fixture_a").replace('"fixture_a", "earlier"', '"fixture_a", ""'))]
        rejected = self.audit_edition_modules(blank_key, [one], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("one owning module", rejected.stdout)
        same_type = [(one, central("FixtureOne", "fixture_a").replace("end FixtureOne", """
@[legal_edition_family]
def otherFamily : Edition.Family Version :=
  ⟨"fixture_b", [(.earlier, ⟨⟨"fixture_b", "earlier"⟩, "Fixture law"⟩)],
   by decide, by decide, by decide, by decide, []⟩
end FixtureOne
"""))]
        rejected = self.audit_edition_modules(same_type, [one], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("one owning module", rejected.stdout)

    def test_edition_family_scope_rejects_removed_and_wrong_editions(self):
        central, one, two, t1, t2, source = self.edition_family_fixture()
        raw = list(source)
        raw[2] = (t1, source[2][1].replace("SourceText.fromFamily family Version.earlier",
            'SourceText.inEdition ⟨"fixture_a", "earlier"⟩'))
        removed = list(raw)
        removed[3] = (t2, source[3][1].replace("SourceText.fromFamily family Version.earlier",
            'SourceText.inEdition ⟨"fixture_a", "earlier"⟩'))
        removed[0] = (one, central("FixtureOne", "fixture_a").replace(
            '(.earlier, ⟨⟨"fixture_a", "earlier"⟩, "Fixture law"⟩), ', ''))
        rejected = self.audit_edition_modules(removed, [one], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("changed Editions owner removed or omitted a bound source edition", rejected.stdout)
        wrong_law = list(source)
        wrong_law[2] = (t1, source[2][1].replace("SourceText.fromFamily family Version.earlier",
            'SourceText.inEdition ⟨"fixture_b", "earlier"⟩'))
        rejected = self.audit_edition_modules(wrong_law, [t1], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("lacks one centralized family for its bound legal source", rejected.stdout)
        wrong_edition = list(source)
        wrong_edition[2] = (t1, source[2][1].replace("SourceText.fromFamily family Version.earlier",
            'SourceText.inEdition ⟨"fixture_a", "unknown"⟩'))
        rejected = self.audit_edition_modules(wrong_edition, [t1], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("unregistered edition for known legal source family", rejected.stdout)

    def test_inline_edition_owner_with_model_and_duplicate(self):
        def standalone(namespace):
            return f"""
import CnLaw.Kernel.LegalModel.Attributes
open CnLaw
namespace {namespace}
inductive Version where | enacted deriving DecidableEq
@[legal_edition_family]
def family : Edition.Family Version :=
  ⟨"fixture_short", [(.enacted, ⟨⟨"fixture_short", "v1"⟩, "Short decision"⟩)],
   by decide, by decide, by decide, by decide, []⟩
@[legal_model] def rule : LegalModel Nat :=
  ⟨{{ source := LawSource.SourceText.fromFamily family .enacted (.ordinary 1) "1" "fixture",
     methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }}, 1⟩
end {namespace}
""".lstrip()
        first = "CnLaw.Semantics.EditionFixture.ShortDecision"
        second = "CnLaw.Semantics.EditionFixture.AnotherTopic"
        good = self.audit_edition_modules([(first, standalone("ShortLaw"))], [first])
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        bad = self.audit_edition_modules([
            (first, standalone("ShortLaw")), (second, standalone("DuplicatedLaw"))],
            [second], advisory=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("one owning module", bad.stdout)
        raw = standalone("ShortLaw").replace(
            "SourceText.fromFamily family .enacted", 'SourceText.inEdition ⟨"fixture_short", "v1"⟩')
        bad = self.audit_edition_modules([(first, raw)], [first], advisory=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("use the centralized edition family", bad.stdout)

    def test_removed_inline_family_still_checks_unchanged_consumer(self):
        owner = "CnLaw.Semantics.EditionFixture.ShortOwner"
        topic = "CnLaw.Semantics.EditionFixture.OldConsumer"
        # The old consumer can still compile after the tagged family is removed;
        # the retained version type by itself no longer establishes legal identity.
        removed = """
import CnLaw.Kernel.LegalModel.Attributes
namespace ShortOwner
inductive Version where | enacted deriving DecidableEq
end ShortOwner
""".lstrip()
        consumer = f"""
import {owner}
open CnLaw ShortOwner
@[legal_auxiliary "legacy slice"] abbrev Scoped := Edition.Selection [Version.enacted]
@[legal_auxiliary "legacy selected input"] def selected : Scoped := ⟨.enacted, by decide⟩
@[legal_model] def rule : LegalModel Nat :=
  ⟨{{ source := LawSource.SourceText.inEdition ⟨"fixture_short", "v1"⟩ (.ordinary 1) "1" "fixture",
     methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }},
   if selected.val = Version.enacted then 1 else 2⟩
""".lstrip()
        bad = self.audit_edition_modules([(owner, removed), (topic, consumer)], [owner], advisory=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("lacks one centralized family for its bound legal source", bad.stdout)

    def test_edition_owner_candidate_discovery_by_attribute_not_filename(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from verification.check_semantics_conformance import edition_owner_candidates
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "CnLaw/Semantics/Fixture"
            directory.mkdir(parents=True)
            (directory / "ShortDecision.lean").write_text(
                "@[legal_edition_family] def family := fixture", encoding="utf-8")
            (directory / "Editions.lean").write_text("-- legacy metadata", encoding="utf-8")
            (directory / "Ordinary.lean").write_text("def ordinary := 3", encoding="utf-8")
            self.assertEqual(edition_owner_candidates(root), {
                "CnLaw.Semantics.Fixture.ShortDecision", "CnLaw.Semantics.Fixture.Editions"})

    def test_edition_identity_and_pinned_evidence_are_independently_checked(self):
        fixture = """
namespace EditionEvidenceFixture
inductive V where | old | new deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  { instrument := "fixture_evidence"
    registered := [(.old, ⟨⟨"fixture_evidence","v1"⟩,"Fixture"⟩),
      (.new, ⟨⟨"fixture_evidence","v2"⟩,"Fixture"⟩)]
    nonempty := by decide
    sameInstrument := by decide
    uniqueKeys := by decide
    uniqueValues := by decide
    pinnedVersions := [(.new, ⟨⟨"fixture_evidence","v2"⟩,
      ⟨"fixture_evidence","pinned","digest",20260701,none⟩⟩)] }
end EditionEvidenceFixture
"""
        # The identity type has no legal_auxiliary tag; it is discovered via its family.
        good = self.audit(fixture, strict_validity=True)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        wrong_key = fixture.replace('(.new, ⟨⟨"fixture_evidence","v2"⟩,\n',
                                    '(.new, ⟨⟨"fixture_evidence","v1"⟩,\n')
        bad = self.audit(wrong_key, strict_validity=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("pinned edition evidence", bad.stdout)
        no_family = fixture.replace("@[legal_edition_family] ", "")
        bad = self.audit(no_family, strict_validity=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("direct Edition.Family must be marked", bad.stdout)

    def test_printed_item_gate_requires_verified_deep_path(self):
        fixture = """
namespace ItemStructureFixture
@[legal_source] def cited : LawSource.SourceText :=
  ⟨⟨.registered "item_fixture","v1",(.ordinary 1),"1.2"⟩,"（二）示例；"⟩
end ItemStructureFixture
"""
        structures = """[⟨⟨"item_fixture","v1"⟩,
          { id := "item_fixture", titleZh := "Fixture", titleEn := "Fixture",
            level := .nationalLaw, enactedDate := "v1", effectiveDate := "e1",
            chinaLawPath := "", expectedStartArticle := 1,
            sections := [⟨"item_fixture#1","item_fixture",1,.inForce,
              [("1",.inForce)],[],"",1,0,[[1,1],[1,2]]⟩] },
          "e1","pinned","pinned"⟩]"""
        good = self.audit(fixture, strict_validity=True, structures=structures)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        for wrong in ("1", "1.1"):
            bad = self.audit(fixture.replace('"1.2"', json.dumps(wrong)),
                             strict_validity=True, structures=structures)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("verified structural path 1.2", bad.stdout)
        # If the independent structure is missing, do not treat its absence as a mismatch.
        unknown = self.audit(fixture.replace('"1.2"', '"1"'), strict_validity=True,
                             structures=structures.replace('"pinned","pinned"', '"wrong","pinned"'))
        self.assertEqual(unknown.returncode, 0, unknown.stdout + unknown.stderr)

    def test_complete_text_evidence_uses_pinned_raw_corpus_not_norm_excerpts(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from verification.check_semantics_conformance import complete_source_rows
        registrations = json.loads((ROOT / "scripts/norm_verify_registrations.json").read_text(encoding="utf-8"))
        source = next(r for r in registrations["sources"] if r["law"] == "cn_01_001")
        rows = complete_source_rows(source)
        exact = [r for r in rows if '(.ordinary 67), "1.9"' in r]
        self.assertEqual(len(exact), 1)
        self.assertIn("（九）在全国人民代表大会闭会期间，根据国务院总理的提名，决定部长、委员会主任、审计长、秘书长的人选；", exact[0])
        self.assertGreater(len(rows), 143)
        missing = dict(source)
        missing.pop("complete_text")
        self.assertEqual(complete_source_rows(missing), [])
        with self.assertRaisesRegex(ValueError, "registered law edition"):
            complete_source_rows(dict(source, edition="2004-03-14"))

    def test_standalone_source_must_be_complete_when_independently_known(self):
        fixture = """
namespace CompleteSourceFixture
@[legal_source] def cited : LawSource.SourceText :=
  ⟨⟨.registered "complete_fixture","v1",(.ordinary 1),"1.2"⟩,"（二）完整示例；"⟩
end CompleteSourceFixture
"""
        structures = """[⟨⟨"complete_fixture","v1"⟩,
          { id := "complete_fixture", titleZh := "Fixture", titleEn := "Fixture",
            level := .nationalLaw, enactedDate := "v1", effectiveDate := "e1",
            chinaLawPath := "", expectedStartArticle := 1,
            sections := [⟨"complete_fixture#1","complete_fixture",1,.inForce,
              [("1",.inForce)],[],"",1,0,[[1,2]]⟩] },
          "e1","pinned","pinned"⟩]"""
        complete = """[⟨⟨⟨.registered "complete_fixture","v1",(.ordinary 1),"1.2"⟩,
                         "（二）完整示例；"⟩,["1"],[[1,2]]⟩]"""
        kwargs = dict(strict_validity=True, structures=structures, complete_sources=complete)
        good = self.audit(fixture, **kwargs)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        excerpt = fixture.replace("完整示例；", "完整示例")
        bad = self.audit(excerpt, **kwargs)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("standalone legal_source must quote the complete", bad.stdout)
        missing = self.audit(excerpt, strict_validity=True, structures=structures, complete_sources="[]")
        self.assertEqual(missing.returncode, 0, missing.stdout + missing.stderr)
        self.assertIn("completeness not verified", missing.stdout)
        inline = """
namespace CompleteSourceFixture
@[legal_model] def cited : LegalModel Nat :=
  ⟨{ source := ⟨⟨.registered "complete_fixture","v1",(.ordinary 1),"1.2"⟩,"（二）完整示例"⟩,
     methods := [.literal], conclusion := "fixture", scopeNote := "fixture excerpt" },1⟩
end CompleteSourceFixture
"""
        accepted = self.audit(inline, **kwargs)
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        self.assertIn("verified source excerpt", accepted.stdout)
        wrong_inline = self.audit(inline.replace("完整示例", "错误示例"), **kwargs)
        self.assertEqual(wrong_inline.returncode, 0, wrong_inline.stdout + wrong_inline.stderr)
        self.assertIn("quotation differs", wrong_inline.stdout)

    def test_source_projection_is_not_a_normative_model_dependency(self):
        fixture = """
namespace SourceCoverageFixture
@[legal_model] def first : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture","v1",(.ordinary 1),"1"⟩,"fixture"⟩,
     methods := [.literal], conclusion := "first", scopeNote := "fixture" },1⟩
@[legal_model] def second : LegalModel Nat :=
  ⟨{ source := first.reading.source, methods := [.literal],
     conclusion := "second", scopeNote := "only source reused" },2⟩
end SourceCoverageFixture
"""
        result = self.audit(fixture, discover=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        second = next(r for r in rows if r["declaration"] == "SourceCoverageFixture.second" and r.get("directModel"))
        self.assertIn("SourceCoverageFixture.second", second["models"])
        self.assertNotIn("SourceCoverageFixture.first", second["models"])

    def test_retained_editions_expand_distinct_sources_without_default_inheritance(self):
        fixture = """
namespace RetainedFixture
inductive V where | old | retained | changed | unknown deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  ⟨"fixture", [(.old, ⟨⟨"fixture","v1"⟩,"Fixture"⟩),
    (.retained, ⟨⟨"fixture","v2"⟩,"Fixture"⟩),
    (.changed, ⟨⟨"fixture","v3"⟩,"Fixture"⟩),
    (.unknown, ⟨⟨"fixture","v4"⟩,"Fixture"⟩)], by decide, by decide, by decide, by decide, []⟩
@[legal_model] def value (n : Nat) := n
@[legal_versioned_model] def versioned :=
  LegalModel.Versioned.fromEditions family value [
    .retained [.old,.retained] 1 "1" "same"
      (fun source => { source := source, methods := [.literal], conclusion := "same", scopeNote := "fixture" }) 1,
    .at .changed 1 "1" "changed"
      (fun source => { source := source, methods := [.literal], conclusion := "changed", scopeNote := "fixture" }) 2]
example : LegalModel.expectedAtEdition? family versioned.rules .old = some 1 ∧
    LegalModel.expectedAtEdition? family versioned.rules .retained = some 1 ∧
    LegalModel.expectedAtEdition? family versioned.rules .changed = some 2 ∧
    LegalModel.expectedAtEdition? family versioned.rules .unknown = none := by decide
end RetainedFixture
"""
        result = self.audit(fixture, discover=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        cases = sorted((r for r in rows if r["declaration"].startswith("RetainedFixture.versioned.case")
                 and r.get("directModel")), key=lambda r: r["declaration"])
        self.assertEqual([r["edition"] for r in cases], ["v1", "v2", "v3"])
        self.assertEqual([r["quotation"] for r in cases], ["same", "same", "changed"])
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit(fixture.replace("[.old,.retained]", "[.old,.old,.retained]"), discover=True)

    def test_versioned_mapping_reuses_only_same_text_and_same_value(self):
        fixture = """
namespace MappingReuseFixture
inductive V where | old | retained | textChanged | valueChanged deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  ⟨"fixture", [(.old, ⟨⟨"fixture","v1"⟩,"Fixture"⟩),
    (.retained, ⟨⟨"fixture","v2"⟩,"Fixture"⟩),
    (.textChanged, ⟨⟨"fixture","v3"⟩,"Fixture"⟩),
    (.valueChanged, ⟨⟨"fixture","v4"⟩,"Fixture"⟩)], by decide, by decide, by decide, by decide, []⟩
@[legal_versioned_model] def group :=
  LegalModel.Versioned.fromEditions family (fun (xs : List Nat) => xs) [
    .retained [.old,.retained] 1 "1" "registered name"
      (fun source => { source := source, methods := [.literal], conclusion := "same", scopeNote := "fixture" }) [1],
    .at .textChanged 1 "1" "new name"
      (fun source => { source := source, methods := [.literal], conclusion := "text changed", scopeNote := "fixture" }) [1],
    .at .valueChanged 1 "1" "registered name"
      (fun source => { source := source, methods := [.literal], conclusion := "value changed", scopeNote := "fixture" }) [2]]
    (namedProjections := [(.old,"first"),(.textChanged,"textVariant"),(.valueChanged,"valueVariant")])
@[legal_model, legal_versioned_mapping group] def mapping : LegalModel.EnumerationMapping first :=
  ⟨[("registered name",[1])],by decide,by decide,by decide,by decide⟩
"""
        missing = self.audit(fixture + "\nend MappingReuseFixture\n", strict_validity=True)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("versioned mapping is missing for changed or unmatched case", missing.stdout)
        complete = fixture + """
@[legal_model] def textMapping : LegalModel.EnumerationMapping textVariant :=
  ⟨[("new name",[1])],by decide,by decide,by decide,by decide⟩
@[legal_model] def valueMapping : LegalModel.EnumerationMapping valueVariant :=
  ⟨[("registered name",[2])],by decide,by decide,by decide,by decide⟩
example : group.case1.sharedMapping.entries = mapping.entries := by decide
end MappingReuseFixture
"""
        result = self.audit(complete, strict_validity=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        discovered = self.audit(complete, discover=True)
        self.assertEqual(discovered.returncode, 0, discovered.stdout + discovered.stderr)
        rows = [json.loads(line) for line in discovered.stdout.splitlines() if line.startswith("{")]
        cases = {r["edition"]:r for r in rows if r.get("directModel") and r.get("edition")}
        self.assertEqual(set(cases), {"v1","v2","v3","v4"})
        self.assertEqual([x["terms"] for x in cases["v2"]["mappedText"]],[["registered name"]])
        self.assertEqual([x["terms"] for x in cases["v3"]["mappedText"]],[["new name"]])

    def test_mapping_default_proofs_reject_missing_and_duplicate_terms(self):
        fixture = """
namespace MappingProofFixture
@[legal_model] def model : LegalModel (List Nat) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "1"⟩, "first second"⟩,
     methods := [.literal], conclusion := "two values", scopeNote := "fixture" }, [1,2]⟩
@[legal_model] def mapping : LegalModel.EnumerationMapping model :=
  { entries := [("first",[1]),("second",[2])] }
end MappingProofFixture
"""
        self.assertEqual(self.audit(fixture, discover=True).returncode, 0)
        for replacement, field in (
            ('[("first",[1])]', "complete"),
            ('[("first",[1]),("first",[2])]', "distinctTerms"),
            ('[("first",[1]),("second",[1])]', "distinctValues"),
            ('[("",[1]),("second",[2])]', "termsPresent"),
        ):
            with self.subTest(field=field):
                invalid = fixture.replace('[("first",[1]),("second",[2])]', replacement)
                with self.assertRaises(subprocess.CalledProcessError) as failed:
                    self.audit(invalid, discover=True)
                self.assertIn(field, failed.exception.stdout + failed.exception.stderr)

    def test_identical_version_cases_must_use_retained(self):
        fixture = """
namespace RedundantCaseFixture
inductive V where | v1 | v2 deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  ⟨"fixture", [(.v1, ⟨⟨"fixture","one"⟩,"Fixture"⟩),
    (.v2, ⟨⟨"fixture","two"⟩,"Fixture"⟩)], by decide, by decide, by decide, by decide, []⟩
@[legal_versioned_model] def group :=
  LegalModel.Versioned.fromEditions family (fun (n : Nat) => n) [
    .at .v1 1 "1" "same"
      (fun source => { source := source, methods := [.literal], conclusion := "same", scopeNote := "fixture" }) 1,
    .at .v2 1 "1" "same"
      (fun source => { source := source, methods := [.literal], conclusion := "same", scopeNote := "fixture" }) 1]
end RedundantCaseFixture
"""
        duplicate = self.audit(fixture, strict_validity=True)
        self.assertNotEqual(duplicate.returncode, 0)
        self.assertIn("use one retained case", duplicate.stdout)
        transitional = self.audit(fixture, strict_validity=True, new_gate_advisory=True)
        self.assertEqual(transitional.returncode, 0, transitional.stdout + transitional.stderr)
        self.assertIn("REVIEW transition #2074", transitional.stdout)
        retained = fixture.replace('.at .v1 1 "1" "same"', '.retained [.v1,.v2] 1 "1" "same"')
        retained = retained.replace(',\n    .at .v2 1 "1" "same"\n      (fun source => { source := source, methods := [.literal], conclusion := "same", scopeNote := "fixture" }) 1', '')
        result = self.audit(retained, strict_validity=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        changed = self.audit(fixture.replace('.at .v2 1 "1" "same"', '.at .v2 1 "1" "changed"'), strict_validity=True)
        self.assertEqual(changed.returncode, 0, changed.stdout + changed.stderr)
        distinct = self.audit(fixture.replace('}) 1]', '}) 2]'), strict_validity=True)
        self.assertEqual(distinct.returncode, 0, distinct.stdout + distinct.stderr)
        reading = self.audit(fixture.replace('scopeNote := "fixture" }) 1]', 'scopeNote := "different evidence" }) 1]'), strict_validity=True)
        self.assertEqual(reading.returncode, 0, reading.stdout + reading.stderr)
        self.assertIn("different readings", reading.stdout)

    def test_versioned_public_alias_uses_edition_key_not_case_index(self):
        fixture = """
namespace NamedProjectionFixture
inductive V where | v1 | v2 | unused deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  ⟨"fixture", [(.v1, ⟨⟨"fixture","one"⟩,"Fixture"⟩),
    (.v2, ⟨⟨"fixture","two"⟩,"Fixture"⟩),
    (.unused, ⟨⟨"fixture","unused"⟩,"Fixture"⟩)], by decide, by decide, by decide, by decide, []⟩
@[legal_versioned_model] def group :=
  LegalModel.Versioned.fromEditions family (fun (n : Nat) => n) [
    .retained [.v2,.v1] 1 "1" "same"
      (fun source => { source := source, methods := [.literal], conclusion := "same", scopeNote := "fixture" }) 1]
    (namedProjections := [(.v1,"published")])
example : published.provision.edition = "one" ∧ group.case0.provision.edition = "two" := by decide
end NamedProjectionFixture
"""
        result = self.audit(fixture, discover=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        invalid = fixture.replace('(.v1,"published")','(.unused,"published")')
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit(invalid, discover=True)
        duplicate = fixture.replace('(.v1,"published")','(.v1,"published"),(.v1,"other")')
        with self.assertRaises(subprocess.CalledProcessError):
            self.audit(duplicate, discover=True)

    def test_versioned_source_projection_is_not_a_normative_model_dependency(self):
        fixture = """
namespace VersionSourceFixture
inductive V where | old | new deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  ⟨"fixture", [(.old, ⟨⟨"fixture","v1"⟩,"Fixture"⟩),
    (.new, ⟨⟨"fixture","v2"⟩,"Fixture"⟩)], by decide, by decide, by decide, by decide, []⟩
@[legal_model] def first : LegalModel Nat :=
  ⟨{source := family.source .old (.ordinary 1) "1" "fixture",
     methods := [.literal], conclusion := "first", scopeNote := "fixture"},1⟩
@[legal_model] def computed (n : Nat) : Nat := n + 1
@[legal_versioned_model] def second :=
  LegalModel.Versioned.fromEditions family computed [
    .at .old (.ordinary 1) "1" "fixture" (fun source => {
      source := source, methods := [.literal], conclusion := "second", scopeNote := "fixture",
      supporting := [⟨first.reading.source,.relatedProvision,"source only"⟩] }) 2,
    .at .new (.ordinary 1) "1" "fixture" (fun source => {
      source := source, methods := [.literal], conclusion := "second", scopeNote := "fixture",
      supporting := [⟨first.reading.source,.historicalText,"source only"⟩] }) 3]
end VersionSourceFixture
"""
        result = self.audit(fixture, discover=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        for name in ("case0", "case1"):
            case = next(r for r in rows if r["declaration"] == "VersionSourceFixture.second."+name and r.get("directModel"))
            self.assertIn("VersionSourceFixture.computed", case["coveredModels"])
            self.assertNotIn("VersionSourceFixture.first", case["coveredModels"])

    def test_real_constitution_item_projection_does_not_use_rule_index(self):
        subprocess.run(["lake", "build", "CnLawNational.N.Constitution.S001",
                        "CnLawNational.S.Constitution.S001", "CnLawNormVerify.Adapter"], cwd=ROOT, check=True)
        body = """
import CnLawNational.N.Constitution.S001
import CnLawNational.S.Constitution.S001
import CnLawNormVerify.Adapter
open CnLaw CnLawNormVerify NormSemanticsPilot
def parent := (CnLawNational.N.Constitution.S001.items.find? (fun i =>
  i.loc.sec.articleId == (.ordinary 67))).get!
def snap : Snapshot := { law := "cn_01_001", edition := "2018-03-11", items := [parent] }
def source : LawSource.SourceText :=
  ⟨⟨.registered "cn_01_001","2018-03-11",(.ordinary 67),"1.9"⟩,
    "（九）在全国人民代表大会闭会期间，根据国务院总理的提名，决定部长、委员会主任、审计长、秘书长的人选；"⟩
#guard (lookup source.provision snap).decode (fun rs => some (rs.map Norm.quote)) == some [source.quotation]
#guard (lookup source.provision {snap with items := [{parent with rules := parent.rules.reverse}]}).decode
  (fun rs => some (rs.map Norm.quote)) == some [source.quotation]
#guard (lookup {source.provision with paragraph := "1.10"} snap).decode
  (fun rs => some (rs.map Norm.quote)) != some [source.quotation]
#guard lookup {source.provision with paragraph := "1.23"} snap == .missingPosition
#guard lookup source.provision {snap with edition := "2004-03-14"} == .unavailableEdition
#guard (match lookup source.provision snap with | .foundThroughParent "1" _ => true | _ => false)
def structureEvidence : SourceStructure :=
  ⟨⟨"cn_01_001","2018-03-11"⟩, CnLawNational.S.Constitution.S001.statute,
    "2018-03-11", CnLawNational.S.Constitution.S001.sha256,
    "0808e92a746bfe0dd73db6df0ad9bb691cd2fd31aea01d2a0c9f974dfda70edf"⟩
#guard expectedSingleItemPath? source [structureEvidence] == some [1,9]
#guard expectedSingleItemPath? {source with provision := {source.provision with paragraph := "1.10"}}
  [structureEvidence] == some [1,9]
#guard expectedSingleItemPath? source [{structureEvidence with actualDigest := "wrong"}] == none

"""
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "ItemProjection.lean"
            file.write_text(body, encoding="utf-8")
            result = subprocess.run(["lake", "env", "lean", str(file)], cwd=ROOT,
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cross_file_raw_source_is_rejected_but_bound_model_or_local_citation_is_not(self):
        fixture = """
import CnLaw.Semantics.Administrative.CivilAirDefense.Liability
namespace CrossSourceFixture
open CnLaw.Semantics.CivilAirDefense
@[legal_model] def bound : LegalModel Nat :=
  ⟨{ source := art22, methods := [.literal], conclusion := "fixture",
     scopeNote := "synthetic test; not a legal conclusion" }, 1⟩
end CrossSourceFixture
""".lstrip()
        imports = ("CnLaw.Semantics.Administrative.CivilAirDefense.Liability",)
        subprocess.run(["lake", "build", *imports], cwd=ROOT, check=True)
        bad = self.audit(fixture, strict_validity=True, extra_modules=imports)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("cross-file legal_source reference", bad.stdout)
        good = self.audit(fixture.replace("art22",
                                           "construction.reading.source"), strict_validity=True, extra_modules=imports)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)

    def test_generated_edition_selection_only_exposes_actual_members(self):
        fixture = """
namespace ScopeMembersFixture
inductive V where | earlier | later deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  ⟨"scope_fixture", [(.earlier, ⟨⟨"scope_fixture","v1"⟩,"Fixture"⟩),
    (.later, ⟨⟨"scope_fixture","v2"⟩,"Fixture"⟩)],
    by decide, by decide, by decide, by decide, []⟩
@[edition_selection] abbrev Scope := Edition.Selection [V.earlier]
@[legal_auxiliary "exercise a proved scope member"] def chosen : Scope := .earlier
example : chosen.val = V.earlier := rfl
end ScopeMembersFixture
"""
        good = self.audit(fixture, strict_validity=True)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        # A separate Lean fixture exercises the actual membership failure;
        # no generated constructor for the unbound later version exists.
        bad = fixture.replace("def chosen : Scope := .earlier",
                              "def chosen : Scope := .later")
        with self.assertRaises(subprocess.CalledProcessError) as rejected:
            self.audit(bad, strict_validity=True)
        self.assertIn("Scope.later", rejected.exception.stdout)

    def test_cross_version_input_requires_unified_model_but_single_version_does_not(self):
        setup = """
namespace EditionInputFixture
inductive V where | old | new deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  ⟨"fixture_version_input", [(.old, ⟨⟨"fixture_version_input","v1"⟩,"Fixture"⟩),
    (.new, ⟨⟨"fixture_version_input","v2"⟩,"Fixture"⟩)],
    by decide, by decide, by decide, by decide, []⟩
def describe (source : LawSource.SourceText) : Interpretation.Reading LawSource.SourceText :=
  { source := source, methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }
"""
        plain = setup + """
@[legal_auxiliary "finite input"] abbrev Scope := Edition.Selection [V.old,V.new]
@[legal_model] def oldStyle : LegalModel (Scope → Nat) :=
  ⟨describe (LawSource.SourceText.fromFamily family .old (.ordinary 1) "1" "fixture"),
    fun e => if e.val == .old then 1 else 2⟩
end EditionInputFixture
"""
        bad = self.audit(plain, strict_validity=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("requires a legal_versioned_model binding", bad.stdout)
        single = plain.replace("[V.old,V.new]", "[V.old]")
        good = self.audit(single, strict_validity=True)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        unified = setup + """
@[legal_versioned_model] def unified :=
  LegalModel.Versioned.fromEditions family (fun (n : Nat) => n) [
    .at .old (.ordinary 1) "1" "fixture" describe 1,
    .at .new (.ordinary 1) "1" "fixture" describe 2]
@[legal_auxiliary "actual modeled slice"] abbrev Scope := Edition.Selection unified.supported
@[legal_model] def bound : LegalModel (Scope → Nat) :=
  ⟨unified.case0.reading, fun e => unified.expectedAt e⟩
end EditionInputFixture
"""
        good = self.audit(unified, strict_validity=True)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        bypass = unified.replace("fun e => unified.expectedAt e", "fun e => if e.val == .old then 1 else 2")
        bad = self.audit(bypass, strict_validity=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("requires a legal_versioned_model binding", bad.stdout)


    def test_versioned_model_discovery_and_registered_split(self):
        # Real registered 2015 Art.3 -> 2023 Arts.3+4 endpoints; payload below
        # is synthetic and tests nested parameter branching, not legislation.
        body = """
import CnLaw.Generated.EditionHistory
namespace VersionedProbe
open CnLaw.Generated.EditionHistory
inductive V where | old | new deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  ⟨editionRef_legislation_law.instrument,
   [(.old, ⟨editionRef_legislation_law_2015, "中华人民共和国立法法"⟩),
    (.new, ⟨editionRef_legislation_law, "中华人民共和国立法法"⟩)],
   by decide, by decide, by decide, by decide, []⟩
@[legal_auxiliary "existing registered change reference"] abbrev split :=
  reviewedChange_legislation_law_2023_amendment_0
@[legal_versioned_model] def unified :=
  LegalModel.Versioned.ofCases family
    (fun (params : Bool × Nat) (scope : Bool) (n : Nat) =>
      if scope then if params.1 then some (decide (n ≥ params.2))
        else some (decide (n > params.2)) else none) [
      ({ source := (split.before[0]'(by decide)).source
         methods := [.literal], conclusion := "synthetic payload", scopeNote := "fixture only" }, (true,2)),
      ({ source := (split.after[1]'(by decide)).source
         methods := [.literal], conclusion := "synthetic payload", scopeNote := "fixture only" }, (false,2))
    ] (lineage := [split])
example : unified.case0.expected true 2 = some true := by decide
example : unified.case1.expected true 2 = some false := by decide
example : unified.case1.expected false 2 = none := by decide
example : unified.supported = [.old,.new] := by decide
end VersionedProbe
""".lstrip()
        good = self.audit(body, strict_validity=True)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        discovered = self.audit(body, discover=True)
        self.assertEqual(discovered.returncode, 0, discovered.stdout + discovered.stderr)
        rows = [json.loads(line) for line in discovered.stdout.splitlines() if line.startswith("{")]
        cases = [r for r in rows if r.get("declaration") in {
            "VersionedProbe.unified.case0", "VersionedProbe.unified.case1"} and r.get("kind") == "value"]
        self.assertEqual({r["edition"] for r in cases}, {"2015-03-15", "2023-03-13"})
        relation = next(r for r in rows if r.get("kind") == "versioned_lineage"
                        and r["declaration"] == "VersionedProbe.unified")
        self.assertEqual(len(relation["changes"]), 1)
        self.assertEqual(len(relation["changes"][0]["before"]), 1)
        self.assertEqual([p["article"] for p in relation["changes"][0]["after"]], [3,4])
        # A handwritten ordinary tag must not silently omit generated case projections.
        partial = body.replace("@[legal_versioned_model]", "@[legal_model]")
        partial = partial.replace("example : unified.case0.expected",
            "@[legal_model] def projection := unified.caseAt 0\nexample : projection.expected")
        partial = "\n".join(line for line in partial.splitlines()
                            if not line.startswith("example : unified.case1."))
        rejected = self.audit(partial, strict_validity=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("every versioned model case requires one", rejected.stdout)
        # The declared Article 3 -> 4 move needs the actual registered edge.
        with self.assertRaises(subprocess.CalledProcessError) as absent:
            self.audit(body.replace("(lineage := [split])", "(lineage := [])"))
        self.assertIn("decide", absent.exception.stdout)
        wrong_quote = body.replace("(split.after[1]'(by decide)).source",
            "{ (split.after[1]'(by decide)).source with quotation := \"wrong quote\" }")
        rejected = self.audit(wrong_quote, strict_validity=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("does not connect exact primary/related source quotations", rejected.stdout)
        same_position_wrong_quote = wrong_quote.replace("split.after[1]", "split.after[0]")
        rejected = self.audit(same_position_wrong_quote, strict_validity=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("does not connect exact primary/related source quotations", rejected.stdout)
        # Change the actual case input: a duplicate version must not elaborate.
        with self.assertRaises(subprocess.CalledProcessError) as duplicate:
            self.audit(body.replace("(split.after[1]'(by decide)).source",
                                    "(split.before[0]'(by decide)).source"))
        self.assertIn("decide", duplicate.exception.stdout)
        # This authentic but unrelated change cannot be attached to the model.
        with self.assertRaises(subprocess.CalledProcessError) as unrelated:
            self.audit(body.replace("(lineage := [split])",
                  "(lineage := [reviewedChange_labor_contract_law_2012_amendment_0])"))
        self.assertIn("decide", unrelated.exception.stdout)

    def test_versioned_lineage_cross_law_merge_is_not_current_rule_or_registered_evidence(self):
        # Synthetic cross-law merge, including a transfer of article number.
        # Both historical origins are represented without becoming active cases.
        body = """
namespace SyntheticMerge
inductive V where | enacted deriving DecidableEq
@[legal_edition_family] def family : Edition.Family V :=
  ⟨"new_law", [(.enacted, ⟨⟨"new_law","v1"⟩,"Synthetic new law"⟩)],
   by decide, by decide, by decide, by decide, []⟩
@[legal_auxiliary "synthetic fixture endpoints"] def oldA : LawSource.PositionedSource :=
  ⟨⟨"old_a","hash-a",(.ordinary 8),[]⟩, ⟨⟨.registered "old_a","a1",(.ordinary 8),"0"⟩,"old A"⟩⟩
@[legal_auxiliary "synthetic fixture endpoints"] def oldB : LawSource.PositionedSource :=
  ⟨⟨"old_b","hash-b",(.ordinary 2),[]⟩, ⟨⟨.registered "old_b","b1",(.ordinary 2),"0"⟩,"old B"⟩⟩
@[legal_auxiliary "synthetic fixture endpoint"] def current : LawSource.PositionedSource :=
  ⟨⟨"new_law","hash-c",(.ordinary 3),[]⟩,
    LawSource.SourceText.fromFamily family .enacted (.ordinary 3) "0" "new combined text"⟩
@[legal_auxiliary "synthetic many-to-one group"] def change : Edition.Change :=
  ⟨[oldA.position,oldB.position], [current.position]⟩
@[legal_auxiliary "synthetic codification event"] def event : Edition.Event :=
  { id := "synthetic-merge", kind := .codification, decided := 20200101, effective := 20210101,
    source := "synthetic only", oldEditions := ["old_a","old_b"], newEditions := ["new_law"],
    changes := [change] }
@[legal_auxiliary "synthetic only, not registered evidence"] def group : LegalModel.ReviewedProvisionChange :=
  ⟨event, change, [oldA,oldB], [current], by decide, rfl, rfl, by decide, by decide⟩
@[legal_auxiliary "synthetic earlier predecessor"] def predecessor : LawSource.PositionedSource :=
  ⟨⟨"older","hash-d",(.ordinary 11),[]⟩, ⟨⟨.registered "older","older-v",(.ordinary 11),"0"⟩,"older"⟩⟩
@[legal_auxiliary "synthetic transfer between historical laws"] def upstreamChange : Edition.Change :=
  ⟨[predecessor.position], [oldA.position]⟩
@[legal_auxiliary "synthetic upstream event"] def upstreamEvent : Edition.Event :=
  { id := "synthetic-upstream", kind := .codification, decided := 20100101, effective := 20110101,
    source := "synthetic only", oldEditions := ["older"], newEditions := ["old_a"],
    changes := [upstreamChange] }
@[legal_auxiliary "synthetic upstream change group"] def upstream : LegalModel.ReviewedProvisionChange :=
  ⟨upstreamEvent, upstreamChange, [predecessor], [oldA], by decide, rfl, rfl, by decide, by decide⟩
@[legal_versioned_model] def merged :=
  LegalModel.Versioned.ofCases family (fun n : Nat => n) [
    ({ source := current.source, methods := [.literal]
       conclusion := "synthetic", scopeNote := "fixture only" }, 1)
  ] (lineage := [upstream,group])
example : merged.supported = [.enacted] := by decide
example : merged.lineage.map (fun c => c.before.map (·.position.article)) =
    [[(.ordinary 11)],[(.ordinary 8),(.ordinary 2)]] := by decide
example : merged.lineage.map (fun c => c.after.map (·.position.article)) =
    [[(.ordinary 8)],[(.ordinary 3)]] := by decide
-- Same-address cases and actual lineage links form a connected group independently of order.
example :
    let aSource := { oldA.source with provision := { oldA.source.provision with edition := "older-a" } }
    let a : LegalModel Unit := ⟨{ source := aSource, methods := [.literal], conclusion := "synthetic", scopeNote := "fixture" }, ()⟩
    let b : LegalModel Unit := ⟨{ a.reading with source := oldA.source }, ()⟩
    let c : LegalModel Unit := ⟨{ a.reading with source := current.source }, ()⟩
    LegalModel.ReviewedProvisionChange.coherentGroup [a,b,c] [group] true = true ∧
      LegalModel.ReviewedProvisionChange.coherentGroup [c,a,b] [group] true = true := by decide
end SyntheticMerge
""".lstrip()
        # Well-formed shape compiles, but fake lineage is not a confirmed registry entry.
        rejected = self.audit(body, strict_validity=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("versioned model lineage requires registered exact provision change evidence",
                      rejected.stdout)

    def test_direct_edition_metadata_requires_owner_not_ordinary_dates(self):
        direct = self.audit("""
@[legal_auxiliary "fixture"] def localVersion : Edition.Version :=
  ⟨"fixture", "fixture-v1", "digest", 20260101, none⟩
""", strict_validity=True)
        self.assertNotEqual(direct.returncode, 0)
        self.assertIn("construct edition identities or windows", direct.stdout)
        ordinary = self.audit("""
@[legal_auxiliary "individual contract date"] def contractBegins : Nat := 20260101
@[legal_auxiliary "use supplied version without constructing an edition"] def state (v : Edition.Version) (d : Nat) :=
  v.stateAt d
@[legal_auxiliary "provided common version reference"] def existing : Edition.Reference :=
  CnLaw.Generated.ValidityEvents.edition_cn_02_055_2026_03_12
""", strict_validity=True)
        self.assertEqual(ordinary.returncode, 0, ordinary.stdout + ordinary.stderr)

    def test_local_scoped_edition_without_family_is_rejected(self):
        body = """
@[legal_auxiliary "fixture local version"] inductive LocalVersion where | earlier | later deriving DecidableEq
@[legal_auxiliary "fixture scope"] abbrev Scoped := Edition.Selection [LocalVersion.earlier]
@[legal_auxiliary "fixture local selection"] def localSelection : Scoped := ⟨.earlier, by decide⟩
@[legal_model] def law : LegalModel Nat :=
  ⟨{ source := LawSource.SourceText.inEdition ⟨"fixture_a", "earlier"⟩ (.ordinary 1) "1" "fixture",
     methods := [.literal], conclusion := "fixture", scopeNote := "fixture" },
   if localSelection.val = LocalVersion.earlier then 1 else 2⟩
"""
        rejected = self.audit(body, strict_validity=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("lacks one centralized family", rejected.stdout)
        provisional = self.audit(body.replace('LawSource.SourceText.inEdition ⟨"fixture_a", "earlier"⟩ (.ordinary 1) "1" "fixture"',
           '⟨⟨.pending "fixture_a" "Fixture law", "earlier", (.ordinary 1), "1"⟩, "fixture"⟩'), strict_validity=True)
        self.assertEqual(provisional.returncode, 0, provisional.stdout + provisional.stderr)
        self.assertIn("REVIEW pending law identity", provisional.stdout)

    def test_reverse_validity_discovery_from_fixed_source(self):
        reg = "CnLaw.Generated.ValidityEvents.review_annual_leave_regulation_2007_12_14_10_1"
        body = f"""
@[legal_model] def hiddenEffect : LegalModel Nat :=
  ⟨{{ source := {reg}.source, methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }}, 123⟩
"""
        bad = self.audit(body, strict_validity=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("registered validity clause requires", bad.stdout)
        bare = self.audit(body.replace("@[legal_model] ", ""), strict_validity=True)
        self.assertNotEqual(bare.returncode, 0)
        self.assertIn("unclassified direct legal model", bare.stdout)
        good = self.audit(f"""
@[legal_model, legal_validity_event] def bound : LegalModel TemporalValidity.Directive :=
  LegalModel.validity {{ source := {reg}.source, methods := [.literal], conclusion := "fixture", scopeNote := "fixture" }} {reg} rfl
""")
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        wrong_version = self.audit(body.replace(f"{reg}.source",
            f'{{ {reg}.source with provision := {{ {reg}.source.provision with edition := "2007-12-15" }} }}'))
        self.assertNotEqual(wrong_version.returncode, 0)
        self.assertIn("unregistered", wrong_version.stdout)
        pending = self.audit("""
@[legal_model] def originalDateRetained : LegalModel Nat :=
  ⟨{ source := LawSource.SourceText.inEdition ⟨"labor_contract_law", "2012-12-28"⟩ (.ordinary 98) "1" "本法自2008年1月1日起施行。",
     methods := [.literal], conclusion := "historical date retained", scopeNote := "no version cutover inferred" }, 0⟩
""", strict_validity=True)
        self.assertEqual(pending.returncode, 0, pending.stdout + pending.stderr)
        self.assertIn("fixed validity quotation has unresolved metadata", pending.stdout)
        ordinary = self.audit("""
@[legal_model] def ordinary : LegalModel Nat :=
  ⟨{ source := LawSource.SourceText.inEdition ⟨"labor_contract_law", "2012-12-28"⟩ (.ordinary 19) "1"
       "劳动合同期限三个月以上不满一年的，试用期不得超过一个月；劳动合同期限一年以上不满三年的，试用期不得超过二个月；三年以上固定期限和无固定期限的劳动合同，试用期不得超过六个月。",
     methods := [.literal], conclusion := "ordinary period", scopeNote := "not version commencement" }, 3⟩
""", strict_validity=True)
        self.assertEqual(ordinary.returncode, 0, ordinary.stdout + ordinary.stderr)
        self.assertNotIn("registered validity clause", ordinary.stdout)

    def test_provision_change_requires_registered_binding(self):
        generated = (ROOT / "CnLaw/Generated/EditionHistory.lean").read_text(encoding="utf-8")
        name = re.search(r"^def (reviewedChange_[A-Za-z0-9_]+) : LegalModel.ReviewedProvisionChange", generated, re.M).group(1)
        root = f"CnLaw.Generated.EditionHistory.{name}"
        body = f"""
import CnLaw.Generated.EditionHistory
@[legal_model, legal_provision_change]
def valid : LegalModel Edition.Change :=
  LegalModel.provisionChange {root} ⟨1, by decide⟩ [.historical] "fixture" "fixture"
""".lstrip()
        good = self.audit(body, strict_validity=True)
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        unmarked = self.audit(body.replace("legal_model, legal_provision_change", "legal_model"), strict_validity=True)
        self.assertNotEqual(unmarked.returncode, 0)
        self.assertIn("provision change requires", unmarked.stdout)
        swapped = self.audit(body.replace(f"LegalModel.provisionChange {root} ⟨1, by decide⟩ [.historical] \"fixture\" \"fixture\"",
            f"⟨(LegalModel.provisionChange {root} ⟨1, by decide⟩ [.historical] \"fixture\" \"fixture\").reading, ⟨{root}.change.after, {root}.change.before⟩⟩"), strict_validity=True)
        self.assertNotEqual(swapped.returncode, 0)
        self.assertIn("provision change requires", swapped.stdout)
        misplaced = "CnLaw.Semantics.EditionFixture.Misplaced.Editions"
        rejected = self.audit_edition_modules([(misplaced, body.replace("import CnLaw.Generated.EditionHistory", "import CnLaw.Generated.EditionHistory\nimport CnLaw.Kernel.LegalModel.Attributes\nopen CnLaw", 1))], [misplaced], advisory=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("provision change belongs in its topic", rejected.stdout)

    def test_incomplete_source(self):
        result = self.audit('''
@[legal_source] def badSource : LawSource.SourceText :=
  ⟨⟨.pending "fixture" "Fixture only", "", (.ordinary 1), "1"⟩, "Synthetic text"⟩
''')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("incomplete source anchor", result.stdout)

    def test_pending_rejects_already_registered_keys_and_titles(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from verification.check_semantics_conformance import registered_law_catalog_inputs
        catalog = registered_law_catalog_inputs(ROOT)

        # Genuine unregistered draft law passes even with the full catalog.
        draft = """
namespace PendingGateFixture
@[legal_model] def ok : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "draft_local_rule" "网络数据安全管理条例（征求意见稿）", "2026-01-01", 1, "1"⟩, "draft text"⟩,
     methods := [.literal], conclusion := "draft", scopeNote := "fixture" }, 1⟩
end PendingGateFixture
"""
        res = self.audit(draft, registered_catalog=catalog)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # Built-in EditionHistory/ValidityEvents rejects registered key even without Python catalog.
        for label, bad_source, expected in [
            ("builtin_key", '.pending "network_data_security_regulation" "网络数据安全管理条例"', "law 'network_data_security_regulation' is already registered"),
            ("trimmed_key", '.pending " network_data_security_regulation " "网络数据安全管理条例"', "law 'network_data_security_regulation' is already registered"),
            ("fullwidth_key", '.pending "\u3000network_data_security_regulation\u00a0" "占位名称"', "law 'network_data_security_regulation' is already registered"),
            ("national_300_id", '.pending "cn_05_064" "未登记占位名"', "law 'cn_05_064' is already registered"),
            ("exact_title", '.pending "custom_key" "网络数据安全管理条例"', "is already registered as network_data_security_regulation"),
            ("guillemet_title", '.pending "custom_key" "《 网络数据安全管理条例 》"', "is already registered as network_data_security_regulation"),
            ("fullwidth_title", '.pending "custom_key" "\u3000《\u3000网络数据安全管理条例\u00a0》"', "is already registered as network_data_security_regulation"),
            ("halfwidth_parens_title", '.pending "custom_key" "最高人民法院关于审理建设工程施工合同纠纷案件适用法律问题的解释(二)"', "is already registered as construction_contract_interp2"),
            ("shared_manifest_national_title", '.pending "custom_key" "中华人民共和国公司法"', "company_law / cn_03_007"),
        ]:
            with self.subTest(case=label):
                code = draft.replace('.pending "draft_local_rule" "网络数据安全管理条例（征求意见稿）"', bad_source)
                use_cat = None if label in ("builtin_key", "trimmed_key") else catalog
                r = self.audit(code, registered_catalog=use_cat)
                self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn(expected, r.stdout)

        # Under pre-#1864 advisory transition (strict_validity=True), Check A records migration debt without breaking grandfathered PRs.
        grandfathered = self.audit(
            draft.replace(
                '.pending "draft_local_rule" "网络数据安全管理条例（征求意见稿）"',
                '.pending "network_data_security_regulation" "网络数据安全管理条例"',
            ),
            strict_validity=True,
        )
        self.assertEqual(grandfathered.returncode, 0, grandfathered.stdout + grandfathered.stderr)
        self.assertIn("ERROR PendingGateFixture.ok: law 'network_data_security_regulation' is already registered", grandfathered.stdout)

        # Also rejected in standalone @[legal_source], supporting source, and unclassified direct LegalModel.
        standalone = """
namespace PendingSourceFixture
@[legal_source] def s : LawSource.SourceText :=
  ⟨⟨.pending "network_data_security_regulation" "网络数据安全管理条例", "2025-01-01", 55, "1"⟩, "quote"⟩
end PendingSourceFixture
"""
        r = self.audit(standalone)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("s: law 'network_data_security_regulation' is already registered", r.stdout)

        supporting = """
namespace PendingSupportFixture
@[legal_model] def ok : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "draft_local_rule" "未登记草案", "2026-01-01", 1, "1"⟩, "draft"⟩,
     methods := [.literal], conclusion := "draft", scopeNote := "fixture",
     supporting := [⟨⟨⟨.pending "network_data_security_regulation" "网络数据安全管理条例", "2025-01-01", 55, "1"⟩, "sup"⟩,
       .companionNorm, "companion"⟩] }, 1⟩
end PendingSupportFixture
"""
        r = self.audit(supporting)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ok: law 'network_data_security_regulation' is already registered", r.stdout)

    def test_rule_comparison_theorems_require_grounded_distinct_modeled_rules(self):
        base = """
namespace RuleComparisonFixture
@[legal_model] structure Case where
  flag : Bool
  extra : Bool
  amount : Nat
  deriving DecidableEq

@[legal_model, legal_non_action] inductive ReadingKind where
  | literal
  | purposive
  deriving DecidableEq

@[legal_model] def readingKinds : LegalModel (List ReadingKind) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "0"⟩, "literal and purposive"⟩,
     methods := [.literal], conclusion := "kinds", scopeNote := "fixture" }, [.literal, .purposive]⟩

@[legal_model] def readingKindsMap : LegalModel.EnumerationMapping readingKinds :=
  ⟨[("literal", [.literal]), ("purposive", [.purposive])], by decide, by decide, by decide, by decide⟩

@[legal_model] def ruleA (c : Case) : Bool := c.flag
@[legal_model] def ruleB (c : Case) : Bool := c.flag || c.extra
@[legal_model] def evalReading (k : ReadingKind) (c : Case) : Bool :=
  match k with | .literal => c.flag | .purposive => c.flag || c.extra
@[legal_model] def amountRule (c : Case) : Nat := c.amount

@[legal_model] def modelA : LegalModel (Case → Bool) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "1"⟩, "rule A"⟩,
     methods := [.literal], conclusion := "A", scopeNote := "fixture" }, ruleA⟩
@[legal_model] def modelB : LegalModel (Case → Bool) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "2"⟩, "rule B"⟩,
     methods := [.literal], conclusion := "B", scopeNote := "fixture" }, ruleB⟩
@[legal_model] def multiModel : LegalModel (ReadingKind → Case → Bool) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "3"⟩, "multi"⟩,
     methods := [.literal], conclusion := "multi", scopeNote := "fixture" }, evalReading⟩
@[legal_model] def amountModel : LegalModel (Case → Nat) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "4"⟩, "amount"⟩,
     methods := [.literal], conclusion := "amount", scopeNote := "fixture" }, amountRule⟩

@[legal_auxiliary "counterfactual candidate function"] def altRule (c : Case) : Bool := c.flag || c.extra
@[legal_auxiliary "unbound helper A"] def pureA (c : Case) : Bool := c.flag
@[legal_auxiliary "unbound helper B"] def pureB (c : Case) : Bool := c.extra
@[legal_auxiliary "fixture witness"] def witness : Case := ⟨false, true, 10⟩
@[legal_auxiliary "disagree alias"] abbrev MyDisagree := @CnLaw.Interpretation.DisagreeOn Case
"""

        # Positive controls must ALL pass.
        good = base + """
theorem distinct_models :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => modelA.expected c = true) (fun c => modelB.expected c = true) :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨rfl, by decide⟩⟩

theorem multi_reading_single_legal_model :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => multiModel.expected .literal c = true)
      (fun c => multiModel.expected .purposive c = true) :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨rfl, by decide⟩⟩

theorem threshold_on_single_legal_model :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => amountModel.expected c ≥ 10)
      (fun c => amountModel.expected c > 10) :=
  ⟨⟨false, false, 10⟩, trivial, Or.inl ⟨by decide, by decide⟩⟩

theorem bound_vs_counterfactual_aux :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => modelA.expected c = true) (fun c => altRule c = true) :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨rfl, by decide⟩⟩

theorem negated_same_model_allowed :
    ¬ CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => modelA.expected c = true) (fun c => modelA.expected c = true) := by
  intro ⟨_, _, h⟩; rcases h with ⟨h1, h2⟩ | ⟨h1, h2⟩ <;> exact h2 h1

theorem negated_let_bound_comparison :
    let question := CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => modelA.expected c = true) (fun c => modelA.expected c = true)
    ¬ question := by
  dsimp only
  intro ⟨_, _, h⟩; rcases h with ⟨h1, h2⟩ | ⟨h1, h2⟩ <;> exact h2 h1

@[legal_auxiliary "candidate comparison lemma"]
theorem candidate_param (r : CnLaw.Interpretation.Candidate Case) :
    ¬ CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => r.id = r.id ∧ r.holds c) (fun c => r.id = r.id ∧ r.holds c) := by
  intro ⟨_, _, h⟩; rcases h with ⟨h1, h2⟩ | ⟨h1, h2⟩ <;> exact h2 h1

@[legal_auxiliary "polymorphic comparison lemma"]
theorem poly_lemma (D R₁ R₂ : Case → Prop) (h : CnLaw.Interpretation.EquivalentOn D R₁ R₂) :
    ¬ CnLaw.Interpretation.DisagreeOn D R₁ R₂ :=
  CnLaw.Interpretation.not_disagree_of_equivalent D R₁ R₂ h

theorem let_bound_predicates_allowed :
    let r₁ : Case → Prop := fun c => modelA.expected c = true
    let r₂ : Case → Prop := fun c => modelB.expected c = true
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True) r₁ r₂ :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨rfl, by decide⟩⟩
end RuleComparisonFixture
"""
        res = self.audit(good)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # Negative / adversarial bypass controls must ALL fail.
        negatives = [
            ("pr2213_decoupled_lambdas", """
theorem bad :
    modelA.expected witness = false ∧
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => c.flag = true) (fun c => c.extra = true) :=
  ⟨rfl, ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨rfl, by decide⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("pr2212_same_call_inline_or", """
theorem bad :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => modelA.expected c = true)
      (fun c => modelA.expected c = true ∨ c.extra = true) :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨Or.inr rfl, by decide⟩⟩
""", "DisagreeOn compares the exact same modeled rule call(s)"),
            ("pr2212_let_bypass", """
theorem bad :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (let _ := 0; fun c => modelA.expected c = true)
      (fun c => modelA.expected c = true ∨ c.extra = true) :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨Or.inr rfl, by decide⟩⟩
""", "DisagreeOn compares the exact same modeled rule call(s)"),
            ("same_call_via_rule_alias", """
@[legal_auxiliary "rule alias"] abbrev aliasRule := modelA.expected
theorem bad :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => modelA.expected c = true)
      (fun c => aliasRule c = true ∨ c.extra = true) :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨Or.inr rfl, by decide⟩⟩
""", "DisagreeOn compares the exact same modeled rule call(s)"),
            ("unused_rule_arguments", """
theorem bad :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => let _ := modelA.expected c; c.flag = true)
      (fun c => True ∧ (fun _ : Bool => c.extra = true) (modelB.expected c)) :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨⟨trivial, rfl⟩, by decide⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("let_bound_comparison", """
theorem bad :
    modelA.expected witness = false ∧
    (let cmp := @CnLaw.Interpretation.DisagreeOn Case
     cmp (fun _ => True) (fun c => c.flag = true) (fun c => c.extra = true)) :=
  ⟨rfl, ⟨witness, trivial, Or.inr ⟨rfl, by decide⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("lambda_bound_comparison", """
theorem bad :
    modelA.expected witness = false ∧
    (fun r s => @CnLaw.Interpretation.DisagreeOn Case (fun _ => True) r s)
      (fun c => c.flag = true) (fun c => c.extra = true) :=
  ⟨rfl, ⟨witness, trivial, Or.inr ⟨rfl, by decide⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("identity_wrapped_comparison", """
theorem bad :
    modelA.expected witness = false ∧
    (id (@CnLaw.Interpretation.DisagreeOn Case)) (fun _ => True)
      (fun c => c.flag = true) (fun c => c.extra = true) :=
  ⟨rfl, ⟨witness, trivial, Or.inr ⟨rfl, by decide⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("domain_param_poison", """
theorem bad (D : Case → Prop) (h : D witness) :
    modelA.expected witness = false ∧
    CnLaw.Interpretation.DisagreeOn D
      (fun c => D c ∧ c.flag = true) (fun c => D c ∧ c.extra = true) :=
  ⟨rfl, ⟨witness, h, Or.inr ⟨⟨h, rfl⟩, by simp [witness]⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("witness_constant_not_rule", """
theorem bad :
    modelA.expected witness = false ∧
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => c = witness) (fun c => modelA.expected c = true) :=
  ⟨rfl, ⟨witness, trivial, Or.inl ⟨rfl, by decide⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("metadata_projection_only", """
theorem bad :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => modelA.quotation = "rule A" ∧ c.flag = true)
      (fun c => modelB.quotation = "rule B" ∧ c.extra = true) :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨⟨rfl, rfl⟩, by decide⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("metadata_only_param", """
theorem bad (r : CnLaw.Interpretation.Candidate Case) :
    modelA.expected witness = false ∧
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => r.id = r.id ∧ c.flag = true)
      (fun c => r.id = r.id ∧ c.extra = true) :=
  ⟨rfl, ⟨witness, trivial, Or.inr ⟨⟨rfl, rfl⟩, by simp [witness]⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("metadata_only_helpers", """
@[legal_auxiliary "metadata only"] def metaA (c : Case) : Prop :=
  modelA.quotation = "rule A" ∧ c.flag = true
@[legal_auxiliary "metadata only"] def metaB (c : Case) : Prop :=
  modelB.quotation = "rule B" ∧ c.extra = true
@[legal_auxiliary "helper comparison"]
theorem bad :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True) metaA metaB :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨⟨rfl, rfl⟩, by simp [metaA]⟩⟩
""", "neither directly nor transitively depend on any bound LegalModel rule"),
            ("two_unbound_aux_funcs", """
@[legal_auxiliary "both sides unbound"]
theorem bad :
    CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
      (fun c => pureA c = true) (fun c => pureB c = true) :=
  ⟨⟨false, true, 0⟩, trivial, Or.inr ⟨rfl, by decide⟩⟩
""", "neither directly nor transitively depend on any bound LegalModel rule"),
            ("abbrev_alias_disagree", """
theorem bad :
    modelA.expected witness = false ∧
    MyDisagree (fun _ : Case => True) (fun c => c.flag = true) (fun c => c.extra = true) :=
  ⟨rfl, ⟨witness, trivial, Or.inr ⟨rfl, by decide⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("prop_def_wrapper_hiding_disagree", """
@[legal_auxiliary "hidden wrapper"]
def hiddenProp (_ : Nat) : Prop :=
  CnLaw.Interpretation.DisagreeOn (fun _ : Case => True)
    (fun c => c.flag = true) (fun c => c.extra = true)
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("let_domain_alias_poison", """
theorem bad (D : Case → Prop) (h : D witness) :
    let D' := D
    modelA.expected witness = false ∧
    CnLaw.Interpretation.DisagreeOn D'
      (fun c => D c ∧ c.flag = true) (fun c => D c ∧ c.extra = true) :=
  ⟨rfl, ⟨witness, h, Or.inr ⟨⟨h, rfl⟩, by simp [witness]⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
            ("non_reducible_def_wrapper_disagree", """
@[legal_auxiliary "generic wrapper"]
def wrapDisagree (D R₁ R₂ : Case → Prop) : Prop :=
  CnLaw.Interpretation.DisagreeOn D R₁ R₂
theorem bad :
    modelA.expected witness = false ∧
    wrapDisagree (fun _ : Case => True) (fun c => c.flag = true) (fun c => c.extra = true) :=
  ⟨rfl, ⟨witness, trivial, Or.inr ⟨rfl, by decide⟩⟩⟩
""", "DisagreeOn left rule predicate does not reference a modeled rule definition"),
        ]
        for label, snippet, expected in negatives:
            with self.subTest(case=label):
                r = self.audit(base + snippet + "\nend RuleComparisonFixture\n")
                self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn(expected, r.stdout)
                if label == "unused_rule_arguments":
                    self.assertIn("DisagreeOn right rule predicate does not reference a modeled rule definition", r.stdout)

    def test_auxiliary_anti_escape_and_guillemet_audit(self):
        base = """
namespace AuxAntiEscapeFixture
@[legal_model, legal_non_action] inductive Item where | a | b deriving DecidableEq
@[legal_model] def items : List Item := [.a, .b]
@[legal_model] def itemsModel : LegalModel (List Item) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "1"⟩, "a and b"⟩,
     methods := [.literal], conclusion := "items", scopeNote := "fixture" }, items⟩
@[legal_model] def itemsMap : LegalModel.EnumerationMapping itemsModel :=
  ⟨[("a", [.a]), ("b", [.b])], by decide, by decide, by decide, by decide⟩
@[legal_auxiliary "universe helper"] def allItems : List Item := [.a, .b]
@[legal_auxiliary "pure inductive completeness"] theorem allItems_complete (x : Item) : x ∈ allItems := by
  cases x <;> decide
"""
        # Pure helper theorem mentioning only a @[legal_model] inductive type (not a bound def) passes.
        good = self.audit(base + "\nend AuxAntiEscapeFixture\n")
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)

        negatives = [
            ("aux_theorem_direct_legal_model", """
@[legal_auxiliary "hiding model theorem"]
theorem bad : itemsModel.expected = [.a, .b] := rfl
""", "cannot be classified as legal_auxiliary"),
            ("aux_theorem_bound_model_def", """
@[legal_auxiliary "hiding targets_disjoint style theorem"]
theorem bad : items.length = 2 := rfl
""", "cannot be classified as legal_auxiliary"),
            ("aux_theorem_via_abbrev_alias", """
@[legal_auxiliary "alias"] abbrev itemsAlias := itemsModel
@[legal_auxiliary "hiding via alias"]
theorem bad : itemsAlias.expected.length = 2 := rfl
""", "cannot be classified as legal_auxiliary"),
            ("aux_theorem_deep_binders_via_abbrev", """
@[legal_auxiliary "alias"] abbrev itemsAlias (_ : Nat) := itemsModel
@[legal_auxiliary "deep binders bypass"]
theorem bad (a1 a2 a3 a4 a5 a6 a7 a8 a9 a10 a11 a12 a13 a14 a15 a16 a17 a18 : Nat) :
    (itemsAlias a18).expected.length = 2 := by
  let _ := (a1, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11, a12, a13, a14, a15, a16, a17)
  rfl
""", "cannot be classified as legal_auxiliary"),
            ("aux_on_enumeration_mapping", """
@[legal_auxiliary "hiding mapping"]
def badMap : LegalModel.EnumerationMapping itemsModel :=
  ⟨[("a", [.a]), ("b", [.b])], by decide, by decide, by decide, by decide⟩
""", "badMap: incompatible classification"),
            ("aux_on_historical_projection", """
@[legal_auxiliary "hiding historical projection"]
def badHist : LegalModel.HistoricalQuotationProjection := ⟨[itemsModel.reading.source]⟩
""", "badHist: incompatible classification"),
            ("guillemet_unclassified_def", """
def «hidden_rule» (x : Nat) : Nat := x + 1
""", "hidden_rule: unclassified authored declaration"),
            ("guillemet_with_space_unclassified_def", """
def «hidden rule» (x : Nat) : Nat := x + 1
""", "«hidden rule»: unclassified authored declaration"),
            ("root_qualified_unclassified_def", """
def _root_.«hidden_rule» (x : Nat) : Nat := x + 1
""", "hidden_rule: unclassified authored declaration"),
            ("root_qualified_aux_theorem", """
@[legal_auxiliary "hiding a bound rule"]
theorem _root_.«hidden theorem» : items.length = 2 := rfl
""", "«hidden theorem»: theorem referencing a bound legal_model definition"),
        ]
        for label, snippet, expected in negatives:
            with self.subTest(case=label):
                r = self.audit(base + snippet + "\nend AuxAntiEscapeFixture\n")
                self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn(expected, r.stdout)

    def test_anti_bypass_transition_downgrades_only_new_checks_and_keeps_existing_strict(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from verification.check_semantics_conformance import registered_law_catalog_inputs
        catalog = registered_law_catalog_inputs(ROOT)

        base = """
namespace AntiBypassTransitionFixture
@[legal_model, legal_non_action] inductive Item where | a | b deriving DecidableEq
@[legal_model] def items : List Item := [.a, .b]
@[legal_model] def itemsModel : LegalModel (List Item) :=
  ⟨{ source := ⟨⟨.pending "fixture" "Fixture", "v1", 1, "1"⟩, "a and b"⟩,
     methods := [.literal], conclusion := "items", scopeNote := "fixture" }, items⟩
@[legal_model] def itemsMap : LegalModel.EnumerationMapping itemsModel :=
  ⟨[("a", [.a]), ("b", [.b])], by decide, by decide, by decide, by decide⟩
"""
        cases = [
            ("check_a_registered_pending", """
@[legal_model] def regPending : LegalModel Nat :=
  ⟨{ source := ⟨⟨.pending "network_data_security_regulation" "网络数据安全管理条例", "2025-01-01", 1, "1"⟩, "text"⟩,
     methods := [.literal], conclusion := "pending", scopeNote := "fixture" }, 1⟩
""", "REVIEW transition #2348:"),
            ("check_b_decoupled_disagree", """
theorem decoupled :
    items.length = 2 ∧
    CnLaw.Interpretation.DisagreeOn (fun _ : Bool => True) (fun b => b = true) (fun b => b = false) :=
  ⟨rfl, ⟨true, trivial, Or.inl ⟨rfl, by decide⟩⟩⟩
""", "REVIEW transition #2348:"),
            ("check_c1_aux_bound_theorem", """
@[legal_auxiliary "legacy aux theorem"]
theorem auxBound : items.length = 2 := rfl
""", "REVIEW transition #2348:"),
            ("check_c2_aux_enum_mapping", """
@[legal_auxiliary "legacy aux mapping"]
def auxMap : LegalModel.EnumerationMapping itemsModel :=
  ⟨[("a", [.a]), ("b", [.b])], by decide, by decide, by decide, by decide⟩
""", "REVIEW transition #2348:"),
            ("check_d_guillemet_decl", """
def «legacy_hidden» (x : Nat) : Nat := x + 1
""", "REVIEW transition #2348:"),
            ("check_d_root_guillemet_decl", """
def _root_.«legacy_root_hidden» (x : Nat) : Nat := x + 1
""", "REVIEW transition #2348:"),
        ]
        for label, snippet, expected in cases:
            with self.subTest(case=label):
                code = base + snippet + "\nend AntiBypassTransitionFixture\n"
                strict = self.audit(code, registered_catalog=catalog)
                self.assertNotEqual(strict.returncode, 0, strict.stdout + strict.stderr)
                advisory = self.audit(code, registered_catalog=catalog, anti_bypass_advisory=True)
                self.assertEqual(advisory.returncode, 0, advisory.stdout + advisory.stderr)
                self.assertIn(expected, advisory.stdout)

        # Existing architecture gates (such as ordinary unclassified declarations) stay strict.
        existing_violation = self.audit(
            base + "\ndef ordinaryUnclassified (x : Nat) : Nat := x + 1\nend AntiBypassTransitionFixture\n",
            registered_catalog=catalog,
            anti_bypass_advisory=True,
        )
        self.assertNotEqual(existing_violation.returncode, 0, existing_violation.stdout + existing_violation.stderr)
        self.assertIn("ordinaryUnclassified: unclassified authored declaration", existing_violation.stdout)


if __name__ == "__main__":
    unittest.main()
