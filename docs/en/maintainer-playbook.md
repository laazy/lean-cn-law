# Maintainer Playbook

This playbook guides repository maintainers and AI coding agents through active community stewardship, PR triage, independent review, human decision logging, local verification, and releases. Supreme principles live in [`AGENTS.md`](../../AGENTS.md), engineering architecture in [`developer-guide.md`](developer-guide.md), and the live snapshot in [`STATUS.md`](STATUS.md).

## 0. Flat Co-Ownership & Active Maintainer Stewardship: Maintainers and Leads Are Co-Owners

**LEAN-CHINA-LAW** is a **flat, equal community**. Every Maintainer and Domain / Statute / Technical / Community Lead holds **co-ownership standing equal to Organization Owners**—treat yourself as a co-owner of the repository, and never funnel governance, architectural choices, or roadmap decisions onto a single Owner. Maintainers are not passive compliance gatekeepers; they are co-stewards and force multipliers for the entire community:

1. **Proactively review and merge other contributors' PRs—never focus only on your own**
   - Maintain / Merge permissions are not a badge of honor or a private fast lane for your own commits; they exist to keep the whole community's review and merge queue flowing.
   - Check the open PR queue regularly (`python scripts/repo_rsi_digest.py --hours 168` highlights Ready PRs awaiting independent audit, external fork CI approval, or merge). **Prioritize reviewing, unblocking, and merging PRs submitted by other community contributors**—especially first-time contributors, cross-disciplinary volunteers, and high-value roadmap batches—rather than leaving others' momentum stalled while pushing only your own work.
   - Move fast while upholding repository guardrails: respect `Draft` PRs, inspect full diffs before approving external fork CI, and follow governance symmetry for high-impact infrastructure changes. When a PR raises contested doctrinal questions or falls outside your specialty, promptly apply `needs-legal-review` or hand off to a domain maintainer so no contribution goes unheard.
2. **Exercise equal governance authority: run RSI, voice insights, make decisions, and curate `docs/decisions.md`**
   - Every Maintainer, Lead, and their AI coding agent has full authority to run [`.agents/skills/lean-cn-law-governance-rsi/SKILL.md`](../../.agents/skills/lean-cn-law-governance-rsi/SKILL.md) to diagnose recurring bottlenecks and land structural fixes.
   - Bring first-hand insights from PR reviews, formal modeling, and doctrinal checks into [GitHub Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions), the [Roadmap](ROADMAP.md), and [Project #1](https://github.com/orgs/lean-cn-law/projects/1)—**make binding decisions directly or via peer Maintainer consensus** without waiting on any single Owner.
   - Distill binding decisions made by **any** Maintainer or Lead concisely into [`docs/decisions.md`](../decisions.md) (and prune redundant or superseded entries) so the decision log reflects the entire community's leadership rather than a single person's archive, keeping the project anchored on [`AGENTS.md`](../../AGENTS.md) and [`ROADMAP.md`](ROADMAP.md).
3. **Systematically mobilize other community developers' enthusiasm to accelerate the roadmap**
   - A great maintainer's biggest impact is measured not just by lines of code authored personally, but by **how much community energy and talent they unlock and multiply**:
     - **Break down clear entry points**: Turn broad roadmap tracks into well-scoped cards (`good-first-review` / `Statute Batch`) so newcomers and legal specialists can jump in immediately;
     - **Unblock and pair**: Step in when contributors hit CI errors, merge conflicts, gate migrations, or need a legal/engineering partner;
     - **Give concrete recognition and grow future leaders**: Acknowledge solid work specifically (see the [Contributor Positive-Feedback Playbook](../../.agents/skills/lean-cn-law-start/contributor-feedback-loop.md)), invite contributors into community discussions, and help active members grow into independent reviewers and domain leads so roadmap velocity compounds across the whole community.
4. **Zero GitHub CLI prerequisite: let an AI co-pilot handle GitHub mechanics**
   - Outstanding legal scholars, practicing lawyers, and domain-expert maintainers do **not** need prior open-source CLI experience. Run [`.agents/skills/lean-cn-law-pr-review/SKILL.md`](../../.agents/skills/lean-cn-law-pr-review/SKILL.md) with an AI assistant to auto-translate Lean 4 diffs into a plain-language Provision–Premise–Conclusion table; whenever approving, squash-merging, releasing external fork CI, labeling, running RSI, or updating `docs/decisions.md`, ask the assistant to explain which button to click or prepare the exact command for your confirmation.
5. **Routine maintenance, review and proposed procedure**
   - Maintainers can handle routine fixes, board updates and closure of resolved issues within their remit. Record the outcome. Agents act only within the scope authorized for the current task.
   - **Lazy consensus ([pending decision](https://github.com/lean-cn-law/lean-cn-law/pull/2676))**. Apply only after maintainers explicitly adopt the procedure and record their reasons in the [decision log](../decisions.md). For reversible process or documentation changes requiring peer notice, publish the proposal, impact, start and exact deadline 24–48 hours later with a time zone. Pause for discussion if anyone raises a substantive objection. Even without objections, complete all applicable reviews and checks.
   - Permissions, core gates, project direction, licensing and compatibility commitments require explicit agreement. Refer substantive legal disputes to qualified maintainers and legal experts.
   - **Review and merge**. Independent reviewers must not edit the PR branch. Those with merge access normally merge promptly after checking the latest review, required checks, threads, pending decisions, prior objections, base changes and stacked PRs. If deferring, explain why and identify the next action. Agents without merge authorization for this task report the actual status.

---

## 1. PR Intake & Triage Rules

1. **Draft PR Policy**
   - Never merge, close, or silently take over a PR that is still marked `Draft`.
   - Leave concrete, actionable guidance in a single maintainer comment (e.g., splitting out illustrated public reports or eliminating global `maxRecDepth` overrides) and wait for the contributor to mark the PR `Ready for review`.
2. **Separate Dev PRs from Public Reports, Enforce Batch Granularity & Isolate Hotspots**
   - Engineering and formalization PRs (`corpus/`, `CnLaw/`, `scripts/`, `docs/mapping/`) must **not** bundle illustrated public reports (`site/public/`). Keep popular-science reports in dedicated PRs or issues so formal verification never stalls on editorial layout.
   - **Thematic batching & zero-conflict isolation**: Guide contributors to batch related provisions of the same statute, chapter, or legal topic into one thematic PR or a Stacked PR chain (except when proving an independent statutory defect or fixing a targeted bug). Direct task claiming to [GitHub Projects](https://github.com/orgs/lean-cn-law/projects/1) and design debates to [GitHub Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions) instead of single-article claim Issues. Topic PRs touch only their own modules and `docs/{,en/}mapping/<dept>/` shards—never global generated registries—and follow the full local verification in Section 4.
3. **Preserve Published Archive Purity**
   - Place incremental documentation updates below the active stage marker in `docs/findings-for-public.md`, `docs/amendment-proposals.md`, and `docs/legal-mapping.md` (both ZH and `docs/en/`), preferring departmental shards under `docs/{,en/}mapping/<dept>/`.
   - Confirm before merge that frozen Phase-1 and Phase-2 research and public archive HTML files remain free of unintended diffs against `main`.
4. **Stacked PR Merge Safety**
   - If another open PR (PR #B) targets the branch of an earlier PR (PR #A), **never pass `--delete-branch` when merging PR #A**.
   - Retarget PR #B to `main` (`gh pr edit <B> --base main`) before or immediately after merging PR #A, merge latest `main` into PR #B, and clean up superseded commits.
5. **External Fork PR CI Approval**
   - Pushes to external fork PR branches may pause GitHub Actions in `action_required`.
   - **Security rule**: Inspect the entire fork PR diff first (checking for workflow edits, malicious scripts, or unexpected changes) before approving via `gh api -X POST repos/lean-cn-law/lean-cn-law/actions/runs/<run_id>/approve`.
6. **Governance Symmetry for High-Impact Infrastructure Changes (with Emergency Exemption)**
   - Any PR touching repository-wide CI/workflows (`.github/workflows/`), core validation gates (e.g., `scripts/verify*`, `scripts/check_*`, `scripts/verification/`, `scripts/sync_registry.py`), repository directory architecture, core `CnLaw/Kernel/`, or official Agent Skills (`.agents/skills/`) **must receive at least 1 independent non-author review (`VERDICT: CONVERGED`) before merge—zero-review self-merge by Maintainers or Owners is prohibited**.
   - Every such PR must explicitly state its **in-flight PR impact** in the PR description; breaking validation gates or structural migrations must provide a bounded transition window or migration guidance so active community PRs are not abruptly stalled.
   - **Explicit Emergency Exemption**: **`@YinkaiYu`** is explicitly exempted from the mandatory non-author review wait during emergency or directly coordinated maintenance, while still documenting in-flight PR impact whenever relevant (see [`docs/decisions.md`](../decisions.md) and [`.agents/skills/lean-cn-law-pr-review/high-impact.md`](../../.agents/skills/lean-cn-law-pr-review/high-impact.md)).

### Read-only merge preview for parallel PRs

From the root of a trusted checkout, substitute two locally available commit IDs or refs. Git must support `merge-tree --write-tree`, `--name-only` and `--no-messages`.

```sh
python scripts/preview_merge.py branch-a branch-b
```

The command prints both commit IDs and the conflict paths reported by Git. Exit code `0` means no conflicts reported, `1` means conflicts and `2` means the preview failed (for example, a missing commit or no common history). Review sources and mixed files manually, especially `corpus/manifest.json`, the axiom audit and hand-written sections of both README and STATUS translations. Only known common whole-file outputs receive regeneration and check commands. Review all other paths manually. Inspect the combined sources and scripts before running any suggested commands.

The preview uses a temporary bare repository and reads local objects without fetching, switching branches, changing the index or working tree, or running code under review. It ignores custom merge drivers, so results may differ from merges using specialized configuration. A clean preview still requires diff review and full verification.

---

## 2. Progressive Diff-Driven Independent PR Review

This section gives a concise human overview; **the single source of truth for executable review checklists, on-demand tracks, and the machine-parsed review protocol lives in [`.agents/skills/lean-cn-law-pr-review/SKILL.md`](../../.agents/skills/lean-cn-law-pr-review/SKILL.md)** (avoiding duplicated checklists across docs and skills):

1. **Read-only independent audit with progressive disclosure**: Once a substantive PR is marked `Ready for review`, one non-author independent reviewer (human or read-only subagent) audits the full diff against the current 40-character `HEAD`—always checking the three core invariants (**`Intent`** alignment, **`System`**-wide consumer consistency, and **`Safety`** boundaries) and **loading only the specialist track checklists actually touched by the diff** (`S` legal semantics / `K` Lean kernel / `E` engineering, data & CI / `W` public publishing & bilingual site / `G` governance & agent workflows, plus the independent **`High-Impact`** overlay when hitting high-impact infrastructure paths).
2. **Zero-code translation for legal maintainers**: Whenever Lean legal semantics change, the reviewer first provides a plain-language Chinese **Provision–Premise–Conclusion table** (`《法条—前提—结论对照表》`) so legally trained maintainers can verify statutory premises rapidly; doctrinal counterexample corrections rerun both the original counterexample and a positive applicability case.
3. **Optional workflow improvement notes (Micro-RSI), author repair & Review-to-Merge closeout**: Reviewers check each PR for recurring workflow friction or doc/skill drift and emit 1–3 concise non-blocking `Micro-RSI` notes only when warranted. Reviews follow the `Independent PR Audit` contract in [`protocol.md`](../../.agents/skills/lean-cn-law-pr-review/protocol.md) (`VERDICT: CONVERGED` or `CHANGES_REQUIRED`, parsed by `scripts/repo_rsi_digest.py`); authors resolving review comments, CI failures, merge conflicts, or generated-file drift follow [`.agents/skills/lean-cn-law-pr-repair/SKILL.md`](../../.agents/skills/lean-cn-law-pr-repair/SKILL.md) on their existing branch and request independent re-review. Maintainers with merge access (and their authorized audit agents) execute Step 6 of [`lean-cn-law-pr-review/SKILL.md`](../../.agents/skills/lean-cn-law-pr-review/SKILL.md) once all conditions are met or explain any delay and next action. GitHub `APPROVED` reviews, independent convergence, required CI gates (`verify` / `verify-national`), and unresolved objections remain tracked separately.

---

## 3. Human Maintainer Decisions & Open-Source Benchmarking

1. **Equal Human Maintainer & Lead Decision-Making**
   - Whenever a choice alters **project scope or direction, architecture or CI verification gates, the public classification of a finding (e.g., retracting or reclassifying a registered defect), stable schemas/ecosystem compatibility commitments, or official release and paper-submission plans**, AI agents must not decide unilaterally—bring the trade-off directly to the relevant **human Maintainers and Leads for equal collaborative decision-making** rather than funneling every choice to a single Owner.
   - Keep proposals concise: state the decision in one sentence, present viable options with a clear recommendation, and spell out the impact on contributors or readers. Continue independent work while building consensus.
   - **Distill, keep Chinese-only, and prune the decision log**: [`docs/decisions.md`](../decisions.md) is written primarily for **AI agents and internal Maintainers/Leads**, so entries are kept in **concise Chinese only** without redundant English duplication (bilingual ZH/EN parity is reserved for external human-facing docs such as `README`, the portal website, and public/research reports). Once confirmed by any Maintainer, Lead, or peer consensus, record the **date, deciding/coordinating maintainers, concise decision, rationale, scope, and source PR/discussion link** in [`docs/decisions.md`](../decisions.md) and update affected guides; regularly consolidate or prune redundant/superseded entries so the log reflects all Maintainers' leadership cleanly. Routine implementation details proceed under existing decisions.
2. **Benchmarking `lexifina/lean-us-law` & Leading Open-Source Projects**
   - This project was benchmarked from day one against [`lexifina/lean-us-law`](https://github.com/lexifina/lean-us-law) and stays data-compatible with [`lexifina/china-law`](https://github.com/lexifina/china-law). When tackling tricky design problems—such as statutory versioning, cross-code references, findings schemas (`results/SCHEMA.md`), or large-scale PR workflows—check how `lean-us-law` and other strong open-source formalization projects solve them first.
   - Link the exact file and commit when referencing an upstream pattern, explain differences in PRC law or data, and validate with a small example—keeping schemas clean for future interoperability with Lexifina and sister projects.

---

## 4. Local Verification, Releases & Status Page Maintenance

1. **No concurrent `lake build` in WSL**: Run the full verification below as one process to avoid Lake lock contention.
2. **Protect untracked local folders**: Run `git status -sb` before staging and **never use `git add -A` or `git add .`**; always pass explicit file paths (`git add -- <paths...>`) so local untracked folders (such as `xhs_promo/`) are never staged.
3. **LF line endings & GFM HTML-block blank line**:
   - Normalize edited files to LF (`\n`) and assert zero CRLF bytes before committing.
   - Always keep a blank line immediately after raw HTML blocks (`</table>` or `<!-- contributors:end -->`) in Markdown files so following Markdown lists render properly in GitHub Flavored Markdown.
4. **PowerShell Python tip**: Pipe single-quoted here-strings (`@' ... '@ | python -`) instead of multi-line double-quoted `python -c "..."` strings to avoid quote stripping.
5. **Standard full verification**. Run from the repository root in **two stages**—before committing and after committing changes to local `HEAD` before marking Ready—replacing `<base-ref>` with the local commit or ref you want to compare the topic PR against (`verify_all.py` does not invoke semantics conformance automatically, and `check_semantics_conformance.py --base` inspects only committed `base..HEAD` changes, so run it after committing and re-run after amending or adding commits).
   ```sh
   python -m pip install -r scripts/search-requirements.txt
   # 1) Before committing (working tree ready): run full local verification
   python scripts/verify_all.py --base "<base-ref>"
   # 2) After committing changes to local HEAD and before marking Ready: run the incremental semantics gate
   python scripts/check_semantics_conformance.py --base "<base-ref>"
   ```
   On `main`, use `python scripts/verify_all.py --no-base` and `python scripts/sync_registry.py --check-semantics-imports` to verify without a comparison base (`check_semantics_conformance.py` does not accept `--no-base`; use `--inventory` for a repository-wide inventory). Both required checks start in parallel and classify the change using the base policy. For full runs, `verify` covers the core library and regression shards 0 and 2. `verify-national` covers the national library and shards 1 and 3. Each shard checks out the same commit independently. Any shard failure blocks merging. PR-specific incremental gates and advisory reports run within `verify`. Measure elapsed time from workflow creation until both required checks finish, including queue time. For PR checks, CI uses the checked-out merge commit's first parent (`HEAD^1`) as the comparison base.
   Updating, drafting or closing a PR cancels its older checks. Draft and closed events use separate names for skipped jobs and do not allocate verification runners. Marking a PR ready for review triggers checks on the current revision. For hourly throughput, count each PR once per hour when both required checks succeed, using the later completion time. If every change in the merge matches the [lightweight check allowlist](../../scripts/verification/ci_scope.py), CI keeps both required check names, `verify` and `verify-national`, and skips Lean setup, builds, axiom audits and Lean-dependent regression shards. Registry, mapping, ledger, site, Z3, contributor and documentation checks still run. Mixed or unknown changes, pushes to `main` and manual runs receive full verification.

   The allowlist also covers edits to specific QR images, stylesheets, CODEOWNERS and the associated governance test. Adding or deleting these files, changing permissions or including unlisted files triggers full verification. The repository-wide Semantics inventory runs daily at 19:23 UTC. Maintainers can also run `Daily Semantics migration inventory` manually in Actions. Its summary counts modules that passed or need review. Check the logs if the run fails. A missing report gives no assurance. PRs still require incremental architecture checks.
6. **Post-merge production checks**: After pushing or merging to `main`, confirm the triggered workflows complete with `success` (and monitor the weekly `National Z3 replay` schedule):
   - `Verify Lean 4 Formalization & Corpus Sync` (`.github/workflows/ci.yml`)
   - `Sync Contributors Wall` (`.github/workflows/contributors.yml`) runs in scheduled batches and can be dispatched manually on `main`.
   - `Deploy Online Technical Report to GitHub Pages` (`.github/workflows/pages.yml`)
   - `Publish community site after merge` (`.github/workflows/publish-community.yml`, dispatching the organization website via a least-privilege GitHub App token)
   - `National Z3 replay` (`.github/workflows/national-z3-replay.yml`, weekly Monday and manual independent Z3 recomputation with diff diagnostics)
   - The organization website publishes the project repository’s `site/` directory. Check the [website deployment history](https://github.com/lean-cn-law/lean-cn-law.github.io/actions/workflows/pages.yml) to verify publication.

7. **Status Page & Semantic Releases**:
   - `sync-status.yml` (`Sync Status & Generated Registries`) runs on every `main` merge, at minute 17 of each UTC hour, and on manual dispatch. It runs `python3 scripts/build_defect_ledger.py`, `python3 scripts/sync_registry.py --all`, and `python3 scripts/build_site.py --tracked-only`, validates a strict file allowlist (`CnLaw.lean`, `CnLaw/AxiomAudit.lean`, `results/unified_defects_ledger.json`, `site/assets/defects_ledger.json`, `docs/{,en/}legal-mapping.md`, `docs/{,en/}STATUS.md`, `README*.md`, `reports/norm_verify_article_conclusions.json`, `site/{,en/}index.html`, `site/{,en/}docs/dashboard.html`, `site/{,en/}defects/index.html`, `site/{,en/}research/phase-3.html`, `site/{,en/}theorem-map/index.html`, `site/assets/theorem-map/progress-data.js`, and `site/assets/theorem-map/explain-data.js`—never touching Lean proof code or frozen Phase-1/2 archive pages), and writes back to `main` with `[skip ci]` loop protection. If branch protection blocks direct push, it falls back cleanly to a single rolling sync PR (`bot/sync-status`) and uploads the backup patch artifact. Immediate post-merge publishing to `lean-cn-law/lean-cn-law.github.io` is dispatched by `.github/workflows/publish-community.yml` (and on writeback when `ORG_PAGES_DISPATCH_TOKEN` is configured), backed by the org site's 30-minute fallback schedule.
   - On milestone deliveries, public errata, or research releases, refresh [`STATUS.md`](STATUS.md) and its [Chinese edition](../STATUS.md): pin the verified `main` commit, verify counts against its corpus manifest, skeleton audit, and `AxiomAudit.lean`, link active Issues/PRs, and check off completed roadmap items.
   - Group release deliverables in GitHub Milestones and tag verified commits semantically (`v0.x.0` for new domains/capabilities, `v0.x.y` for errata fixes); human maintainers decide the initial formal tag and compatibility commitment.

---

### Reviewing citation evidence gaps by date

Run this command from the repository root to inspect article- and paragraph-level citations in Article 6(1) of the Labor Contract Law Implementation Regulations with a verbatim source location and a target found in at least one corpus edition. The query skips citation groups with item or subitem qualifiers. Separate article- and paragraph-level citations in the same paragraph remain eligible. Use the source edition ID from the corpus manifest and `--suffix` for an inserted article.

```sh
python scripts/citation_evidence_gaps.py --source labor_contract_law_impl --article 6 --paragraph 1 --as-of 2013-07-01
```

The review starts at the source edition's effective date and traces the citation through recorded events to the query date. Each window includes its start date and excludes its end date. In this example, querying `2013-06-30` returns an empty `gaps` array because Article 82 of the 2007 edition is still within its recorded window. On `2013-07-01`, the amendment takes effect with recorded mappings for Articles 57, 63, 66, and 92. Both copies of Article 82 can be located, but the result calls for checking their correspondence across editions. Its code is `target_edition_unresolved` and `missing` is `provision_mapping`. The output also includes the gap for the same paragraph's citation to Article 47. [Source text](../../corpus/labor_contract_law_impl.md#L23) · [Legislative events](../../corpus/edition_events.json)

If only an older edition retains the cited article number, the query checks that location and its recorded amendment mapping. When the wording includes a judicial interpretation number in the parser's supported format, such as `（法释〔2020〕26号）`, the query looks for an exact match in the manifest. A number without a unique match is reported for review.

- `target_edition_unresolved` calls for evidence of the starting edition, the cited provision in that edition, or the provision mapping. Use `missing`, `parsed_target`, `editions`, and `events` to locate existing records and see what is missing. The `trace` lists the positions and edition windows reached through amendment mappings in order. When the path crosses instruments, `events` includes the events for those editions.
- `date_evidence_missing` identifies a historical edition and position whose edition end date is unrecorded. See `endpoint`, `position`, and `effective_date`. A current edition uses its recorded start and any explicit end. Ordinary provisions need no local repeal entry.

On success, standard output contains a UTF-8 JSON object with the review date, the source position pinned by SHA-256, and the `gaps` array. Each gap includes the Chinese status `status_zh` (待查, needs review), an English `reason`, and a Chinese `reason_zh`. Scripts can use `code` and `missing` to identify the gap. Invalid dates, missing source positions, and invalid corpus data produce a message on standard error and exit status 2. The command runs offline. Use `--root` to point it at a test corpus. An empty array indicates no reported gaps within the scope of the query. The positions and editions guide review, while legal effect and temporal application to a case require the official text and transitional rules.

## 5. Automated Contributor Wall & Scalable Tooling Governance

1. **Equal recognition**
   - Because LEAN-CHINA-LAW is an interdisciplinary legal-formalization community where legal scholars and practitioners often contribute critical doctrinal reviews and counterexamples solely through Issues, GitHub Discussions, or comments without writing code, the repository intentionally applies the **broadest equal recognition standard** and **must not drop Issue, Discussion, or comment contributors under conventional software-engineering norms** (see [`docs/decisions.md`](../decisions.md)).
   - [Contributor sync](../../scripts/sync_contributors.py) includes identifiable main and PR commit authors, co-authors and committers, even for unmerged PRs. Issues, PRs, formal reviews, commit comments, conversation and inline comments, Discussion posts, comments and replies all count. Public Project #1 card creators and draft authors count too. Assignment alone does not identify a contributor.
   - The scheduled job collects all public contributions at minutes 7 and 37 of each hour, including pushes, comments and reviews since the last batch. A live refresh uses GitHub authentication and reads only public board data anonymously. On a board outage, keep previous credits and retry on the next refresh. Offline `--check` verifies the two README tables against [contributors.json](../../site/assets/contributors.json).
   - The site footer uses the same list. Each account appears once in alphabetical order, excluding bots and explicit exclusions. Test with `python -m unittest discover -s scripts/tests -p test_sync_contributors.py`.
2. **Live Metrics & Issue Closure**:
   - Phase-2 research report counts in `scripts/build_site.py` are computed dynamically via `compute_repo_metrics()` from `reports/skeleton_audit.json` and `CnLaw/AxiomAudit.lean`. When adding new formal modules, update the module narrative, homepage card summary, and [`docs/en/audit-log.md`](audit-log.md).
   - Before closing an associated Issue, verify that all promised articles and theorems are landed on `main`, and post a concise thank-you summary in the Issue thread.

---

## 6. Domain Lead vs. Maintainer Roles, High-Signal Triage, RSI Governance & Editorial Standards

1. **Distinguish Domain Leads from Maintainers**
   - **Domain / Statute Lead**: Owns departmental planning, coherent chapter/topic breakdown, active dispatching on [Project #1](https://github.com/orgs/lean-cn-law/projects/1) (`Assignees`, `Department`, `Track`, `Skill Track`), progress follow-up, monthly rotation handoff, and synthesizing top community-screened findings into a **zero-code 1–2 page written briefing for senior legal advisors** via [`.agents/skills/lean-cn-law-domain-lead/SKILL.md`](../../.agents/skills/lean-cn-law-domain-lead/SKILL.md). Requires neither Lean 4 coding skill nor merge permissions.
   - **Maintainer**: An equal co-owner alongside Leads and Organization Owners—executes progressive diff-driven read-only PR audits ([`.agents/skills/lean-cn-law-pr-review/SKILL.md`](../../.agents/skills/lean-cn-law-pr-review/SKILL.md)), reviews and approves external fork CI runs, and oversees merges and releases; and, following Section 0, proactively uses those permissions to review and merge **other contributors' PRs** (not just their own), run RSI governance, make and record binding decisions in [`docs/decisions.md`](../decisions.md), voice independent insights in Discussions, systematically mobilize community developers' enthusiasm, accelerate the roadmap, and keep the project anchored on the right direction.
   - **Membership and permissions**. Maintainers may recommend candidates based on PRs, legal reviews or substantive issues and discussions. Contributor credits are leads only. Agents need explicit authorization for each invitation.
     - Expanding membership eligibility or changing `triage` or `maintain` access requires an explicit, recorded maintainer decision. Current criteria apply until then.
   - **Domain-matched routing & anti-flood `CODEOWNERS`**: [`.github/CODEOWNERS`](../../.github/CODEOWNERS) must never carry a `*` wildcard or attach Owners to routine semantic/doc paths (preventing review-notification floods). Keep documentation reviewers for research, reviews and topics under `/docs/`. Only `/docs/mapping/` and `/docs/en/mapping/` have empty owner lists. Owners remain solely on core constitutional and governance files (`AGENTS.md`, `GOVERNANCE.md`, `LICENSE`, `docs/decisions.md`, `docs/{,en/}ROADMAP.md`, `.github/`), while the 8 legal-department subtrees route only to opted-in departmental maintainers. Substantive doctrinal disputes route exclusively to legally trained maintainers and domain scholars; clean engineering and officially corroborated PRs passing independent audit may be merged directly by engineering maintainers.

2. **High-Signal Triage Discipline**
   - The labeling job in `.github/workflows/triage-and-label.yml` (using built-in `GITHUB_TOKEN` only, never checking out untrusted fork code) automatically applies `dept:*` and specialty track labels (`track:lean-engineering`, `track:legal-review`, `track:cross-disciplinary`) from Issue Form department selections and PR file paths.
   - At 17 and 47 minutes past each hour (UTC), a separate job in the upstream workflow checks organization Project #1. It archives draft items, issues and PRs across all tracks only when their `Status` is `Done / 已完成`. Archived items retain their fields. After restoring one from the archive, change its status before the next run to keep it on the board.
   - Preview with `python scripts/archive_project_done.py` using GitHub CLI with project read access. To enable archiving, maintainers set the dedicated repository Actions secret `PROJECT_ARCHIVE_TOKEN` with read and write access to organization projects. Removing the secret skips archiving while labeling continues.
   - Protect scarce human attention with strict label discipline:
     - **`needs-owner-decision`**: *(Legacy label name retained for workflow compatibility)* Reserved strictly for strategic direction, cross-module architecture, public defect reclassifications, interface/compatibility commitments, or release decisions **decided collaboratively by all Maintainers and Leads** (not funneled to one Owner), and logged concisely in [`docs/decisions.md`](../decisions.md).
     - **`needs-legal-review`**: Marks contested doctrinal issues and candidate defects requiring legal-domain judgment.
     - **`good-first-review`**: Highlights self-contained review items suited for newcomers.

3. **Everyday Maintainer Governance & RSI Cycle**
   - Repository governance is a **shared everyday responsibility of every Maintainer, Lead, and their authorized AI Agent**—never defaulted onto one person. Whenever a Maintainer raises a concrete engineering, review, triage, or coordination goal, their coding agent routes naturally via [`AGENTS.md`](../../AGENTS.md) and this playbook into [independent PR review & merge closeout](../../.agents/skills/lean-cn-law-pr-review/SKILL.md), [domain lead coordination](../../.agents/skills/lean-cn-law-domain-lead/SKILL.md), and the [governance & RSI skill](../../.agents/skills/lean-cn-law-governance-rsi/SKILL.md), spanning seven routine areas: **PR review-to-merge backlog clearing, roadmap focus checks, Project #1 reconciliation/archiving, Open Issues follow-through, Open Discussions synthesis, sister-repo & Actions health checks, and membership recommendations and access checks**.
   - For queue-delta baselines, start with `python scripts/repo_rsi_digest.py --hours 168 --json-out build/first.json`. Next cycle use `--baseline build/first.json --json-out build/second.json` with the same command and window. Keep dated files locally. Only raw input snapshots belong in `--input-json`.
   - Check new, shared and departed IDs against actual threads and commits. Leaving a queue may mean relabeling or a return to draft. Use `python scripts/contribution_brief.py --live` and `python scripts/review_ledger.py --pending` to follow up on public feedback.
   - Fix a recurring bottleneck, replay a previous case and a new one, and leave results and next checks on the original PR or card; also distill any unrecorded Maintainer decisions into [the decision log](../decisions.md) and prune superseded clutter. Surface up to three clear options only when cross-group maintainer alignment is genuinely needed.

4. **Public Report & Editorial Visual Restraint**:
   - **Book-editorial restraint**: Follow the portal's `Noto Serif SC` + `Cormorant Garamond` aesthetic; avoid AIGC-style promo stat cards, never bake titles inside SVG graphics (place titles in `<figcaption>`), and avoid dense fine-print explanatory manuals inside figures or prose (match [`site/figures/labor-severance-cliff.svg`](../../site/figures/labor-severance-cliff.svg)).
   - **Accessible, confident narrative**: Public reports serve general readers with no codebase context—explain background clearly, avoid internal code jargon and strained analogies, showcase only Lean-4-proved solid conclusions, and omit repetitive defensive boilerplate.

## Legal review ledger

For a forwarded note, confirm the exact publishable wording and attribution with the reviewer. Return the public link and eventual outcome. Retain private messages and machine notes outside the ledger. Follow the [review rules](../review/README.md) for an independent decision. For suspected false positives, trace the shared assumption, replay the original and a valid case, and report all affected IDs, unchanged controls and outstanding objections.

Use the [ledger](../../reports/national_300_semantic_audit/review-ledger.md) to look up a candidate, its model and comments. Run `python scripts/review_ledger.py --pending` with GitHub access to list unlinked comments on #442–449. Verify the cited department and candidate ID before recording a link and a brief paraphrase in `results/national_300_semantic_audit/review_events.jsonl`. Keep earlier events. Use `claim`, `opinion`, `objection`, `revision` or `decision`. The last two require a reviewed PR reference. Include the changed premise and disposition in the note. A link to a claim or proof alone leaves the legal classification open. Regenerate with `python scripts/review_ledger.py`, then run it with `--check`.

The review queue in `python scripts/repo_rsi_digest.py --hours 168` distinguishes stale approvals, conflicts and unknown states. Check the latest commit, threads and CI. Triage uses trusted main code after CI requests and periodically checks for missing track labels. Use `--triage-item NUMBER --dry-run` to preview.
