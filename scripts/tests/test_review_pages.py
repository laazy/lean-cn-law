"""Integration checks for the national legal-review pages."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_defect_ledger
import build_review as review
import review_proof_version


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = build_defect_ledger.build_ledger(review.ROOT, include_source_proofs=True)
        cls.data = review.collect(ledger=cls.ledger)

    def test_source_link_uses_live_section_after_block_comment(self):
        rel = Path("CnLawNational/S/Economic/S038.lean")
        source = (review.ROOT / rel).read_text(encoding="utf-8")
        live = next(line for line in source.splitlines() if line.startswith("def s_35 "))
        stale = live.replace('.md", 1, 0,', '.md", 99, 0,')
        self.assertNotEqual(stale, live)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / rel
            path.parent.mkdir(parents=True)
            path.write_text(source, encoding="utf-8")
            expected = review.source_locations(root)
            self.assertTrue(expected["cn_05_038", "35"].endswith("#L1"))
            path.write_text(source.replace(live, f"/-\n{stale}\n-/ {live}"), encoding="utf-8")
            self.assertEqual(review.source_locations(root), expected)

    def test_source_links_reject_live_duplicates(self):
        rel = Path("CnLawNational/S/Economic/S038.lean")
        source = (review.ROOT / rel).read_text(encoding="utf-8")
        live = next(line for line in source.splitlines() if line.startswith("def s_35 "))
        for duplicate, prefix in ((rel, "\n"), (rel, "\n/- note -/ "),
                                  (rel.with_suffix("") / "Part001.lean", "")):
            with self.subTest(path=duplicate, prefix=prefix), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                path = root / rel
                path.parent.mkdir(parents=True)
                path.write_text(source, encoding="utf-8")
                target = root / duplicate
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("a", encoding="utf-8") as stream:
                    stream.write(prefix + live + "\n")
                with self.assertRaisesRegex(ValueError, r"Ambiguous source \('cn_05_038', '35'\)"):
                    review.source_locations(root)

    def test_every_endpoint_and_sample(self):
        pairs = self.data["groups"][1]
        self.assertGreaterEqual(len(pairs), 2079)
        self.assertTrue(all(len(s["matches"]) == 1 for r in pairs for s in r["sides"]))
        self.assertTrue(all(s["url"].startswith(review.MIRROR + self.data["edition"] + "/")
                            for r in pairs for s in r["sides"]))
        pilot = self.data["pilot"]
        self.assertEqual(pilot, review.sample(reversed(pairs)))
        available = Counter((r["dep"], r["band"]) for r in pairs if review.is_open(r))
        self.assertTrue(all(review.is_open(r) for r in pilot))
        self.assertEqual(Counter((r["dep"], r["band"]) for r in pilot),
                         {k: min(n, 5) for k, n in available.items()})
        self.assertEqual(review.sample([dict(r, status="independent") for r in pilot]), [])
        if pilot:
            subset = [dict(r, status="independent") if r == pilot[0] else r for r in pairs]
            self.assertNotIn(pilot[0]["id"], {r["id"] for r in review.sample(subset)})

    def test_distinct_evidence(self):
        semantic, _, numeric, static = self.data["groups"]
        ledger = self.ledger
        merged = [r for r in semantic + numeric + static if r["dep"] != "行政法规"]
        self.assertEqual({r["id"] for r in merged}, {r["primary_id"] for r in ledger["items"]})
        self.assertEqual({i for r in merged for i in [r["id"], *r["aliases"]]},
                         {x["id"] for item in ledger["items"] for x in item["source_ids"]})
        self.assertTrue(all(not review.is_open(r) for r in merged if r.get("status") == "confirmed"))
        company = next(r for r in merged if "5656a4ef844e" in r["aliases"])
        self.assertFalse(review.is_open(company))
        self.assertIn("80a33f200367", company["aliases"])
        excerpt = next(x for x in company["other"] if x["id"] == "5656a4ef844e")
        self.assertEqual(excerpt["number"], 8)
        self.assertEqual(company["issue"], 443)
        self.assertTrue(excerpt["line"])
        self.assertTrue(any(x["kind"] == "opinion" for x in company["links"]))
        self.assertFalse(any("reviewStatus" in x for x in numeric))

    def test_month_boundary_scope_matches_live_ledger(self):
        cid = "896a74238945"
        item = next(r for r in self.ledger["items"] if r["primary_id"] == cid)
        record = next(r for group in self.data["groups"] for r in group if r["id"] == cid)
        self.assertEqual(record["headline"], item["title_zh"])
        self.assertEqual(record["summary"], item["summary_zh"])
        self.assertIn("窗口末月为2007年12月", record["summary"])
        self.assertIn("满一年节点恰在2008年1月", record["summary"])
        self.assertIn("2005年1月1日", record["example"])
        self.assertCountEqual(record["theorems"], item["lean_theorems"])
        self.assertIn("laborContract_art97_month_boundary", record["theorems"][0])
        self.assertTrue(any(t.endswith("art97_legacy_employee_sanction_vacuum") for t in record["theorems"]))
        line = review.read(review.ROOT / record["proof"]).splitlines()[record["line"] - 1]
        self.assertIn("theorem laborContract_art97_month_boundary", line)

    def test_review_is_explicit_versioned_and_reopenable(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "docs/review/links/test.jsonl")
            path.parent.mkdir(parents=True)
            def run(*kinds, edition="v1"):
                path.write_text("\n".join(json.dumps(dict(ids=["id"], edition=edition, kind=kind,
                    reviewer="person", reason="source", source="issues/443")) for kind in kinds),
                    encoding="utf-8")
                row = dict(id="merged", aliases=["id"], proof="exists", edition="v1")
                review.evidence(Path(d), [row])
                return row.get("status")

            self.assertIsNone(run("work", "opinion", "self"))
            self.assertEqual(run("independent", "adopted"), "adopted")
            self.assertEqual(run("independent", "adopted", "reopened"), "reopened")
            with self.assertRaises(ValueError):
                run("independent", edition="v0")
            with self.assertRaises(ValueError):
                run("adopted")

    def test_shared_claim_and_decision_follow_alias(self):
        row = dict(id="new")
        event = dict(issue=443, comment=123, note="note", kind="claim")
        review.attach_events({"old": row}, {"old": [event]})
        self.assertTrue(row["claimed"])
        self.assertTrue(review.is_open(row))
        review.attach_events({"old": row}, {"old": [dict(event, kind="decision", pr=123)]})
        self.assertFalse(review.is_open(row))
        self.assertEqual(row["links"][1]["source"], "issues/443#issuecomment-123")

    def test_bilingual_html_and_safe_content(self):
        data = dict(self.data, groups=[[dict(self.data["groups"][1][0], actor="</script><b>")]])
        for lang in ("en", "zh"):
            html = review.render(review.ROOT, data, lang, True)
            self.assertIn(r"\u003c/script>", html)
            self.assertNotIn("</script><b>", html)
            self.assertIn("assets/review.js", html)
            self.assertIn('class="lang-switch"', html)
            self.assertIn("themeToggle", html)

    def test_every_handoff_has_a_version_and_evidence(self):
        for group in self.data["groups"]:
            for row in group:
                self.assertEqual(row["edition"], self.data["edition"])
                self.assertTrue(row.get("url") or row.get("proof") or row.get("sides"), row["id"])

    def test_browser_handoff_and_cross_group_notes(self):
        """Optional real DOM check with an isolated profile and offline inputs."""
        rows = [next(r for r in g if review.is_open(r)) for g in self.data["groups"] if any(map(review.is_open, g))]
        if len(rows) < 2:
            self.skipTest("Needs two open question groups")
        # Synthetic version metadata for this UI-only test, not compiled evidence.
        rows = deepcopy(rows)
        for row in rows:
            if review_proof_version.required(row):
                row["proofVersion"] = dict(schema="review-proof/2", state="known", digest="a" * 64,
                                           observedDigest="a" * 64, graphDigest="b" * 64, gaps=[],
                                           coverage=dict(graph="verified", files="verified", sources="verified"))
        data = dict(self.data, groups=[[r] for r in rows], pilot=[rows[0]["id"]], practice=True)
        probe = r"""
        (async () => {
          const el = id => document.getElementById(id);
          const data = JSON.parse(el("review-data").textContent);
          const rows = data.groups.flat();
          const records = rows.map(({id,key,edition,proofVersion}) => ({id,key,reason:"",choice:"",finished:false,
            preparation:"AI <b>note</b>",...(proofVersion?{edition,basis:{id,key,edition,state:"known",proof:proofVersion.digest}}:{})}));
          delete records[1].preparation;
          records[1].reason = "legacy";
          const text = async () => JSON.stringify({version:"review-2/"+data.edition,records});
          // Answer text, source URLs and indentation can push an export over the initial 5 MB.
          Object.defineProperty(el("file"),"files",{value:[{size:5000001,text}]});
          Object.defineProperty(navigator,"clipboard",{value:undefined});
          await el("file").onchange();
          if(!el("finish").disabled || !el("handoff").disabled || el("why").value ||
             el("preparation").textContent !== records[0].preparation) return;
          const original = "Human only\nSecond line";
          el("why").value=original;
          el("why").oninput();
          await el("handoff").onclick();
          const note=el("manualCopy").value;
          if(el("manualCopy").hidden || !note.endsWith(original) || !note.includes("review.html#"+rows[0].id) ||
             !note.includes(data.edition) || note.includes("AI <b>") || !el("finish").disabled) return;
          await el("prepare").onclick();
          if(el("manualCopy").value.includes("Human only") || !el("manualCopy").value.includes(rows[0].id)) return;
          el("next").click();
          if(el("why").value!=="legacy" || !el("materials").hidden || !el("manualCopy").hidden) return;
          el("prev").click();
          if(el("why").value===original && el("preparation").textContent===records[0].preparation)
            document.body.textContent="passed";
        })();
        """
        self.run_pilot(data, probe)

    def test_browser_changed_evidence_is_read_only(self):
        row = dict(id="896a74238945", key="1" * 24, aliases=["alias"], title="First",
                   dep="Test", headline="Question", edition="v1", proof="test.lean",
                   theorems=["Example.main"], other=[],
                   evidence=dict(files=["test.lean"], theorems=["Example.main"],
                                 sources=[["fixture", "896a74238945"]]),
                   proofVersion=dict(schema="review-proof/2", state="known", digest="a" * 64,
                                     observedDigest="a" * 64, graphDigest="b" * 64, gaps=[],
                                     coverage=dict(graph="verified", files="verified", sources="verified")))
        other = dict(row, id="second", key="2" * 24, aliases=[], title="Second")
        closed = dict(other, id="closed", key="3" * 24, title="Closed", status="confirmed")
        for card in (other, closed):
            card["evidence"] = dict(row["evidence"], sources=[["fixture", card["id"]]])
        data = dict(groups=[[row, closed], [], [other], []], pilot=[row["id"]], practice=True,
                    edition="v1", repo=review.REPO, date="test")
        setup = """
        const oldKey="f7c10669239ef3d6ece20697";
        for(const name of ["done","seen"])localStorage.setItem("cnlaw.review."+name,JSON.stringify([oldKey]));
        """
        probe = r"""
        (async () => {
          const el=id=>document.getElementById(id);
          const check=(ok,name)=>{if(!ok)throw Error(name);};
          const [row,closed,other]=JSON.parse(el("review-data").textContent).groups.flat();
          const old={id:row.id,key:oldKey,choice:"yes",finished:true,reason:"OLD <em>comment</em>",
                     preparation:"OLD <img src=x>",sources:["https://github.com/old"]};
          const ai={id:row.id,key:oldKey,choice:"",finished:false,reason:"",preparation:old.preparation};
          const current={id:other.id,key:other.key,choice:"no",finished:true,reason:"Second note",edition:other.edition,
            basis:{id:other.id,key:other.key,edition:other.edition,state:"known",proof:other.proofVersion.digest}};
          const load=async(records,version="review-2/v1")=>{
            const text=async()=>JSON.stringify({version,records});
            Object.defineProperty(el("file"),"files",{configurable:true,value:[{size:500,text}]});
            await el("file").onchange();
          };
          Object.defineProperty(navigator,"clipboard",{value:undefined});
          let output;
          window.Blob=class extends Blob {constructor(parts,opts){super(parts,opts);output=JSON.parse(parts[0]);}};
          HTMLAnchorElement.prototype.click=()=>{};
          const count=()=>el("done").querySelectorAll(".filled").length;
          const blank=()=>!el("why").value && !el("decision").querySelector(":checked") &&
            el("materials").hidden && !el("preparation").textContent &&
            ["finish","copy","handoff"].every(id=>el(id).disabled);
          check(!el("task").hidden && !el("earlier"),"old completion must not suppress sampling");
          await load([ai]);
          check(blank() && !count() && el("save").disabled && !el("history").hidden &&
                el("earlier").textContent.includes(ai.preparation),"AI-only history");
          await load([old]);
          const second={...old,key:"a".repeat(24),reason:"OLD second",preparation:"X".repeat(10000)};
          await load([second]);
          await load([old]);
          const historyIntact=()=>el("earlier") && el("earlier").querySelectorAll("details").length===3 &&
            [old.reason,ai.preparation,second.reason,second.preparation].every(s=>el("earlier").textContent.includes(s));
          check(historyIntact() && el("history").options.length===2,"keep distinct rounds, deduplicate repeats");
          el("resume").click();
          check(!el("task").hidden && blank() && !count() && el("save").disabled &&
                el("earlier").textContent.includes(old.reason) && !JSON.stringify(localStorage).includes("OLD"),
                "earlier answer stays private and pending after resuming");
          await load([old,current,...["alias",closed.id,"missing"].map(id=>({...old,id}))]);
          const earlier=el("earlier");
          const historyIds=()=>[...el("history").options].map(x=>x.value);
          check(JSON.stringify(historyIds())===JSON.stringify(["",row.id,other.id,closed.id]) &&
                count()===1 && blank(),"mixed batch identity/order");
          check(JSON.stringify([...el("fileHistory").querySelectorAll("[data-original-id]")].map(x=>x.dataset.originalId))===
                JSON.stringify(["alias","missing"]) && !el("fileHistory").querySelector("input,textarea,button"),
                "retired ids stay outside current history and answers");
          check([old.reason,old.preparation,old.key,document.documentElement.lang==="en"?"Proof evidence changed or unknown":"证明依据已变化或版本未知"]
                .every(value=>earlier.textContent.includes(value)) &&
                !earlier.querySelector("img,em,a,input,textarea"),"literal read-only text");
          await el("prepare").onclick();
          check(!el("manualCopy").value.includes("OLD"),"AI prompt");
          el("save").click();
          check(output.records.length===1 && output.records[0].id===other.id,"only current record exported");
          el("next").click();
          check(!el("earlier") && el("why").value===current.reason && !el("next").disabled &&
                el("case").querySelector(":scope > h3").textContent===other.title && !el("answerForm").hidden,
                "current note identity and middle position");
          el("next").click();
          check(el("answerForm").hidden && el("next").disabled && !el("prev").disabled && count()===1 &&
                el("case").querySelector(":scope > h3").textContent===closed.title &&
                el("position").textContent.endsWith("3 / 3"),"closed item identity and last position");
          el("earlier").querySelector("summary").click();
          check(el("earlier").querySelector("details").open && el("earlier").textContent.includes(old.reason) &&
                !el("earlier").querySelector("input,textarea,button,img,em") &&
                JSON.parse(el("review-data").textContent).groups.flat().find(x=>x.id===closed.id).status==="confirmed",
                "closed history read-only, visible after expansion, formal status unchanged");
          el("save").click();
          check(output.records.length===1 && output.records[0].id===other.id,"closed history excluded from export");
          el("prev").click();
          check(!el("answerForm").hidden && !el("earlier") && el("why").value===current.reason && count()===1,
                "return from closed to current without state leakage");
          el("prev").click();
          check(blank() && historyIntact() && count()===1,"return from current to old history");
          for(const bad of [[old,old],[old,{...old,key:row.key}],[{...old,key:null}],[{...old,key:"x"}],
                            [{...old,choice:"invalid"}],[{...ai,preparation:"x".repeat(10001)}],
                            [{...old,reason:""}],[{...old,reason:1}],[{...old,finished:0}]]){
            await load([current,...bad]);
            check(el("earlier") && count()===1 && blank(),"atomic rejection");
          }
          await load([{...old,reason:"FOREIGN"},current],"unsupported/v0");
          check(historyIntact() && !el("earlier").textContent.includes("FOREIGN") && blank(),"unsupported format");
          el("why").value="Fresh assessment"; el("why").oninput();
          let asked=false;
          window.confirm=()=>{asked=true;return false;};
          await load([old]);
          check(!asked && historyIntact() && el("why").value==="Fresh assessment" && el("finish").disabled,
                "read-only import preserves dirty notes");
          await load([current,{...old,reason:"CANCELLED"}]);
          check(asked && historyIntact() && !el("earlier").textContent.includes("CANCELLED") &&
                el("why").value==="Fresh assessment","keep dirty notes on cancelled replacement");
          el("decision").querySelector('[value="no"]').click();
          el("finish").click();
          const completions=JSON.parse(localStorage.getItem("cnlaw.review.proof-done/1"));
          check(count()===2 && completions.length===2 && completions.some(x=>x.id===row.id && x.key===row.key &&
            x.edition===row.edition && x.proof===row.proofVersion.digest),"new completion");
          for(const id of ["copy","handoff"]){
            await el(id).onclick();
            check(el("manualCopy").value.endsWith("Fresh assessment") && !el("manualCopy").value.includes("OLD"),id);
          }
          el("resume").click();
          check(el("task").hidden,"new completion suppresses sampling");
          el("history").value=row.id; el("history").onchange();
          check(el("earlier") && el("why").value==="Fresh assessment","revisit both notes");
          el("save").click();
          check(output.records.length===2 && output.records.some(x=>x.key===row.key && x.finished && x.choice==="no") &&
                !JSON.stringify(output).includes("OLD") && !JSON.stringify(output).includes(oldKey),"clean export");
          await load(output.records,output.version);
          check(!el("earlier") && count()===2 && el("why").value===current.reason,"reload current file");
          el("next").click();
          check(historyIntact() && el("why").value==="Fresh assessment","retain history on reimport");
          await load([old]);
          check(historyIntact() && count()===2 && el("why").value==="Fresh assessment","history after current");
          await load([current]);
          check(!el("earlier") && count()===2 &&
                JSON.stringify(historyIds())===JSON.stringify(["",other.id,row.id,closed.id]),"single-question import retains other opinions/order");
          el("history").value=row.id; el("history").onchange();
          check(historyIntact() && el("why").value==="Fresh assessment" && count()===2,"current opinion outside this batch retained");
          const prior={...current,basis:{...current.basis,proof:"b".repeat(64)}};
          await load([prior]);
          await load([{...prior,basis:Object.fromEntries(Object.entries(prior.basis).reverse())}]);
          const historySize=()=>el("earlier").querySelectorAll("details").length;
          check(historySize()===1,"receipt member order must not duplicate history");
          await load([{...prior,basis:{...prior.basis,proof:"c".repeat(64)}}]);
          await load([{...prior,reason:"Distinct opinion"}]);
          check(historySize()===3 && count()===2 && el("why").value===current.reason,
                "keep distinct proof versions and comments without changing current answers");
          document.body.textContent="passed";
        })().catch(error=>document.body.textContent=error.message);
        """
        missing_part_probe = r"""
        (async () => {
          const el = id => document.getElementById(id);
          const [row,,other] = JSON.parse(el("review-data").textContent).groups.flat();
          const records = [row, other].map(r => ({
            id:r.id, key:r.key, edition:r.edition, choice:"yes", reason:r.title, finished:true,
            basis:{id:r.id,key:r.key,edition:r.edition,state:"known",proof:r.proofVersion.digest}
          }));
          const text = async () => JSON.stringify({version:"review-2/v1",records});
          Object.defineProperty(el("file"),"files",{value:[{size:500,text}]});
          await el("file").onchange();
          if(el("done").querySelectorAll(".filled").length!==1 || el("why").value!==row.title)
            throw Error("the valid opinion must remain current");
          el("next").click();
          if(el("why").value || !el("earlier")?.textContent.includes(other.title))
            throw Error("the unattributed opinion must be history only");
          document.body.textContent="passed";
        })().catch(error=>document.body.textContent=error.message);
        """
        for lang in ("zh", "en"):
            with self.subTest(lang=lang):
                self.run_pilot(data, probe, lang, setup)
            with self.subTest(lang=lang, missing_part=True):
                # Same key and receipt. Only the second card loses root attribution.
                incomplete = deepcopy(data)
                incomplete["groups"][2][0]["theorems"] = []
                self.run_pilot(incomplete, missing_part_probe, lang, setup)

    def run_pilot(self, data, probe, lang="zh", setup=""):
        browser = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chrome")
        if not browser:
            self.skipTest("Chrome or Chromium not on PATH")
        payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
        script = review.read(review.ROOT / "site/assets/review.js")
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp, "pilot.html")
            page.write_text(f'<html lang="{lang}"><meta charset="utf-8"><main id="review"></main>'
                            f'<script type="application/json" id="review-data">{payload}</script>'
                            f'<script>{setup}</script><script>{script}</script><script>{probe}</script>', encoding="utf-8")
            result = subprocess.run([browser, "--headless", "--disable-background-networking",
                                     f"--user-data-dir={tmp}/profile", "--dump-dom", page.as_uri()],
                                    check=True, capture_output=True, timeout=40)
            self.assertIn(b"<body>passed</body>", result.stdout[-300:], result.stderr[-500:])

    def test_follow_up_isolates_same_key_history_and_exports_complete_results(self):
        row = next(r for r in self.data["groups"][0] if review.available(r))
        change = dict(oldKey=row["key"], material=[], paths=[["Example.main", "Example.helper"]], added=[],
                      budget=dict(units=150, size=400))
        change["bindings"] = {
            side: [dict(relation=relation, binding="Example." + side, path=["Example.root", "Example.helper"],
                        reasons=["binding_changed"])]
            for side, relation in (("before", "binding_dependency"), ("after", "model_candidate"))}
        context = dict(scope="a"*64, comparison=dict(before="a", after="b"), excluded=[],
                       coverage=dict(compared_declarations=True, unlinked={}, unresolved={}),
                       changes={row["id"]: change})
        data = dict(self.data, groups=[[row], [], [], []], pilot=[row["id"]], practice=True, followUp=context)
        probe = r"""
        (async()=>{
          const el=id=>document.getElementById(id), data=JSON.parse(el("review-data").textContent);
          const {id,key}=data.groups[0][0];
          const panel=el("case").querySelector("aside").textContent;
          if(!panel.includes("Example.before") || !panel.includes("Example.after") ||
             !/模型候选|Model candidate/.test(panel) || !/绑定依赖|Binding dependency/.test(panel))return;
          const old={id,key,scope:"b".repeat(64),finished:true,choice:"unknown",reason:"earlier"};
          const file=el("file");
          Object.defineProperty(file,"files",{value:[{size:200,text:async()=>JSON.stringify({
            version:"review-2/"+data.edition,records:[old]})}]});
          await file.onchange();
          old.references="another reference";
          await file.onchange();
          old.scope="c".repeat(64);
          await file.onchange();
          await file.onchange();
          if(document.querySelectorAll("#earlier details").length!==3)return;
          if(!el("earlier") || el("why").value || !el("save").disabled ||
             !el("case").textContent.includes("Example.helper"))return;
          let blob;
          const blobUrl=URL.createObjectURL.bind(URL);
          URL.createObjectURL=x=>{blob=x;return "blob:test";};
          HTMLAnchorElement.prototype.click=()=>{};
          el("results").click();
          if(blob)return;
          el("decision").querySelector("input[value=yes]").click();
          el("why").value="current";el("why").oninput();
          if(!el("finish").disabled)return;
          el("refs").value="public reference";el("refs").oninput();
          el("why").value="x".repeat(10000);el("why").oninput();
          el("finish").click();el("results").click();
          if(blob || !el("message").textContent.includes(id))return;
          el("why").value="current";el("why").oninput();
          el("finish").click();el("results").click();
          // Chrome can dump the DOM before an asynchronous Blob read completes.
          // Read the exported bytes from the real in-memory URL before returning.
          const url=blobUrl(blob), read=new XMLHttpRequest();
          read.open("GET",url,false);
          try { read.send(); } finally { URL.revokeObjectURL(url); }
          const result=JSON.parse(read.responseText);
          if(result.id===id && result.key===key && result.reason==="current" &&
             result.assessment==="yes" && result.sources[0]==="public reference")
            document.body.textContent="passed";
        })();
        """
        for lang in ("zh", "en"):
            with self.subTest(lang=lang):
                self.run_pilot(data, probe, lang)

    def test_editorial_callout_and_scope_clarification(self):
        import build_site
        import sync_registry

        data = build_site._load_dashboard_data(review.ROOT)
        for lang in ("zh", "en"):
            defects_html = build_site.render_defects_center_page(lang, review.ROOT, data=data)
            self.assertIn('class="review-callout"', defects_html)
            self.assertIn('href="../pilot.html"', defects_html)
            self.assertIn('href="../review.html"', defects_html)
            self.assertNotIn('<p><a class="action-primary" href="../review.html">', defects_html)

            progress_html = sync_registry.render_portal_progress_html(data["metrics"], lang=lang)
            self.assertIn('class="review-callout"', progress_html)
            self.assertIn('href="pilot.html"', progress_html)
            self.assertIn('href="review.html"', progress_html)
            self.assertNotIn('<p><a class="action-secondary" href="review.html">', progress_html)

        review_js = review.read(review.ROOT / "site/assets/review.js")
        self.assertIn("rv-scope-note", review_js)
        self.assertIn("supplementary provision pairs, including pairs within one article", review_js)
        self.assertIn("补充的规范配对核对任务（含同条不同款）", review_js)
        self.assertIn("esc(data.reviewCenter)", review_js)
        for lang, prefix in (("zh", ""), ("en", "en/")):
            for portable in (False, True):
                html = review.render(review.ROOT, self.data, lang, False, portable=portable)
                data = json.loads(html.split('id="review-data">', 1)[1].split("</script>", 1)[0])
                base = "https://lean-cn-law.com/" + prefix if portable else ""
                self.assertEqual(data["reviewCenter"], base + "defects/index.html")
