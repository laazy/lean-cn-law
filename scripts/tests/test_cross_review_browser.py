"""Browser checks for the cross-review workspace and its portable copy."""
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_cross_review as cross


ROOT = Path(__file__).resolve().parents[2]


def browser_path():
    for name in ("google-chrome", "chromium", "chrome"):
        if executable := shutil.which(name):
            return executable
    if os.name == "nt":
        chrome = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe"
        if chrome.is_file():
            return str(chrome)
    return None


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class CrossReviewBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.browser = browser_path()
        if not cls.browser:
            raise unittest.SkipTest("Chrome or Chromium is unavailable")
        demo = ROOT / "docs/review/cross-review/demo-labor"
        cls.replay_bytes = (demo / "replay.json").read_bytes()
        cls.question_bytes = (demo / "questions.jsonl").read_bytes()
        cls.demo = dict(id="demo-labor", demo=True, sha256=sha256(cls.replay_bytes).hexdigest(),
                        questions=[json.loads(line) for line in (demo / "questions.jsonl").read_text(
                            encoding="utf-8").splitlines()], replay=json.loads(cls.replay_bytes))

    def build_page(self, payload, mock, probe, lang="zh"):
        html = cross.render(ROOT, json.dumps(payload, ensure_ascii=False), lang, portable=True)
        # Read the actual exported bytes before Chrome can exhaust the
        # virtual time budget. Save the URL API before intercepting downloads.
        mock = """
            const nativeBlobURL = URL.createObjectURL.bind(URL);
            const readDownload = blob => {
              const url = nativeBlobURL(blob), read = new XMLHttpRequest();
              read.open("GET", url, false);
              try { read.send(); } finally { URL.revokeObjectURL(url); }
              return JSON.parse(read.responseText);
            };
        """ + mock
        return html.replace('<div id="cross-review">', f'<script>{mock}</script><div id="cross-review">').replace(
            "</body>", f"""<script>
            (async () => {{
              const el = id => document.getElementById(id);
              const check = (condition, message) => {{ if (!condition) throw new Error(message); }};
              const fire = (node, type) => node.dispatchEvent(new Event(type, {{ bubbles: true }}));
              const assessment = value => el("review-comment-verdict").querySelector(
                `input[type="radio"][name="assessment"][value="${{value}}"]`);
              const commentOnModel = participant => {{
                const button = el("cr-model-list").querySelector(`[data-comment-participant="${{participant}}"]`);
                const card = button.closest(".cr-model");
                if (!card.open) card.querySelector("summary").click();
                button.click();
              }};
              const openDrawer = name => {{
                const trigger = el("cr-open-" + name);
                const drawer = el("cr-" + name);
                if (!drawer.open) {{
                  trigger.focus();
                  trigger.click();
                }}
                const width = name === "queue" ? 1000 : 1200;
                const modal = !matchMedia(`(min-width: ${{width}}px)`).matches;
                check(drawer.open && drawer.matches(":modal") === modal && (!modal || drawer.contains(document.activeElement)),
                  "open " + name + " in its viewport-specific mode");
              }};
              const closeDrawer = name => {{
                el("cr-close-" + name).click();
                check(!el("cr-" + name).open, "close " + name);
              }};
              const uploadComments = (bundles, pendingRead) => {{
                const files = new DataTransfer();
                const contents = bundles.map(bundle => JSON.stringify(bundle));
                contents.forEach((body, i) => files.items.add(new File([body],
                  `opinions-${{i}}.json`, {{type: "application/json"}})));
                const input = el("cr-stats-files");
                check(input.type === "file" && input.multiple, "the picker accepts multiple files");
                input.files = files.files;
                // Headless Chrome can exhaust its virtual time while native file reads are pending.
                for (const [i, file] of [...input.files].entries()) {{
                  file.text = async () => {{
                    await pendingRead;
                    return contents[i];
                  }};
                }}
                fire(input, "change");
              }};
              const tick = () => new Promise(resolve => setTimeout(resolve, 30));
              const waitFor = async (condition, message) => {{
                for (let attempt = 0; attempt < 30 && !condition(); attempt++) await tick();
                check(condition(), message);
              }};
              {probe}
              document.body.textContent = "passed";
            }})().catch(error => {{ document.body.textContent = String(error); }});
            </script></body>""")

    def visit(self, directory, url, window="1536,1024"):
        # This throwaway profile contains only test data. Do not wait for a
        # desktop keyring when Chromium opens its cookie store on headless Linux.
        result = subprocess.run([self.browser, "--headless", "--no-sandbox", "--password-store=basic",
                                 "--disable-background-networking", "--disable-component-update", "--disable-extensions",
                                 "--no-first-run", f"--user-data-dir={directory}/profile",
                                 f"--window-size={window}", "--virtual-time-budget=8000", "--dump-dom", url],
                                check=True, capture_output=True, timeout=40)
        status = result.stdout.split(b"<body>", 1)[-1].split(b"</body>", 1)[0].strip()
        self.assertEqual(status[:600].decode(errors="replace"), "passed")

    def test_portable_routes_and_comments(self):
        pair = dict(self.demo["questions"][0], actor="用人单位", sides=[
            dict(label="First provision", quote="<span id='unsafe'>Public provision</span>",
                 matches=[["Parsed condition"]]),
            dict(label="Second provision", quote="The second provision")], issue=0,
            choices={key: key for key in ("duty", "conflict", "unknown")})
        pair_replay = dict(self.demo["replay"], annotations=[
            dict(row, assessment="conflict", objections=[], counterexamples=["Shared counterexample"])
            for row in self.demo["replay"]["annotations"] if row["id"] == pair["id"]
        ])
        pair_batch = dict(self.demo, id="pairs", demo=False, sha256="d" * 64, questions=[pair], replay=pair_replay)
        first, second, third = self.demo["questions"]
        annotations = [dict(row, model="复核示例引擎") if row["id"] == first["id"] and row["participant"] == "model-c" else row
                       for row in self.demo["replay"]["annotations"]]
        demo_replay = dict(self.demo["replay"], participants=["model-a", "model-c", "model-b"], annotations=annotations)
        demo = dict(self.demo, replay=demo_replay, prompts={first["key"]: "哪些条件影响续订判断？"},
                    questions=[first, second, dict(third, group="references", headline="被引用规定")])
        payload = dict(portable=True, batches=[demo, pair_batch], stale=["obsolete"],
                       source="author/lean-cn-law@" + "a" * 40)
        mock = r"""
            const calls = [];
            window.fetch = async (url, opts) => {
              calls.push([url, opts]);
              throw new Error("Offline");
            };
            Object.defineProperty(navigator, "clipboard", {value: undefined});
            let download;
            URL.createObjectURL = blob => { download = blob; return "blob:local"; };
            const anchorClick = HTMLAnchorElement.prototype.click;
            HTMLAnchorElement.prototype.click = function() {
              if (!this.download) anchorClick.call(this);
            };
            let confirmed = 0;
            window.confirm = () => { confirmed++; return false; };
        """
        probe = r"""
            const data = JSON.parse(el("cross-data").textContent);
            const first = data.batches[0].questions[0];
            const reason = () => el("review-comment-reason");
            const verdict = () => el("review-comment-verdict");
            const selectedAssessment = () => verdict().querySelector('input[name="assessment"]:checked');
            const scope = () => el("review-comment-scope");
            const fullHash = "#batch=demo-labor&q=" + first.id + "&v=" + data.batches[0].sha256;
            check(calls.length === 0 && location.hash === fullHash, "offline pinned startup");
            const queue = el("cr-queue");
            const editor = el("cr-editor");
            const queueTrigger = el("cr-open-queue");
            const editorTrigger = el("cr-open-editor");
            const queueBounds = queue.getBoundingClientRect();
            const mainBounds = el("cr-main").getBoundingClientRect();
            const editorBounds = editor.getBoundingClientRect();
            check(queue.open && editor.open && !queue.matches(":modal") && !editor.matches(":modal") &&
              queueBounds.width > 0 && mainBounds.width > 0 && editorBounds.width > 0 &&
              queueBounds.right <= mainBounds.left && mainBounds.right <= editorBounds.left,
              "desktop starts with a non-overlapping question tree, question, and comments");
            check(!editorTrigger.getClientRects().length && el("cr-close-editor").offsetWidth > 0,
              "the persistent comment panel exposes its close control while the opener is hidden");
            queueTrigger.focus();
            queueTrigger.click();
            check(!queue.open && location.hash === fullHash, "the desktop tree toggle collapses the tree without changing the route");
            openDrawer("queue");
            closeDrawer("queue");
            check(document.activeElement === el("cr-open-queue") && location.hash === fullHash,
              "closing the question queue returns focus without changing the route");
            check(document.querySelector(".cr-summary").textContent.includes("判断不一致"), "disagreement summary");
            check(!el("review-comment-source"), "no live GitHub link for demo");
            check(el("cr-title").textContent === "哪些条件影响续订判断？" &&
              document.querySelector(".cr-law-title").textContent === first.title, "the reading prompt heads the question without replacing its provision name");
            check(document.querySelector(".cr-claim strong").textContent === "待核主张" &&
              document.querySelector(".cr-claim span").textContent === first.headline, "single question shows its claim");
            openDrawer("editor");
            check(!el("review-comment-target") && scope().hidden, "whole-question comments need no target selector or scope banner");
            check(verdict() instanceof HTMLFieldSetElement && !selectedAssessment(),
              "structured comment shows a native assessment group with no preselected answer");
            for (const id of [".review-comment-icon", "#review-comment-copy"]) {
              const bounds = document.querySelector(id + " svg").getBoundingClientRect();
              check(bounds.width >= 18 && bounds.width <= 30, "bounded icon width: " + id);
            }
            closeDrawer("editor");
            check(editorTrigger.offsetWidth > 0 && document.activeElement === editorTrigger && location.hash === fullHash,
              "closing the persistent comment panel exposes and focuses its opener without changing the route");
            check(document.querySelectorAll(".cr-model").length === 3, "three model cards");
            check(!document.querySelectorAll(".cr-model[open]").length, "all model cards start collapsed");
            const citation = () => document.querySelector(".cr-citation");
            check(citation().previousElementSibling.matches("blockquote") &&
              citation().querySelector("a").href === "https://lean-cn-law.com/review.html#" + first.id &&
              !citation().querySelector("span"), "citation immediately follows the quoted text and omits unknown dates");
            const compare = el("cr-toggle-comparison");
            compare.click();
            check(!el("cr-comparison").hidden && el("cr-model-list").hidden, "open comparison");
            check(el("cr-compare-select-0").value === "model-a" && el("cr-compare-select-1").value === "model-b",
              "prefer first disagreeing opinion over the adjacent agreeing opinion");
            const model = data.batches[0].replay.annotations.find(row => row.participant === "model-a").model;
            check(el("cr-compare-opinion-0").querySelector("strong").textContent === model, "header shows the underlying model");
            check(document.querySelector(".cr-summary").textContent.includes("判断不一致"), "retain disagreement summary");
            check(el("cr-compare-fields").querySelectorAll('[role="row"]').length === 10 &&
              el("cr-compare-fields").textContent.includes("—"), "align all fields and display missing entries");
            el("cr-compare-select-0").value = "model-c";
            fire(el("cr-compare-select-0"), "change");
            check(el("cr-compare-select-0").value === "model-c", "choose another opinion");
            el("cr-compare-select-1").value = "model-c";
            fire(el("cr-compare-select-1"), "change");
            check(el("cr-compare-select-0").value === "model-b" && el("cr-compare-select-1").value === "model-c",
              "selecting the other participant swaps columns and keeps distinct opinions");
            el("cr-compare-opinion-1").querySelector("button").click();
            check(editor.open && !editor.matches(":modal") && !scope().hidden && scope().dataset.target === "participant:model-c" &&
              document.activeElement === verdict().querySelector('input[name="assessment"]') && !selectedAssessment(),
              "compare comment action focuses the first assessment option without selecting it");
            check(/\bB\b/.test(scope().textContent) && scope().textContent.includes("model-c") &&
              scope().textContent.includes("复核示例引擎"), "opinion scope identifies the model letter, participant, and model name");
            assessment("depends").click();
            reason().value = "Participant draft";
            fire(reason(), "input");
            closeDrawer("editor");
            el("cr-compare-opinion-0").querySelector("button").click();
            check(scope().dataset.target === "participant:model-b" && !reason().value && !selectedAssessment(),
              "a different opinion has its own draft and no preselected assessment");
            closeDrawer("editor");
            compare.click();
            check(el("cr-comparison").hidden && !el("cr-model-list").hidden, "return to expandable model list");
            commentOnModel("model-c");
            check(editor.open && !editor.matches(":modal") && scope().dataset.target === "participant:model-c" &&
              document.activeElement === assessment("depends") && assessment("depends").checked && reason().value === "Participant draft",
              "comment action in the list restores the participant draft");
            closeDrawer("editor");
            openDrawer("editor");
            check(!scope().hidden && scope().dataset.target === "participant:model-c", "the comment panel keeps the selected opinion");
            check(el("review-comment-return").textContent.includes("返回整题"), "the opinion scope offers a return to the whole question");
            el("review-comment-return").click();
            check(scope().hidden && !reason().value && !selectedAssessment() &&
              document.activeElement === verdict().querySelector('input[name="assessment"]'),
              "returning to the whole question restores its own empty draft and assessment focus");
            reason().value = "Draft text";
            fire(reason(), "input");
            closeDrawer("editor");
            el("cr-toggle-models").click();
            check(document.querySelectorAll(".cr-model[open]").length === 3, "expand all");
            el("cr-toggle-models").click();
            check(!document.querySelectorAll(".cr-model[open]").length, "collapse all");
            openDrawer("queue");
            el("cr-filter-split").click();
            check(document.querySelectorAll(".cr-question").length === 1 && el("cr-next").disabled, "disputed filter");
            el("cr-filter-all").click();
            document.querySelector(`[data-question="${data.batches[0].questions[1].id}"]`).click();
            check(queue.open && !queue.matches(":modal") && !editor.open && document.activeElement === el("cr-title"),
              "desktop selection preserves the collapsed comment panel and focuses the question title");
            openDrawer("editor");
            check(reason().value === "", "other question has no draft");
            check(citation().querySelector("span").textContent.includes(data.batches[0].questions[1].date),
              "listed effective date appears by the source link");
            document.querySelector(`[data-question="${first.id}"]`).click();
            check(queue.open && editor.open && !editor.matches(":modal") && document.activeElement === el("cr-title") &&
              reason().value === "Draft text", "desktop selection keeps the expanded comment panel and restores the question draft");
            closeDrawer("editor");
            openDrawer("queue");
            const select = el("cr-batch");
            select.value = "pairs";
            fire(select, "change");
            check(!reason().value, "different batch with same question id is isolated");
            check(el("review-comment-source").href.endsWith("discussions/1023#discussioncomment-20350745"), "pair routing");
            check(!el("unsafe") && document.querySelectorAll(".cr-sides blockquote").length === 2, "plain-text paired provisions");
            check(document.querySelector(".cr-claim strong").textContent === "规范涉及主体" &&
              document.querySelector(".cr-claim span").textContent === "用人单位", "paired provisions show the regulated actor");
            openDrawer("editor");
            check(assessment("conflict") && !assessment("conflict").disabled && !selectedAssessment(),
              "a paired question offers a conflict option and leaves the assessment empty");
            assessment("conflict").click();
            check(selectedAssessment() === assessment("conflict"), "the paired question can select potential conflict");
            closeDrawer("editor");
            const summary = document.querySelector(".cr-summary");
            check(summary.textContent.includes("有待核事项") && summary.textContent.includes("待核反例") &&
              !summary.textContent.includes("有分歧"), "agreement with a counterexample requires verification");
            el("cr-filter-split").click();
            check(!document.querySelectorAll(".cr-question").length, "shared counterexamples are not a judgment split");
            select.value = "demo-labor";
            fire(select, "change");
            closeDrawer("queue");
            openDrawer("editor");
            check(reason().value === "Draft text", "batch retains draft");
            closeDrawer("editor");
            el("cr-language").click();
            check(confirmed === 1 && location.hash === fullHash, "language switch guards drafts");
            openDrawer("editor");
            assessment("yes").click();
            el("review-comment-save").click();
            check(el("cr-progress-bar").value === 1, "save updates progress");
            closeDrawer("editor");
            openDrawer("queue");
            el("cr-filter-unreviewed").click();
            check(document.querySelectorAll(".cr-question").length === 2, "unreviewed filter");
            closeDrawer("queue");
            openDrawer("editor");
            reason().value = "Unsaved @draft";
            fire(reason(), "input");
            el("review-comment-copy").click();
            await tick();
            const markdown = el("review-comment-copy-fallback").value;
            check(markdown.includes("Unsaved") && !markdown.includes("@draft"), "safe markdown fallback");
            closeDrawer("editor");
            el("cr-export").click();
            const exported = readDownload(download);
            check(exported.comments.length === 1 && exported.comments[0].reason === "Draft text", "only saved comment exported");
            check(exported.comments[0].batch.replay_sha256 === data.batches[0].sha256, "export version identity");
            el("cr-share").click();
            await tick();
            check(el("cr-share-fallback").value === "https://lean-cn-law.com/cross-review.html" + fullHash, "portable public link");
            el("cr-refresh").click();
            await tick();
            check(calls.length === 2 && calls[0][0] === "https://raw.githubusercontent.com/author/lean-cn-law/" +
              "a".repeat(40) + "/docs/review/cross-review/demo-labor/replay.json", "portable fetch path");
            check(calls[1][0].endsWith("/demo-labor/questions.jsonl"), "portable question path");
            check(calls[0][1].credentials === "omit" && calls[0][1].referrerPolicy === "no-referrer", "portable request privacy");
            check(reason().value === "Unsaved @draft" && !el("cr-notice").hidden, "offline refresh retains edit");
            openDrawer("editor");
            location.hash = fullHash.slice(0, -64) + "0".repeat(64);
            await waitFor(() => el("comments").hidden && !el("cr-editor").open,
              "unavailable version closes the comment drawer and hides its form");
            check(location.hash.endsWith("0".repeat(64)), "does not silently replace unavailable version");
            el("cr-open-current").click();
            check(reason().value === "Unsaved @draft", "explicitly returning to original version keeps draft");
            location.hash = "#batch=obsolete";
            await waitFor(() => el("cr-notice").textContent.includes("已失效"), "stale route");
            const reference = data.batches[0].questions[2];
            location.hash = fullHash.replace(first.id, reference.id);
            await waitFor(() => !el("comments").hidden, "open reference question");
            check(document.querySelector(".cr-claim strong").textContent === "待核引用" &&
              document.querySelector(".cr-claim span").textContent === reference.headline, "reference question shows the cited rule");
        """
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory, "cross-review.html")
            page.write_text(self.build_page(payload, mock, probe), encoding="utf-8")
            self.visit(directory, page.as_uri())

    def test_bilingual_sample_notes_and_example_limit(self):
        payload = dict(portable=True, batches=[self.demo], stale=[])
        for lang, scope, counting, limitation, demo_label in (
            ("zh", "不代表裁判比例", "记录数不等于人数", "不代表已获法学复核", "模拟示例"),
            ("en", "Not a court outcome rate", "records do not establish the number of people",
             "not a legally reviewed finding", "Demo"),
        ):
            with self.subTest(lang=lang), tempfile.TemporaryDirectory() as directory:
                probe = """
                    const visible = id => el(id).getClientRects().length > 0;
                    for (const tab of ["cr-stats-model", "cr-stats-human", "cr-stats-model"]) {
                      el(tab).click();
                      check(visible("cr-stats-sample-note") && visible("cr-stats-counting-note"),
                        "both counting notes remain visible after switching views");
                      check(el("cr-stats-sample-note").textContent.includes(SCOPE) &&
                        el("cr-stats-counting-note").textContent.includes(COUNTING),
                        "translated scope and deduplication limits");
                      const badge = document.querySelector(".cr-demo");
                      check(badge && badge.getClientRects().length > 0 &&
                        badge.textContent.trim() === DEMO_LABEL,
                        "translated demo badge remains visible after switching views");
                    }
                    el("cr-next").click();
                    const details = el("cr-pitfalls");
                    if (!details.open) details.querySelector("summary").click();
                    const question = JSON.parse(el("cross-data").textContent).batches[0].questions[1];
                    const example = [...el("cr-pitfall-content").querySelectorAll("li")]
                      .find(row => row.textContent.includes(question.example));
                    check(example.getClientRects().length > 0 &&
                      example.querySelector("strong").textContent.includes(LIMITATION),
                      "the unchanged example and translated limitation are visible together");
                """.replace("SCOPE", json.dumps(scope)).replace("COUNTING", json.dumps(counting)).replace(
                    "LIMITATION", json.dumps(limitation)).replace("DEMO_LABEL", json.dumps(demo_label))
                page = Path(directory, "cross-review.html")
                page.write_text(self.build_page(payload, "", probe, lang), encoding="utf-8")
                self.visit(directory, page.as_uri())

    def test_judgment_distribution_and_imported_opinions(self):
        payload = dict(portable=True, batches=[self.demo], stale=[])
        mock = r"""
            let download;
            URL.createObjectURL = blob => { download = blob; return "blob:local"; };
            const anchorClick = HTMLAnchorElement.prototype.click;
            HTMLAnchorElement.prototype.click = function() {
              if (!this.download) anchorClick.call(this);
            };
        """
        probe = r"""
            const batch = JSON.parse(el("cross-data").textContent).batches[0];
            const [first, second, third] = batch.questions;
            const models = batch.replay.annotations.filter(row => row.id === first.id);
            const findRow = choice => document.querySelector(`.cr-distribution-row[data-choice="${choice}"]`);
            const count = choice => findRow(choice).querySelector(".cr-stats-count").textContent.trim();
            const percent = choice => findRow(choice).querySelector("strong").textContent.trim();
            const fillRatio = choice => {
              const track = findRow(choice).querySelector(".cr-bar");
              return track.querySelector("i").getBoundingClientRect().width / track.getBoundingClientRect().width;
            };
            const total = () => el("cr-stats-total")?.textContent.trim();
            const reasons = () => el("cr-stats-reasons").textContent;
            const feedback = () => el("cr-stats-feedback").textContent.trim();
            const checkCountingNotes = () => {
              const sample = el("cr-stats-sample-note");
              const counting = el("cr-stats-counting-note");
              check(sample.getClientRects().length > 0 && counting.getClientRects().length > 0,
                "sample scope and deduplication notes stay visible in both views");
              check(sample.textContent.includes("Not a court outcome rate") &&
                counting.textContent.includes("one opinion per declared participant ID") &&
                counting.textContent.includes("deduplicated by page ID") &&
                counting.textContent.includes("records do not establish the number of people"),
                "both samples disclose their scope and distinct counting limits");
            };
            const field = (name, value, event = "input") => {
              const node = el("review-comment-" + name);
              node.value = value;
              fire(node, event);
            };
            const exportComments = async () => {
              el("cr-export").click();
              return readDownload(download);
            };
            let pendingRead;
            const upload = (...bundles) => uploadComments(bundles, pendingRead);

            check(el("cr-stats").textContent && /model/i.test(el("cr-stats-model").textContent) &&
              /human/i.test(el("cr-stats-human").textContent), "English distribution controls");
            check(total() === "3" && /^2\b/.test(count("yes")) && percent("yes") === "66.7%",
              "two of three model opinions support the claim");
            checkCountingNotes();
            check(Math.abs(fillRatio("yes") - 2 / 3) < 0.02 && Math.abs(fillRatio("depends") - 1 / 3) < 0.02,
              "model bars show each judgment's share of the total");
            findRow("yes").click();
            const support = models.filter(row => row.assessment === "yes");
            const conditional = models.find(row => row.assessment === "depends");
            check(support.every(row => reasons().includes(row.reason) && reasons().includes(row.sources[0])) &&
              !reasons().includes(conditional.reason), "model reasoning and sources are grouped by judgment");
            findRow("depends").click();
            check(reasons().includes(conditional.reason) && !reasons().includes(support[0].reason),
              "selecting another judgment changes the model opinions shown");

            el("cr-stats-human").click();
            check(total() === "0" && el("cr-stats-add").offsetWidth > 0, "human distribution starts empty with a visible import button");
            checkCountingNotes();
            openDrawer("editor");
            assessment("yes").click();
            field("reason", "Unsaved whole-question draft");
            check(total() === "0", "unsaved whole-question draft is excluded");
            commentOnModel("model-a");
            check(el("review-comment-scope").dataset.target === "participant:model-a" && !el("review-comment-reason").value,
              "commenting on a model starts with its own empty draft");
            assessment("unknown").click();
            field("reason", "Saved comment on a model");
            el("review-comment-save").click();
            check(total() === "0", "saved comment on one model is excluded");
            el("review-comment-return").click();
            check(el("review-comment-scope").hidden && el("review-comment-reason").value === "Unsaved whole-question draft" &&
              assessment("yes").checked && document.activeElement === assessment("yes"),
              "returning to the whole question restores the unfinished judgment and its focus");
            el("review-comment-save").click();
            closeDrawer("editor");
            check(total() === "1" && percent("yes") === "100%", "saving the whole question adds one vote");
            const original = await exportComments();
            check(original.schema === "cross-review-comments/1" && /^[0-9a-f]{32}$/.test(original.reviewer_id) &&
              original.comments.length === 2, "real export has a reviewer ID and both comment targets");

            openDrawer("editor");
            assessment("no").click();
            field("reason", "Updated whole-question reason");
            el("review-comment-save").click();
            closeDrawer("editor");
            check(total() === "1" && !findRow("yes") && percent("no") === "100%",
              "overwriting a saved judgment refreshes the same vote");
            const latest = await exportComments();
            check(latest.reviewer_id === original.reviewer_id, "reviewer ID persists across exports");
            const whole = latest.comments.find(record => record.target.kind === "question");
            const participant = latest.comments.find(record => record.target.kind === "participant");
            const bundle = (id, comment) => ({schema: latest.schema, reviewer_id: id.repeat(32), comments: [comment]});
            const peerRecord = {...whole, assessment: "yes", reason: "Peer reason <em id='injected-opinion'>literal</em>",
              evidence: "Peer evidence"};
            const peer = bundle("a", peerRecord);
            const withBatch = changes => ({...peerRecord, batch: {...peerRecord.batch, ...changes}});
            const withQuestion = changes => ({...peerRecord, question: {...peerRecord.question, ...changes}});
            upload(peer, peer, latest, bundle("b", participant), {schema: latest.schema, comments: [peerRecord]},
              bundle("c", withBatch({id: "another-batch"})), bundle("d", withBatch({demo: false})),
              bundle("e", withBatch({round: batch.replay.round + 1})), bundle("f", withBatch({replay_sha256: "0".repeat(64)})),
              bundle("1", withQuestion({key: "0".repeat(first.key.length)})),
              bundle("2", withQuestion({edition: "0".repeat(first.edition.length)})));
            await waitFor(() => /^Imported \d+ /.test(feedback()), "complete reading multiple selected files");
            check(total() === "2", "import counts only the local and matching external reviewers: " + feedback());
            check(/^1\b/.test(count("yes")) && percent("yes") === "50%" && percent("no") === "50%",
              "human distribution uses the two unique whole-question votes");
            check(Math.abs(fillRatio("yes") - 0.5) < 0.02 && Math.abs(fillRatio("no") - 0.5) < 0.02,
              "human bars show the equal shares from two different judgments");
            findRow("yes").click();
            check(reasons().includes(peerRecord.reason) && reasons().includes(peerRecord.evidence) && !el("injected-opinion") &&
              !reasons().includes(whole.reason), "external reasoning and evidence are rendered as text in their own judgment");
            findRow("no").click();
            check(reasons().includes(whole.reason) && !reasons().includes(peerRecord.evidence), "the updated local opinion stays separate");

            const firstFeedback = feedback();
            upload(peer);
            await waitFor(() => feedback() !== firstFeedback && /duplicate/i.test(feedback()), "repeat import reports a duplicate");
            check(total() === "2", "repeat import does not add a vote");
            upload(bundle("a", {...peerRecord, reason: "Conflicting revision", assessment: "unknown"}));
            await waitFor(() => /conflict/i.test(feedback()), "conflicting content from the same reviewer is reported");
            findRow("yes").click();
            check(total() === "2" && !findRow("unknown") && reasons().includes(peerRecord.reason),
              "a conflicting import leaves the existing opinion in place");

            el("cr-next").click();
            el("cr-stats-human").click();
            check(total() === "0", "another question has no human judgments");
            el("cr-prev").click();
            el("cr-stats-human").click();
            check(total() === "2", "returning to the original question restores its distribution");
            el("cr-stats-clear").click();
            check(total() === "1" && !findRow("yes") && findRow("no"), "clearing imports preserves the local judgment");

            let finishRead;
            pendingRead = new Promise(resolve => { finishRead = resolve; });
            upload(peer);
            el("cr-next").click();
            el("cr-stats-human").click();
            check(total() === "0" && !feedback(), "an import in progress does not affect the next question");
            el("cr-prev").click();
            el("cr-stats-human").click();
            check(total() === "1", "returning before the file read finishes still shows the local judgment");
            openDrawer("queue");
            const lawSummary = el("cr-list").querySelector(`[data-question="${third.id}"]`)
              .closest(".cr-law").querySelector(":scope > summary");
            const lawPath = lawSummary.parentElement.dataset.path;
            lawSummary.focus();
            check(lawPath && document.activeElement === lawSummary, "focus an identified law branch before the import completes");
            finishRead();
            pendingRead = undefined;
            await waitFor(() => total() === "2" && /^Imported 1 /.test(feedback()),
              "finishing the import updates the reopened question and its feedback");
            check(percent("yes") === "50%" && percent("no") === "50%", "the reopened question redraws its distribution");
            const focused = document.activeElement;
            check(focused?.isConnected && focused.matches(".cr-law > summary") && focused.parentElement.dataset.path === lawPath,
              "finishing the import preserves the focused law branch in the question tree");
            closeDrawer("queue");
            el("cr-next").click();
            el("cr-stats-human").click();
            check(total() === "0" && !feedback(), "the completed import leaves the next question unchanged");

            const secondRow = () => document.querySelector(`.cr-question[data-question="${second.id}"]`);
            openDrawer("queue");
            check(/Models.*Agreement/.test(secondRow().textContent), "the second question has model agreement");
            el("cr-filter-split").click();
            check(!secondRow(), "model agreement excludes the second question from the disputed filter at first");
            closeDrawer("queue");
            const secondOpinion = withQuestion({id: second.id, key: second.key, edition: second.edition,
              title: second.title, source_url: second.question_url});
            upload(bundle("a", secondOpinion), bundle("b", {...secondOpinion, assessment: "no"}));
            await waitFor(() => total() === "2", "both external judgments appear for the second question");
            openDrawer("queue");
            check(/Human reviews differ/.test(secondRow()?.textContent),
              "human disagreement adds the model-agreed question to the disputed filter");
            closeDrawer("queue");
            el("cr-stats-clear").click();
            openDrawer("queue");
            check(!secondRow() && total() === "0", "clearing external judgments removes that dispute from the filter");
        """
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory, "cross-review.html")
            page.write_text(self.build_page(payload, mock, probe, "en"), encoding="utf-8")
            self.visit(directory, page.as_uri())

    def test_pitfalls_show_versioned_review_evidence(self):
        first, second, third = self.demo["questions"]
        first = dict(first, objection="", links=[dict(kind="objection", source="https://example.invalid/review")])
        second = dict(second, links=[
            dict(kind="objection", source="discussions/446#discussioncomment-123", pr=123,
                 note="Public review note <em id='injected-review'>literal</em>", reviewer="Public reviewer",
                 edition="older-edition"),
            dict(kind="opinion", source="https://example.invalid/review", note="External URL must be excluded"),
            dict(kind="opinion", source="issues/446/../../invalid", note="Unexpected path must be excluded"),
            dict(kind="opinion", source="issues/446#comment\n", note="Multiline path must be excluded"),
        ])
        shared = "Shared model counterexample for this question"
        annotations = []
        for row in self.demo["replay"]["annotations"]:
            if row["id"] == first["id"]:
                row = dict(row, objections=[], counterexamples=[], open_questions=[])
            if row["id"] == second["id"] and row["participant"] in {"model-a", "model-b"}:
                row = dict(row, counterexamples=[shared])
            annotations.append(row)
        demo = dict(self.demo, questions=[first, second, third], replay=dict(self.demo["replay"], annotations=annotations))
        payload = dict(portable=True, batches=[demo], stale=[])
        mock = r"""
            let download;
            URL.createObjectURL = blob => { download = blob; return "blob:local"; };
            const anchorClick = HTMLAnchorElement.prototype.click;
            HTMLAnchorElement.prototype.click = function() {
              if (!this.download) anchorClick.call(this);
            };
        """
        probe = r"""
            const [first, question] = JSON.parse(el("cross-data").textContent).batches[0].questions;
            const details = () => el("cr-pitfalls");
            const content = () => el("cr-pitfall-content");
            const notes = () => content().textContent;
            const queueRow = id => el("cr-list").querySelector(`[data-question="${id}"]`);
            const field = (name, value, event = "input") => {
              const node = el("review-comment-" + name);
              node.value = value;
              fire(node, event);
            };
            const tag = value => el("review-comment-form").querySelector(`input[value="${value}"]`).click();
            const openPitfalls = () => {
              check(!details().open, "pitfalls starts collapsed for the current question");
              details().querySelector("summary").click();
              check(details().open && content().getClientRects().length > 0, "expand the current question's pitfalls");
            };

            el("cr-next").click();
            openPitfalls();
            check(notes().includes(question.objection) && notes().includes(question.summary) && notes().includes(question.example),
              "show Article 97's existing objection, correction scope, and example from the question packet");
            const example = [...content().querySelectorAll("li")].find(row => row.textContent.includes(question.example));
            check(example.querySelector("strong").textContent.includes("not a legally reviewed finding"),
              "the verbatim example is shown with its legal-review limitation");
            const sharedRows = [...content().querySelectorAll("li")].filter(row => row.textContent.includes("Shared model counterexample"));
            check(sharedRows.length === 1 && ["model-a", "model-b"].every(name => sharedRows[0].textContent.includes(name)) &&
              !sharedRows[0].textContent.includes("model-c"), "group identical counterexamples while retaining their actual participants");
            const repo = "https://github.com/lean-cn-law/lean-cn-law/";
            const links = [...content().querySelectorAll("a")].map(link => link.href);
            check(links.length === 5 && ["discussions/446#discussioncomment-123", "pull/123",
              `blob/main/${question.proof}#L${question.line}`,
              "issues/1854#issuecomment-7672127671", "discussions/1838#discussioncomment-20367700"]
              .every(path => links.includes(repo + path)) && notes().includes(question.theorems[0]),
              "show validated review links, the main-branch Lean proof, and the two method links");
            check(notes().includes("Public review note <em id='injected-review'>literal</em>") && !el("injected-review") &&
              notes().includes("Different corpus edition") && notes().includes("older-edition") &&
              !notes().includes("must be excluded"), "public review metadata stays plain text and invalid sources are excluded");
            details().querySelector("summary").click();
            el("cr-filter-leads").click();
            check(queueRow(question.id) && !queueRow(first.id), "flags include documented leads but exclude a plain summary and invalid source");
            queueRow(question.id).click();
            check(details().open, "selecting a flagged question automatically expands its pitfalls");
            el("cr-filter-all").click();

            openDrawer("editor");
            commentOnModel("model-a");
            assessment("yes").click();
            field("reason", "Participant-only note");
            tag("wrong_source");
            el("review-comment-save").click();
            el("review-comment-return").click();
            assessment("depends").click();
            field("reason", "Local tagged reasoning");
            field("evidence", "Local tagged evidence");
            tag("missing_premise");
            check(!notes().includes("Local tagged reasoning") && !notes().includes("Participant-only note"),
              "pitfalls excludes drafts and comments on individual participants");
            el("review-comment-save").click();
            closeDrawer("editor");
            check(notes().includes("Missing premise") && notes().includes("Local tagged reasoning") &&
              notes().includes("Local tagged evidence"), "saving a tagged whole-question judgment adds its evidence");
            el("cr-export").click();
            const exported = readDownload(download);
            const record = exported.comments.find(item => item.target.kind === "question");
            const bundle = (id, comment) => ({schema: exported.schema, reviewer_id: id.repeat(32), comments: [comment]});
            const external = {...record, tags: ["needs_evidence"], reason: "Imported tagged reasoning", evidence: "Imported tagged evidence"};
            const untagged = {...record, tags: [], reason: "Untagged review reason"};
            const wrongEdition = {...external, question: {...record.question, edition: "another-edition"}, reason: "Wrong edition reasoning"};
            el("cr-stats-human").click();
            uploadComments([bundle("a", external), bundle("b", untagged), bundle("c", wrongEdition)]);
            await waitFor(() => notes().includes("Imported tagged evidence"), "the completed import updates the open pitfalls panel");
            check(el("cr-stats-total").textContent.trim() === "3" && notes().includes("More evidence") &&
              notes().includes("Imported tagged reasoning") && !notes().includes("Untagged review reason") &&
              !notes().includes("Wrong edition reasoning"), "only compatible whole-question reviews with tags appear in pitfalls");

            el("cr-next").click();
            openPitfalls();
            check(!notes().includes(question.objection) && !notes().includes("Shared model counterexample") &&
              !notes().includes("Imported tagged reasoning") && !notes().includes("Public review note"), "pitfall evidence stays on its own question");
            el("cr-prev").click();
            openPitfalls();
            check(notes().includes("Imported tagged reasoning") && notes().includes("Local tagged reasoning"),
              "returning to the question restores its own pitfall notes");
            el("cr-stats-human").click();
            el("cr-stats-clear").click();
            check(!notes().includes("Imported tagged reasoning") && notes().includes("Local tagged reasoning") &&
              notes().includes(question.objection), "clearing imports also removes their pitfall notes and retains local and historical evidence");

            el("cr-prev").click();
            el("cr-stats-human").click();
            const firstOpinion = {...external, question: {...record.question, id: first.id, key: first.key,
              edition: first.edition, title: first.title, source_url: first.question_url}};
            uploadComments([bundle("a", firstOpinion)]);
            await waitFor(() => notes().includes("Imported tagged reasoning"), "import a compatible tagged review for the summary-only question");
            el("cr-filter-leads").click();
            check(queueRow(first.id), "a compatible tagged whole-question review adds the question to the flags filter");
            el("cr-stats-clear").click();
            check(!queueRow(first.id), "clearing the only tagged review removes the question from the flags filter");
        """
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory, "cross-review.html")
            page.write_text(self.build_page(payload, mock, probe, "en"), encoding="utf-8")
            self.visit(directory, page.as_uri())

    def test_question_tree_groups_laws_and_preserves_folds(self):
        first, second, third = self.demo["questions"]
        unclassified = dict(third, title="待核《劳动合同法实施条例》引用")
        del unclassified["dep"]
        mixed = dict(self.demo, id="mixed", sha256="e" * 64,
                     questions=[first, dict(second, dep="行政法"), unclassified])
        payload = dict(portable=True, batches=[self.demo, mixed], stale=[])
        probe = r"""
            const fields = () => [...el("cr-list").querySelectorAll("details.cr-field")];
            const summary = branch => branch.querySelector(":scope > summary");
            const named = (branches, name) => branches.find(branch => summary(branch).textContent.includes(name));
            const laws = field => [...field.querySelectorAll("details.cr-law")];
            const questions = branch => [...branch.querySelectorAll(".cr-question")];
            const setOpen = async (branch, wanted) => {
              if (branch.open === wanted) return;
              const toggled = new Promise(resolve => branch.addEventListener("toggle", resolve, {once: true}));
              summary(branch).click();
              await toggled;
              check(branch.open === wanted, "the tree branch responds to its summary");
            };

            openDrawer("queue");
            const social = () => named(fields(), "社会法");
            const contract = () => laws(social()).find(law => /劳动合同法(?!实施条例)/.test(summary(law).textContent));
            const regulation = () => named(laws(social()), "劳动合同法实施条例");
            check(fields().length === 1 && social() && laws(social()).length === 2,
              "the demo groups two laws under Social Law");
            check(questions(social()).length === 3 && questions(contract()).length === 2 && questions(regulation()).length === 1,
              "the demo law branches own the right questions");
            await setOpen(regulation(), true);
            await setOpen(regulation(), false);
            el("cr-filter-split").click();
            check(questions(el("cr-list")).length === 1 && !regulation(), "the disputed filter removes empty law branches");
            el("cr-filter-all").click();
            check(regulation() && !regulation().open && questions(regulation()).length === 1,
              "the law branch remains folded after filtering out and restoring it");

            el("cr-batch").value = "mixed";
            fire(el("cr-batch"), "change");
            const administrative = () => named(fields(), "行政法");
            const other = () => named(fields(), "Unclassified");
            check(fields().length === 3 && [social(), administrative(), other()].every(field => field && questions(field).length === 1),
              "the tree separates the supplied fields and groups the missing field under Unclassified");
            check(named(laws(administrative()), "劳动合同法") && laws(other()).length === 1 && named(laws(other()), "Other questions"),
              "only a book-title prefix creates a law branch");
            await setOpen(administrative(), true);
            await setOpen(administrative(), false);
            el("cr-filter-split").click();
            check(fields().length === 1 && social(), "the disputed filter also removes empty field branches");
            el("cr-filter-all").click();
            check(fields().length === 3 && !administrative().open, "the administrative branch remains folded after the filter changes");
        """
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory, "cross-review.html")
            page.write_text(self.build_page(payload, "", probe, "en"), encoding="utf-8")
            self.visit(directory, page.as_uri())

    def test_renamed_portable_file_switches_language_in_place(self):
        payload = dict(portable=True, batches=[self.demo], stale=["obsolete"])
        mock = r"""
            const calls = [];
            window.fetch = url => { calls.push(url); throw new Error("Unexpected request"); };
        """
        probe = r"""
            const batch = JSON.parse(el("cross-data").textContent).batches[0];
            const fullHash = "#batch=" + batch.id + "&q=" + batch.questions[0].id + "&v=" + batch.sha256;
            const lang = new URLSearchParams(location.search).get("lang");
            const switcher = el("cr-language");
            const destination = new URL(switcher.href);
            check(location.hash === fullHash && destination.hash === fullHash, "preserve complete version fragment");
            check(destination.pathname === location.pathname && location.pathname.endsWith("/review-copy.html"),
              "language switch stays in the renamed file");
            check(!calls.length, "language switch stays offline");
            if (lang === "fr") {
              check(document.documentElement.lang === "zh-CN" && destination.search === "?lang=en",
                "ignore an unsupported language and use the generated language");
              switcher.click();
              return;
            }
            if (lang === "en") {
              check(document.documentElement.lang === "en" && document.title.startsWith("Cross-review workspace") &&
                el("cr-list-title").textContent === "Questions by field" && destination.search === "?lang=zh",
                "the same file renders in English");
              location.hash = "#batch=obsolete";
              await waitFor(() => el("comments").hidden, "English stale route");
              check(el("cr-content").querySelector("a").href === "https://lean-cn-law.com/en/review.html",
                "English stale page points to the official review page");
              location.hash = fullHash;
              await waitFor(() => !el("comments").hidden, "restore pinned English route");
              switcher.click();
              return;
            }
            check(lang === "zh" && document.documentElement.lang === "zh-CN" &&
              document.title.startsWith("交叉复核工作台") && el("cr-list-title").textContent === "问题树",
              "the same file switches back to Chinese");
            location.hash = "#batch=obsolete";
            await waitFor(() => el("comments").hidden, "Chinese stale route");
            check(el("cr-content").querySelector("a").href === "https://lean-cn-law.com/review.html",
              "Chinese stale page points to the official review page");
        """
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory, "review-copy.html")
            page.write_text(self.build_page(payload, mock, probe), encoding="utf-8")
            self.visit(directory, page.as_uri() + "?lang=fr")

    def test_intermediate_width_keeps_tree_and_opens_modal_comments(self):
        payload = dict(portable=True, batches=[self.demo], stale=[])
        probe = r"""
            check(matchMedia("(min-width: 1000px)").matches && !matchMedia("(min-width: 1200px)").matches,
              "exercise the intermediate layout between the two panel breakpoints");
            const queue = el("cr-queue");
            const editor = el("cr-editor");
            check(queue.open && !queue.matches(":modal") && !editor.open && el("cr-open-editor").offsetWidth > 0,
              "the question tree stays visible and comments start collapsed at intermediate widths");
            openDrawer("editor");
            check(queue.open && !queue.matches(":modal"), "opening modal comments does not collapse the question tree");
            closeDrawer("editor");
            check(queue.open && document.activeElement === el("cr-open-editor"),
              "closing modal comments keeps the tree open and restores focus");
        """
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory, "cross-review.html")
            page.write_text(self.build_page(payload, "", probe, "en"), encoding="utf-8")
            self.visit(directory, page.as_uri(), "1199,900")

    def test_live_refresh_and_digest_mismatch_in_english(self):
        # A published index may reorder keys even when the remote files match both digests.
        index_replay = dict(reversed(self.demo["replay"].items()))
        payload = dict(portable=False, batches=[dict(self.demo, replay=index_replay)], stale=[])
        replay = base64.b64encode(self.replay_bytes).decode()
        questions = base64.b64encode(self.question_bytes).decode()
        mock = rf"""
            const calls = [];
            let mismatch = "";
            let offlineIndex = false;
            let downloads = 0;
            const anchorClick = HTMLAnchorElement.prototype.click;
            HTMLAnchorElement.prototype.click = function() {{
              if (this.download) downloads++;
              else anchorClick.call(this);
            }};
            window.fetch = async (url, opts) => {{
              calls.push([url, opts]);
              if (url === "../cross-review-index.json") {{
                if (offlineIndex) throw new Error("Offline index");
                const index = JSON.parse(document.getElementById("cross-data").textContent);
                const batch = index.batches[0];
                if (mismatch === "questions") batch.prompts = {{[batch.questions[0].key]: "A revised display question?"}};
                return new Response(JSON.stringify(index));
              }}
              if (url.endsWith("/questions.jsonl")) {{
                if (mismatch === "questions") return new Response("{{}}");
                return new Response(Uint8Array.from(atob("{questions}"), c => c.charCodeAt(0)));
              }}
              if (mismatch === "replay") return new Response("{{}}");
              return new Response(Uint8Array.from(atob("{replay}"), c => c.charCodeAt(0)));
            }};
        """
        probe = r"""
            await waitFor(() => el("cr-source")?.textContent.includes("digests verified"), "verified live source");
            check(el("cr-title").textContent === el("cr-law-title").textContent && el("cr-law-title").hidden &&
              el("cr-title").textContent.length > 0, "verified replay with reordered keys keeps the original title");
            check(el("cr-list-title").textContent === "Questions by field", "English labels");
            check(calls.length === 3 && calls[1][0].includes("/lean-cn-law/lean-cn-law/main/"), "main replay path");
            check(calls[2][0].endsWith("/demo-labor/questions.jsonl"), "main question path");
            check(calls.every(([, options]) => options.cache === "no-store"), "no cache");
            check(!el("cr-queue").open && !el("cr-editor").open && !document.querySelector(".cr-model[open]") &&
              ["cr-open-queue", "cr-open-editor"].every(id => el(id).offsetWidth > 0), "mobile starts with drawers and model details closed");
            openDrawer("editor");
            el("review-comment-reason").value = "Local draft";
            fire(el("review-comment-reason"), "input");
            closeDrawer("editor");
            mismatch = "questions";
            el("cr-refresh").click();
            await waitFor(() => el("cr-notice").textContent.includes("question digest differs"), "question digest mismatch");
            check(el("cr-title").textContent === "A revised display question?" && !el("cr-law-title").hidden &&
              el("cr-list").textContent.includes("A revised display question?"), "refresh a reading prompt independently of the replay");
            el("cr-export").click();
            check(el("cr-notice").textContent.includes("question digest differs") &&
              el("cr-notice").textContent.includes("no saved comments"), "empty export keeps the question digest warning");
            mismatch = "replay";
            el("cr-refresh").click();
            await waitFor(() => el("cr-notice").textContent.includes("replay digest differs"), "digest mismatch message");
            check(el("cr-law-title").hidden && el("cr-title").textContent === el("cr-law-title").textContent,
              "removing a display prompt restores the original title");
            check(el("cr-source").textContent.includes("Bundled snapshot"), "fallback status");
            openDrawer("editor");
            check(el("review-comment-reason").value === "Local draft", "live mismatch keeps draft");
            assessment("yes").click();
            el("review-comment-save").click();
            closeDrawer("editor");
            el("cr-export").click();
            check(downloads === 1 && el("cr-notice").textContent.includes("replay digest differs") &&
              el("cr-notice").textContent.includes("download has started"), "download keeps the replay digest warning");
            offlineIndex = true;
            el("cr-refresh").click();
            await waitFor(() => el("cr-notice").textContent.includes("could not be refreshed"), "index failure message");
            el("cr-toggle-comparison").click();
            const row = el("cr-compare-fields").firstElementChild;
            const cells = row.querySelectorAll('[role="cell"]');
            check(cells[1].getBoundingClientRect().top > cells[0].getBoundingClientRect().top &&
              cells[1].querySelector(".cr-compare-mobile-name").offsetWidth > 0, "mobile stacks named opinions per field");
            check(document.documentElement.scrollWidth <= innerWidth, "mobile comparison fits the viewport");
            const deepLink = location.hash;
            for (const name of ["queue", "editor"]) {
              openDrawer(name);
              await waitFor(() => {
                const bounds = el("cr-" + name).getBoundingClientRect();
                return bounds.left >= 0 && bounds.right <= innerWidth && bounds.width > 0;
              }, "the mobile " + name + " fits the viewport");
              closeDrawer(name);
              check(document.activeElement === el("cr-open-" + name) && location.hash === deepLink,
                "the mobile " + name + " restores trigger focus and preserves the route");
            }
            openDrawer("queue");
            const second = el("cr-list").querySelectorAll(".cr-question")[1];
            check(second.getClientRects().length > 0, "the mobile tree exposes another question in the same law");
            second.click();
            check(!el("cr-queue").open && document.activeElement === el("cr-title") && location.hash !== deepLink,
              "mobile question selection closes the modal tree and focuses the newly selected question");
            openDrawer("editor");
            location.hash = deepLink;
            await waitFor(() => !el("cr-editor").open, "switching questions closes the active mobile comments modal");
            check(el("review-comment-reason").value === "Local draft", "returning to the previous question restores its saved comment");
        """
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory, "en/cross-review.html")
            page.parent.mkdir()
            page.write_text(self.build_page(payload, mock, probe, "en"), encoding="utf-8")
            handler = partial(Handler, directory=directory)
            with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    self.visit(directory, f"http://127.0.0.1:{server.server_port}/en/cross-review.html", "480,915")
                finally:
                    server.shutdown()
                    thread.join()


if __name__ == "__main__":
    unittest.main()
