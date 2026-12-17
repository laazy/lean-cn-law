<p><img src="site/assets/logo.svg" height="40" alt="LEAN-CHINA-LAW — 谕示裁定枢机"></p>

# Formal Verification and Legislative Analysis of PRC Law

[**Online Portal**](https://lean-cn-law.com/en/) | [**Progress Dashboard**](https://lean-cn-law.com/en/docs/dashboard.html) | [**Defect Review Center**](https://lean-cn-law.com/en/defects/index.html) | [**About Lean**](https://lean-cn-law.com/en/docs/about-lean.html) | [**Public Reports**](https://lean-cn-law.com/en/public/index.html) | [**Research Reports**](https://lean-cn-law.com/en/research/index.html) | [**Roadmap**](https://lean-cn-law.com/en/docs/roadmap.html) | [**简体中文**](README.md)

[![CI](https://img.shields.io/github/actions/workflow/status/lean-cn-law/lean-cn-law/ci.yml?branch=main&label=CI&labelColor=181830)](https://github.com/lean-cn-law/lean-cn-law/actions/workflows/ci.yml)
[![Pages](https://img.shields.io/github/actions/workflow/status/lean-cn-law/lean-cn-law.github.io/pages.yml?branch=main&label=Pages&labelColor=181830)](https://lean-cn-law.com/en/)
[![Lean 4.36.0](https://img.shields.io/badge/Lean-4.36.0-1854C0?labelColor=181830)](lean-toolchain)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-1B8CA8?labelColor=181830)](LICENSE)
[![GitHub Stars](https://img.shields.io/github/stars/lean-cn-law/lean-cn-law?style=flat&label=Stars&labelColor=181830&color=B49060&logo=github&logoColor=DFBD7E)](https://github.com/lean-cn-law/lean-cn-law/stargazers)

<p>
  <a href="https://www.gigalean.org"><picture><source media="(prefers-color-scheme: dark)" srcset="site/assets/badges/gigalean-en-dark.svg"><img alt="MIT Global Lean Index: #3 Overall, #2 Growth, behind Google and DeepMind" src="site/assets/badges/gigalean-en-light.svg" height="70"></picture></a>
  <a href="https://github.com/lexifina/awesome-formal-law"><picture><source media="(prefers-color-scheme: dark)" srcset="site/assets/badges/awesome-formal-law-en-dark.svg"><img alt="Global Formal Law Directory: #1 China, #4 Worldwide across 282 Projects" src="site/assets/badges/awesome-formal-law-en-light.svg" height="70"></picture></a>
  <a href="https://lszoszk.github.io/lean-law-map/#china-lean-cn-law"><picture><source media="(prefers-color-scheme: dark)" srcset="site/assets/badges/momentum-en-dark.svg"><img alt="Global Lean Law Community: #1 Contributors &amp; Forks · 80+ Contributors · 17k+ Proofs" src="site/assets/badges/momentum-en-light.svg" height="70"></picture></a>
</p>

LEAN-CHINA-LAW is **China's first open-source initiative to formalize statutory law in Lean 4**, turning the rigid rules of PRC statutes, administrative regulations, and judicial interpretations into machine-checkable mathematical models to expose hidden arithmetic cliffs, textual blind spots, and logical contradictions, and to test draft amendments before they take effect.

> Backed by **80+ contributors**, **1,800+ pull requests** (1,247 merged in launch week), and **17,700+ public Lean proofs**, with 100% of China's 300 active national laws baseline-formalized and **289 (96.3%)** covered by topic models and proofs.
>
> Ranked **#2 in 24-hour growth** and **#3 overall** on [MIT's global Lean leaderboard (GigaLean)](https://www.gigalean.org) (behind only Google and Google DeepMind, ahead of Lean 4 itself), entering the Global Top 10 across all three boards—Overall, Star Growth, and Proof Activity—and ranking **#1 in Law & Policy on all three**. Ranked **#1 worldwide in stars** and **#1 worldwide in forks** in GitHub's `computational-law` topic, and among single-jurisdiction Lean formal-law communities worldwide, **#1 in contributors**, **#1 in forks**, **#1 in merged PRs**, and **#3 in stars**. [See rankings & citations →](#rankings-research-citations-and-international-listings)

Current progress at a glance (full breakdowns on the [Progress Dashboard](https://lean-cn-law.com/en/docs/dashboard.html) and [Defect Review Center](https://lean-cn-law.com/en/defects/index.html)):

<!-- status-summary:start -->
| Dimension | Progress | Overview |
|---|---|---|
| **300 National Laws: Baseline Formalization** | `██████████` **100%** | All **300 / 300** active national laws structured and screened (**23,256** articles, **48,546** rules), plus **584** State Council administrative regulations |
| **Topic-Level Modeling (Lean 4)** | `██████████` **97.7%** | **293 / 300** national laws have a rule model and proof for at least one topic (each law counts once), plus 36 judicial interpretations, 18 administrative regulations, and 39 departmental and local rules (23,218 public Lean proofs in total). |
| **Article-Level Machine Verification** | `█░░░░░░░░░` **0.35%** | **82 / 23,249** active numbered articles passed full verbatim text-to-rule machine verification (125 article groups checked; partial or uncertain items excluded). |
| **Defect Discovery & Human Legal Review** | `█░░░░░░░░░` **2.2%** | **16** confirmed by legal review · **721** machine-screened candidates awaiting review (**511** backed by Lean 4 proofs) |
<!-- status-summary:end -->

---

## 1. What Is Lean & Legal Formalization—and Why Now?

- **What Lean 4 Is**: Lean 4 is an **interactive theorem prover** at the frontier of mathematics and verification—vividly demonstrated in late 2026 when mathematician Levent Alpöge and Claude produced a ~17-million-line Lean 4 formal proof of the **Riemann Hypothesis and Generalized Riemann Hypothesis** independently verified within days, before advancing AI-assisted formalization toward the **abc conjecture**. Unlike conventional testing (which only checks samples) or standalone LLMs (which remain prone to hallucination), Lean proves properties across **all possible inputs**—or pinpoints exact counterexamples hiding at a 1 RMB boundary.
- **Legal Formalization with Restraint**: We translate rigid statutory mechanics—formulas, caps, thresholds, priority orders, and cross-references—into unambiguous mathematical models checked by Lean. Evaluative clauses (such as "serious circumstances" or "reasonable period") stay explicit human inputs; the machine never replaces judges.
- **Four-Layer Verification Architecture**: (1) **Verified Official Text Layer** pinning verbatim official statutes against tampering; (2) **Baseline Structure & Nationwide Screening Layer** checking contiguous article numbering and live cross-references across all 300 active national laws; (3) **Deep Modeling & Multi-Interpretation Layer** replacing floating-point math with exact integers and fractions while separating competing legal readings and statutory hierarchy levels to test both loopholes and draft amendments; and (4) **Pure-Kernel Axiom Audit Layer** running pure Lean 4.36.0 with zero external math-library dependencies, zero unproven placeholders, and automated axiom checks across every public proof.
- **Why Now (LLMs × Lean 4)**: For centuries, formalizing an entire national statute book by hand was prohibitively expensive. Large language models break that manual cost barrier, while Lean 4's kernel eliminates LLM hallucination with 100% mathematical certainty—making nationwide statutory health checks and pre-enactment legislative stress-testing practical for the first time. Read the full interactive guide: [What Is Lean: Principles, Architecture & Vision](https://lean-cn-law.com/en/docs/about-lean.html).

---

## 2. What Can This Project Do?

In plain terms, we translate the rigid rules of active PRC statutes into machine-checkable logic to do four things:

- **Health-check active statutes**: Automatically verify article numbering, catch stale cross-references and hierarchy conflicts, and check eligibility rules, priority waterfalls, voting thresholds, and tax or severance formulas across all inputs to expose procedural deadlocks and "earn 1 RMB more, lose hundreds of thousands" cliffs.
- **Pre-flight test draft amendments**: Mathematically verify whether a proposed statutory revision or judicial interpretation genuinely closes a loophole without breaking settled cases.
- **Build a zero-hallucination backbone for Legal AI**: Keep rigid rules cleanly separated from judicial discretion so future Legal AI calculates accurately, cites accurately, and never drops statutory provisos.
- **Power a separate derivative ecosystem of practical tools**: Tools for lawyers and the public (such as MCP servers and workflow skills) are incubated in separate derivative repositories under the `lean-cn-law` organization consuming this verified kernel, keeping the main repository strictly pure and research-grade.

### A Real Example: Unsecured Creditors Unanimously Vote "No," Yet a Bankruptcy Resolution Passes at "150%"

Two provisions in China's active 2006 *Enterprise Bankruptcy Law* each look straightforward on their own:

- **Article 59(3)**: Creditors holding security over specific debtor property are excluded from voting **only** on settlement agreements and estate-distribution plans—on all other general matters (such as property realization or management plans), they **retain full voting rights**.
- **Article 64(1)**: A creditors' meeting resolution passes by a headcount majority of voting creditors present whose represented claims account for **at least one half of total unsecured claims**.

Put the two articles together and a sharp cross-provision mismatch emerges: **the numerator includes voting secured creditors, while the denominator counts only unsecured claims.**

Suppose all five eligible creditors attend a vote on a property realization plan: three secured creditors (RMB 5 million each, RMB 15 million total) vote **yes**, and two unsecured creditors (RMB 6 million and RMB 4 million, RMB 10 million total) unanimously vote **no**. Two textually plausible readings produce opposite outcomes on the exact same ballot:

- **Reading A (count all affirmative voters in the numerator)**: Headcount is 3/5 (> 50%), and affirmative claims are 15M ÷ 10M = **150% ≥ 50%**, so the resolution **passes**—with zero unsecured creditor support and a ratio exceeding 100%.
- **Reading B (restrict the numerator to unsecured claims)**: The numerator drops to 0 and the resolution **fails**—stripping secured creditors of all claim-amount weight even though Article 59(3) grants them voting rights.

Using Lean 4, we proved this divergence under the active 2006 Act and pre-flight tested **Article 81 of the August 2026 Second-Reading Revision Draft**:

- **Exact logical divergence**: Proved that the two readings inevitably produce opposite outcomes on the exact same ballot.
- **Draft fix verified with zero regression**: Draft Article 81 aligns the denominator with total claims eligible to vote on that motion; Lean 4 proves the approval ratio can never exceed 100% and agrees with the 2006 Act whenever no secured creditors vote.
- **New boundary uncovered in advance**: Adding one absent creditor holding RMB 10 million flips the outcome depending on whether that absent creditor is eligible to vote on the motion (denominator 25M vs. 35M).

For more machine-verified findings and draft proposals, see the [Phase-2 Research Report](https://lean-cn-law.com/en/research/phase-2.html).

---

## 3. Reading Guide

All reports and interactive tools are available directly on the [**Online Portal (lean-cn-law.com/en/)**](https://lean-cn-law.com/en/) (bilingual EN / ZH, mobile-friendly):

- **Start Here**: [What Is Lean: Principles, Architecture & Interactive Demos](https://lean-cn-law.com/en/docs/about-lean.html)
- **Public Reports** (accessible, example-driven essays): [Phase 1: Three Everyday Statutes](https://lean-cn-law.com/en/public/phase-1.html) · [Phase 2: Mathematical Health Check of 300 National Laws](https://lean-cn-law.com/en/public/phase-2.html)
- **Research Reports** (for legal scholars & lawmakers, with proofs and draft amendments): [Phase 1](https://lean-cn-law.com/en/research/phase-1.html) · [Phase 2 (Civil Code, Commercial & Criminal Law)](https://lean-cn-law.com/en/research/phase-2.html) · [Phase 3 (Nationwide 300-Statute Extension)](https://lean-cn-law.com/en/research/phase-3.html)
- **Live Progress & Review**: [Progress Dashboard](https://lean-cn-law.com/en/docs/dashboard.html) · [Defect Review Center](https://lean-cn-law.com/en/defects/index.html)
- **Roadmap & Audit Log**: [Evolution Roadmap](https://lean-cn-law.com/en/docs/roadmap.html) · [Independent Audit Log](https://lean-cn-law.com/en/docs/audit-log.html) · [Contributing Guide](CONTRIBUTING_EN.md)

---

## 4. How to Contribute

Legal scholars, lawmakers, practitioners, and developers are all welcome to participate:

### Option 1: No-Code Legal Review or Defect Leads

- **No coding or GitHub account needed**: Open [Review by Question](https://lean-cn-law.com/en/review.html) or [Try Three Questions](https://lean-cn-law.com/en/pilot.html), search for a statute you know, and note one real-world exception, missing premise, or judicial interpretation—you choose how to be credited; if you already use a legal AI or knowledge base, your assistant can [prepare a batch](docs/en/developer-guide.md) for your review.
- **On GitHub**: Submit leads, legal reviews, or statute nominations via [Issue Templates](https://github.com/lean-cn-law/lean-cn-law/issues/new/choose), claim tracks on the [Projects Board](https://github.com/orgs/lean-cn-law/projects/1), or join discussions in [Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions).

### Option 2: Three-Sentence Prompt — Contribute with an AI Assistant

Paste the three sentences below into any AI assistant that can read the repository (Claude Code, Codex, Cursor, Antigravity, OpenCode, WorkBuddy, Qianwen, DeepSeek, Doubao, etc.). **No coding or legal background is required**; optionally add “I practice employment law and can answer one question”:

```text
Read AGENTS.md and .agents/skills/lean-cn-law-start/SKILL.md on the latest main of https://github.com/lean-cn-law/lean-cn-law.
Check the roadmap and community work for overlap, then complete and verify one substantive contribution, using the available evidence even if access is partial.
Ask when you need my judgment and confirm before publishing on my behalf.
```

The repository's [official Agent Skills suite](.agents/skills/README.md) adapts automatically to your setup: coding agents check for overlap, implement, and verify, while browser-only readers can review legal questions directly.

### Option 3: Join the Community WeChat Group & Discussions

Legal specialists, practitioners, and open-source maintainers are warmly invited to scan the QR code below to join the community WeChat group (click the image if it has expired to view the latest live QR code):

<p>
  <a href="https://lean-cn-law.com/wechat/"><img src="site/assets/wechat-group-qr.png" width="200" alt="Lean CN Law Community WeChat Group QR Code"></a>
</p>

If you have contributed to the community or find this project valuable and haven't starred it yet, clicking ★ at the top right helps more legal scholars, practitioners, and engineers discover this open-source effort—and we welcome you to exchange ideas anytime in the WeChat group and [GitHub Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions). For general inquiries and electronic certificates, email [`hello@lean-cn-law.com`](mailto:hello@lean-cn-law.com); to join as a Maintainer or domain lead, email [`join@lean-cn-law.com`](mailto:join@lean-cn-law.com); for institutional partnerships, email [`partners@lean-cn-law.com`](mailto:partners@lean-cn-law.com).

---

## 5. Global Recognition & Open-Source Ecosystem

### Rankings, Research Citations, and International Listings

**MIT Global Lean Leaderboard ([GigaLean](https://www.gigalean.org))**

- **#3 Overall & #2 in 24-Hour Growth**: Behind only Google and Google DeepMind, ahead of Lean 4 itself; held Top 4 for 10 consecutive updates and repeatedly stood alongside OpenAI, Anthropic, Meta, Google DeepMind, and Google.
- **Global Top 10 Across All Three Boards**: Simultaneously in the Global Top 10 out of 1,900+ Lean repositories on Overall Trending, Star Growth, and Proof Activity.
- **#1 in Law & Policy Across All Three Boards**: Ranked #1 in the Law & Policy category on Overall Trending, Star Growth, and Proof Activity (the only legal project in the Global Top 25 for both Overall and Proof Activity).

**Global Formal-Law Community & GitHub Rankings**

- **Single-Jurisdiction Lean Legal Repositories ([Lean Law Map](https://lszoszk.github.io/lean-law-map/#china-lean-cn-law))**:
  - **#1 worldwide in contributors**
  - **#1 worldwide in forks**
  - **#1 worldwide in merged PRs** (1,000+ merged in under 5 days, 1,247 in launch week)
  - **#3 worldwide in stars** (#1 in Asia-Pacific, behind only the U.S. and Canada)
- **GitHub Global & Topic Rankings**:
  - **#2 worldwide by forks** (behind only Google DeepMind) and **#5 by stars** among 10,000+ Lean repositories created in December 2026
  - **#1 worldwide by forks among Lean repositories created in its launch week**
  - **#1 worldwide by stars in the `computational-law` topic**
  - **#1 worldwide by forks in the `computational-law` topic**
  - **#1 worldwide by forks in the `china-law` topic**
  - **#1 worldwide by forks among Lean repositories in the `legal-tech` topic**
- **Open Math Index Rising Leaderboard**: Across 106,000+ mathematical software repositories tracked by [Open Math Index](https://github.com/FelixJiashengFu/open-math-index), ranked **#11 overall**, **#2 among Lean projects**, and **#2 in Logic & Formalization** in weekly growth (ahead of Google Anneal, Meta Code Proof, Lean 4, and Mathlib).
- **Flagship Chinese Project in Global Directories**: Ranked **#1 in China and #4 worldwide** across 284 jurisdiction projects on [Awesome Formal Law](https://github.com/lexifina/awesome-formal-law); featured as China's biggest project in the 64-country [World Laws in Lean](https://github.com/kaminskypavel/lean-world-laws) atlas; listed by [Legalese](https://github.com/legalese/legal-formalization-resources), [Silent Stars](https://github.com/capuz/silentstars), and [Ssalmukstar](https://git.ssalmukstar.com/en/c/learn/).

**Cross-Jurisdiction Adoption, Academic Citations & Benchmarks**

- **Cross-Jurisdiction Adoption & Reference**: U.S. immigration-law project [lean-us-immigration](https://github.com/TingRubato/lean-us-immigration) formally credits our proof discipline and corpus review workflow in its `NOTICE`, and Philippine legal-compliance project [ph-compliance-lean](https://github.com/raphaelmans/ph-compliance-lean) (used experimentally in `balaod.ph`) lists LEAN-CHINA-LAW as China's representative reference project.
- **Academic Citations**: The [StatuteCert-CN](https://github.com/ctf714/lean-china-law) research paper formally cites LEAN-CHINA-LAW as having **pioneered** Lean 4 formalization of Chinese statutory law; [LawDiff](https://github.com/hhr2449/LawDiff) and [Policy-Comparison](https://github.com/sgly2004/Policy-Comparison) also cite our methods and cases directly.
- **Benchmarks & Corpora**: Included in [vjeux/slean](https://github.com/vjeux/slean)'s Lean 4.36 legal test suite and MIT's [GigaLean Corpus](https://github.com/ricfulop/mit-cba-gigalean-corpus) (1,939 formalization files); our official Agent Skills suite is indexed by [AI SOTA Feed](https://github.com/FutureGadget/ai-sota-feed-bot) and [LLM Digest](https://www.llm-digest.com/skills/lean-cn-law-lean-cn-law).

### Direct Comparison with `lexifina/lean-us-law`

- **[`lexifina/lean-us-law`](https://github.com/lexifina/lean-us-law)** focuses on broad automated shallow structural translation of U.S. federal statutes into Lean skeletons, without deep article-by-article executable rule modeling or a systematic human legal review loop.
- **LEAN-CHINA-LAW** pairs **nationwide breadth with deep mathematical rigor and human legal review**: alongside baseline screening of all 300 active national laws and 584 State Council administrative regulations, it delivers over 17,700 Lean 4 proofs, pre-enactment legislative draft stress-testing (such as the August 2026 *Enterprise Bankruptcy Law* Second-Reading Draft), a no-code online Defect Review Center, and Public & Research Reports.

### Chinese & Greater China Formal-Law Ecosystem

We follow and respect peer efforts across the Chinese and Greater China computational-law community (full MIT attribution in [`NOTICE`](NOTICE)):

- **[`lexifina/china-law`](https://github.com/lexifina/china-law)**: Archives historical revisions of PRC statutes in Git; our batch loader stays data-compatible with its repository layout.
- **[`vespertinewater/PRCLaw`](https://github.com/vespertinewater/PRCLaw)** (MIT): Models Civil Code movable-security priority rules; re-engineered and integrated under MIT attribution.
- **[`hrf666666/china-tax-lean`](https://github.com/hrf666666/china-tax-lean)** (MIT): Models China's 18-tax registry and tax administration workflows; re-engineered and integrated under MIT attribution.
- **[`laubeing-droid/legal-math-modeling`](https://github.com/laubeing-droid/legal-math-modeling)**: Unified mathematical jurisprudence and cross-jurisdiction formal modeling.
- **[`ctf714/lean-china-law`](https://github.com/ctf714/lean-china-law)**: Sharded pure Lean 4 verification of central-level regulations, cross-references, and outdated agency names.
- **[`ai-yang/china-law-lean-atlas`](https://github.com/ai-yang/china-law-lean-atlas)**: Interactive knowledge atlas and cross-provision checks for the Civil Code and three tax laws.
- **[`OdeenChang/cn-law-lean`](https://github.com/OdeenChang/cn-law-lean)**: Large-scale cross-statute stale and cyclic citation checks in pure Lean 4.
- **[`futuremeng/OpenLaw`](https://github.com/futuremeng/OpenLaw)**: Go + SQLite offline open legal knowledge base and rule snapshots.
- **[`yanadsl/tw-law-lean`](https://github.com/yanadsl/tw-law-lean)**: Static statutory citation checker covering regulations in Taiwan.
- **[`Witmanyin/lean-macau-law`](https://github.com/Witmanyin/lean-macau-law)**: Lean formalization efforts exploring statutory texts of the Macao SAR.

---

## 6. Frequently Asked Questions (Q&A)

**Q1: How can a machine handle vague concepts like "public order and good morals" or "serious circumstances"—and don't ordinary words also turn ambiguous in new cases?**

We never ask a machine to decide what violates "public order and good morals." In our models, those flexible judgments stay open inputs for human judges; once a human supplies a "yes" or "no" determination, Lean strictly checks whether the downstream consequences (invalidity, restitution, clause interactions) stay logically consistent. Even ordinary words can turn ambiguous in unforeseen edge cases (such as the famous dispute over whether a tomato counts as a vegetable for tariff purposes), so real-world classification always stays an external human input while the machine verifies the reasoning and math that follow.

**Q2: How do you ensure the Lean code faithfully reflects natural-language statutes and avoid false positives?**

We use a funnel of **AI cross-checks, reproducible counterexamples, and open legal review**. Every candidate finding publishes its exact statutory basis, model assumptions, and reproducible counterexample so lawyers and scholars can judge directly whether a statute truly needs revision or our model missed an implicit premise or judicial interpretation—as community reviews promptly corrected on *Civil Code* Article 1121 and *Company Law* forfeiture voting rules, shaping our multi-interpretation framework to avoid false positives from single literal readings.

**Q3: Can this project automatically decide cases or grade past court judgments?**

No, and we never try to. Real court decisions involve evidence, fact-finding, fairness, and judicial discretion that belong strictly to human judges. This project focuses on the **statutory text itself**—checking for logical contradictions, missing branches, arithmetic cliffs, and outdated citations to support better lawmaking and research, while using guiding cases and anonymized judgments to calibrate our models against over-rigid false positives.

**Q4: Does this only work for civil-law countries like China, or can it work in common-law systems too?**

Wherever there are written statutes, formal verification works—only the scope differs. Legal reasoning has two steps: first, *does this rule apply to this case?* and second, *if it applies, what follows?* Even when common-law precedent governs step one, step two can still be rigorously verified by a theorem prover—in fact, this project was directly inspired by `lexifina/lean-us-law` for U.S. federal law.

**Q5: Can it also check conflicts between the Constitution, national laws, administrative regulations, and local rules?**

Yes—very naturally. The hierarchy of laws in China's *Legislation Law* is a clear tiered rule system that fits formal logic well. Basic hierarchy checks are already in our core library, and we are expanding coverage across multi-tier regulations for cross-level conflict checks.

**Q6: Can I contribute without knowing Lean, coding, or law?**

Absolutely. Legal practitioners can review questions, spot false positives, and nominate statutes online with zero code; engineers and mathematicians can write models and proofs; and anyone can paste the three-sentence prompt in Section 4 into an AI assistant or read the [Contributing Guide](CONTRIBUTING_EN.md) to get started.

**Q7: Legal expert systems in the 1980s largely failed. What is fundamentally different today?**

Earlier expert systems hit three walls: hand-coding statutes took years, brittle `if-else` trees missed edge cases, and attempts to automate value judgments failed. Today, LLMs compress years of initial modeling into days behind verbatim-quote and citation checks, Lean 4 proves universal properties over infinitely many inputs, and human judicial discretion is explicitly preserved outside the machine.

**Q8: Why use Lean 4 instead of writing plain Python scripts?**

Scripts only run finite sample tests—even ten thousand test cases can miss a cliff hiding at an unexpected salary, shareholding, or voting threshold. Lean 4 is a mathematical theorem prover: it proves that a legislative fix eliminates a defect across **all possible valid inputs**, checks thousands of cross-statute references at compile time, and separates binding laws, administrative regulations, judicial interpretations, and non-binding notes in its type system.

**Q9: Isn't legal practice mostly about human execution and judicial discretion? What practical value does statutory formalization bring?**

Statutory formalization never replaces judicial discretion, advocacy, or human enforcement. Instead, it supplies a **zero-hallucination deterministic rule backbone** for the rigid mechanics of the law. Standalone LLMs routinely contradict themselves, miscalculate tax or severance formulas, drop statutory provisos, or fabricate citations; grounding legal tools in a theorem-prover-verified kernel eliminates those failures whenever checking claims, limitation periods, priority waterfalls, or statutory formulas.

**Q10: Won't publishing statutory loopholes publicly invite bad actors to exploit them?**

On the contrary. Sophisticated actors already exploit statutory gaps quietly through information asymmetry. Publishing reproducible boundary cliffs, procedural deadlocks, and penalty inversions protects ordinary workers, taxpayers, and small parties while giving lawmakers clear evidence to close those gaps promptly.

---

## 7. Contributors, License & Disclaimer

One commit, a single comment, a discussion reply, or a legal review counts—listed alphabetically by GitHub handle. Thank you to everyone who takes part!

<a id="contributors"></a>

<!-- contributors:start -->
<p>
  <a href="https://github.com/1152405245hwc-coder" title="@1152405245hwc-coder"><img src="https://avatars.githubusercontent.com/u/279400421?v=4&amp;s=96" width="52" height="52" alt="@1152405245hwc-coder" /></a>
  <a href="https://github.com/2334602112-collab" title="@2334602112-collab"><img src="https://avatars.githubusercontent.com/u/306141445?v=4&amp;s=96" width="52" height="52" alt="@2334602112-collab" /></a>
  <a href="https://github.com/394112866-spec" title="@394112866-spec"><img src="https://avatars.githubusercontent.com/u/246461481?u=6a74395546173f1dc11e649a5e15eeb2dddf13bd&amp;v=4&amp;s=96" width="52" height="52" alt="@394112866-spec" /></a>
  <a href="https://github.com/Acfufu" title="@Acfufu"><img src="https://avatars.githubusercontent.com/u/73582072?v=4&amp;s=96" width="52" height="52" alt="@Acfufu" /></a>
  <a href="https://github.com/alan-yahya" title="@alan-yahya"><img src="https://avatars.githubusercontent.com/u/67372285?v=4&amp;s=96" width="52" height="52" alt="@alan-yahya" /></a>
  <a href="https://github.com/alexfanzong" title="@alexfanzong"><img src="https://avatars.githubusercontent.com/u/252719942?v=4&amp;s=96" width="52" height="52" alt="@alexfanzong" /></a>
  <a href="https://github.com/asecond001" title="@asecond001"><img src="https://avatars.githubusercontent.com/u/45568874?v=4&amp;s=96" width="52" height="52" alt="@asecond001" /></a>
  <a href="https://github.com/Athanasy-uni" title="@Athanasy-uni"><img src="https://avatars.githubusercontent.com/u/72398914?v=4&amp;s=96" width="52" height="52" alt="@Athanasy-uni" /></a>
  <a href="https://github.com/baiyu-bit" title="@baiyu-bit"><img src="https://avatars.githubusercontent.com/u/369393859?v=4&amp;s=96" width="52" height="52" alt="@baiyu-bit" /></a>
  <a href="https://github.com/blgbin413-cmyk" title="@blgbin413-cmyk"><img src="https://avatars.githubusercontent.com/u/288025846?v=4&amp;s=96" width="52" height="52" alt="@blgbin413-cmyk" /></a>
  <a href="https://github.com/byronwangby-rgb" title="@byronwangby-rgb"><img src="https://avatars.githubusercontent.com/u/289594356?v=4&amp;s=96" width="52" height="52" alt="@byronwangby-rgb" /></a>
  <a href="https://github.com/Charlie-Wang-03" title="@Charlie-Wang-03"><img src="https://avatars.githubusercontent.com/u/133667618?v=4&amp;s=96" width="52" height="52" alt="@Charlie-Wang-03" /></a>
  <a href="https://github.com/ChenfaZheng" title="@ChenfaZheng"><img src="https://avatars.githubusercontent.com/u/80394200?v=4&amp;s=96" width="52" height="52" alt="@ChenfaZheng" /></a>
  <a href="https://github.com/cjlmwcy" title="@cjlmwcy"><img src="https://avatars.githubusercontent.com/u/20314787?v=4&amp;s=96" width="52" height="52" alt="@cjlmwcy" /></a>
  <a href="https://github.com/congwen-dotcom" title="@congwen-dotcom"><img src="https://avatars.githubusercontent.com/u/319395646?v=4&amp;s=96" width="52" height="52" alt="@congwen-dotcom" /></a>
  <a href="https://github.com/crazywoola" title="@crazywoola"><img src="https://avatars.githubusercontent.com/u/100913391?v=4&amp;s=96" width="52" height="52" alt="@crazywoola" /></a>
  <a href="https://github.com/cuplerGan" title="@cuplerGan"><img src="https://avatars.githubusercontent.com/u/270274574?v=4&amp;s=96" width="52" height="52" alt="@cuplerGan" /></a>
  <a href="https://github.com/cursoragent" title="@cursoragent"><img src="https://avatars.githubusercontent.com/u/199161495?u=78542e6d0b901fe0aa5207ee195f992d2cc6cb3d&amp;v=4&amp;s=96" width="52" height="52" alt="@cursoragent" /></a>
  <a href="https://github.com/Egbertjing" title="@Egbertjing"><img src="https://avatars.githubusercontent.com/u/91329273?u=fb76936d2db4877a273c7c303d6c092237e6e7cf&amp;v=4&amp;s=96" width="52" height="52" alt="@Egbertjing" /></a>
  <a href="https://github.com/Foamfish01" title="@Foamfish01"><img src="https://avatars.githubusercontent.com/u/198755113?v=4&amp;s=96" width="52" height="52" alt="@Foamfish01" /></a>
  <a href="https://github.com/Furinaaa-Cancan" title="@Furinaaa-Cancan"><img src="https://avatars.githubusercontent.com/u/178565715?v=4&amp;s=96" width="52" height="52" alt="@Furinaaa-Cancan" /></a>
  <a href="https://github.com/GarrisonDivision" title="@GarrisonDivision"><img src="https://avatars.githubusercontent.com/u/143795476?v=4&amp;s=96" width="52" height="52" alt="@GarrisonDivision" /></a>
  <a href="https://github.com/haotw" title="@haotw"><img src="https://avatars.githubusercontent.com/u/192416240?v=4&amp;s=96" width="52" height="52" alt="@haotw" /></a>
  <a href="https://github.com/HDH666" title="@HDH666"><img src="https://avatars.githubusercontent.com/u/64251988?v=4&amp;s=96" width="52" height="52" alt="@HDH666" /></a>
  <a href="https://github.com/howtoenter" title="@howtoenter"><img src="https://avatars.githubusercontent.com/u/89368772?u=ce24c816ab4288b351d1d6c1b14f7508471135ab&amp;v=4&amp;s=96" width="52" height="52" alt="@howtoenter" /></a>
  <a href="https://github.com/jianhaoling0610-dot" title="@jianhaoling0610-dot"><img src="https://avatars.githubusercontent.com/u/287115844?v=4&amp;s=96" width="52" height="52" alt="@jianhaoling0610-dot" /></a>
  <a href="https://github.com/jiashenggu" title="@jiashenggu"><img src="https://avatars.githubusercontent.com/u/32376856?v=4&amp;s=96" width="52" height="52" alt="@jiashenggu" /></a>
  <a href="https://github.com/Juwan-Hwang" title="@Juwan-Hwang"><img src="https://avatars.githubusercontent.com/u/180104975?u=7b8dc77d23537f0b1012c58814a91be301cf531c&amp;v=4&amp;s=96" width="52" height="52" alt="@Juwan-Hwang" /></a>
  <a href="https://github.com/King-ty" title="@King-ty"><img src="https://avatars.githubusercontent.com/u/56447783?v=4&amp;s=96" width="52" height="52" alt="@King-ty" /></a>
  <a href="https://github.com/KoshiBebop" title="@KoshiBebop"><img src="https://avatars.githubusercontent.com/u/95186835?v=4&amp;s=96" width="52" height="52" alt="@KoshiBebop" /></a>
  <a href="https://github.com/Kuwernv" title="@Kuwernv"><img src="https://avatars.githubusercontent.com/u/33003789?v=4&amp;s=96" width="52" height="52" alt="@Kuwernv" /></a>
  <a href="https://github.com/laazy" title="@laazy"><img src="https://avatars.githubusercontent.com/u/27678339?v=4&amp;s=96" width="52" height="52" alt="@laazy" /></a>
  <a href="https://github.com/LaDeFire" title="@LaDeFire"><img src="https://avatars.githubusercontent.com/u/302746471?v=4&amp;s=96" width="52" height="52" alt="@LaDeFire" /></a>
  <a href="https://github.com/LaugHan" title="@LaugHan"><img src="https://avatars.githubusercontent.com/u/41116918?v=4&amp;s=96" width="52" height="52" alt="@LaugHan" /></a>
  <a href="https://github.com/LianghongMo" title="@LianghongMo"><img src="https://avatars.githubusercontent.com/u/119024240?v=4&amp;s=96" width="52" height="52" alt="@LianghongMo" /></a>
  <a href="https://github.com/linbing110" title="@linbing110"><img src="https://avatars.githubusercontent.com/u/202642616?v=4&amp;s=96" width="52" height="52" alt="@linbing110" /></a>
  <a href="https://github.com/Luminous50" title="@Luminous50"><img src="https://avatars.githubusercontent.com/u/367756206?v=4&amp;s=96" width="52" height="52" alt="@Luminous50" /></a>
  <a href="https://github.com/maix00" title="@maix00"><img src="https://avatars.githubusercontent.com/u/59402841?v=4&amp;s=96" width="52" height="52" alt="@maix00" /></a>
  <a href="https://github.com/mengmengjiang1999" title="@mengmengjiang1999"><img src="https://avatars.githubusercontent.com/u/37472162?v=4&amp;s=96" width="52" height="52" alt="@mengmengjiang1999" /></a>
  <a href="https://github.com/messyqokee" title="@messyqokee"><img src="https://avatars.githubusercontent.com/u/59786486?v=4&amp;s=96" width="52" height="52" alt="@messyqokee" /></a>
  <a href="https://github.com/Mikkalis2" title="@Mikkalis2"><img src="https://avatars.githubusercontent.com/u/348165494?u=3eeb1f33c69699eb6521f02250e6007408e48bd0&amp;v=4&amp;s=96" width="52" height="52" alt="@Mikkalis2" /></a>
  <a href="https://github.com/Mu-scorpio" title="@Mu-scorpio"><img src="https://avatars.githubusercontent.com/u/110591757?u=8dd8fcab6a647e661d01da51aa95eea0cce69e8a&amp;v=4&amp;s=96" width="52" height="52" alt="@Mu-scorpio" /></a>
  <a href="https://github.com/myYangyunfan" title="@myYangyunfan"><img src="https://avatars.githubusercontent.com/u/285261534?v=4&amp;s=96" width="52" height="52" alt="@myYangyunfan" /></a>
  <a href="https://github.com/new-master" title="@new-master"><img src="https://avatars.githubusercontent.com/u/23660492?u=8a2d29631417bc633a76cb1bd56fc33f1918238f&amp;v=4&amp;s=96" width="52" height="52" alt="@new-master" /></a>
  <a href="https://github.com/Nimm0ny" title="@Nimm0ny"><img src="https://avatars.githubusercontent.com/u/256015767?v=4&amp;s=96" width="52" height="52" alt="@Nimm0ny" /></a>
  <a href="https://github.com/nintendomustdie" title="@nintendomustdie"><img src="https://avatars.githubusercontent.com/u/207826285?v=4&amp;s=96" width="52" height="52" alt="@nintendomustdie" /></a>
  <a href="https://github.com/panh99" title="@panh99"><img src="https://avatars.githubusercontent.com/u/134433891?v=4&amp;s=96" width="52" height="52" alt="@panh99" /></a>
  <a href="https://github.com/Penryn-wu" title="@Penryn-wu"><img src="https://avatars.githubusercontent.com/u/317384188?v=4&amp;s=96" width="52" height="52" alt="@Penryn-wu" /></a>
  <a href="https://github.com/picasso250" title="@picasso250"><img src="https://avatars.githubusercontent.com/u/1884104?v=4&amp;s=96" width="52" height="52" alt="@picasso250" /></a>
  <a href="https://github.com/Practicalladder" title="@Practicalladder"><img src="https://avatars.githubusercontent.com/u/93530685?v=4&amp;s=96" width="52" height="52" alt="@Practicalladder" /></a>
  <a href="https://github.com/randomcat4" title="@randomcat4"><img src="https://avatars.githubusercontent.com/u/273058269?v=4&amp;s=96" width="52" height="52" alt="@randomcat4" /></a>
  <a href="https://github.com/RichardHuang0001" title="@RichardHuang0001"><img src="https://avatars.githubusercontent.com/u/92980576?v=4&amp;s=96" width="52" height="52" alt="@RichardHuang0001" /></a>
  <a href="https://github.com/ripple-zhu" title="@ripple-zhu"><img src="https://avatars.githubusercontent.com/u/367739163?v=4&amp;s=96" width="52" height="52" alt="@ripple-zhu" /></a>
  <a href="https://github.com/ruwoxichen11" title="@ruwoxichen11"><img src="https://avatars.githubusercontent.com/u/204110052?v=4&amp;s=96" width="52" height="52" alt="@ruwoxichen11" /></a>
  <a href="https://github.com/SamirXueFCIPS" title="@SamirXueFCIPS"><img src="https://avatars.githubusercontent.com/u/369047295?v=4&amp;s=96" width="52" height="52" alt="@SamirXueFCIPS" /></a>
  <a href="https://github.com/SCP-2048" title="@SCP-2048"><img src="https://avatars.githubusercontent.com/u/64072482?v=4&amp;s=96" width="52" height="52" alt="@SCP-2048" /></a>
  <a href="https://github.com/scruple2026" title="@scruple2026"><img src="https://avatars.githubusercontent.com/u/281195729?v=4&amp;s=96" width="52" height="52" alt="@scruple2026" /></a>
  <a href="https://github.com/SDFSCSFDSD" title="@SDFSCSFDSD"><img src="https://avatars.githubusercontent.com/u/221499281?v=4&amp;s=96" width="52" height="52" alt="@SDFSCSFDSD" /></a>
  <a href="https://github.com/shay42z" title="@shay42z"><img src="https://avatars.githubusercontent.com/u/340015957?v=4&amp;s=96" width="52" height="52" alt="@shay42z" /></a>
  <a href="https://github.com/Shinyeiceblue" title="@Shinyeiceblue"><img src="https://avatars.githubusercontent.com/u/90507671?v=4&amp;s=96" width="52" height="52" alt="@Shinyeiceblue" /></a>
  <a href="https://github.com/Sierror0908" title="@Sierror0908"><img src="https://avatars.githubusercontent.com/u/168181687?v=4&amp;s=96" width="52" height="52" alt="@Sierror0908" /></a>
  <a href="https://github.com/Sorenyou" title="@Sorenyou"><img src="https://avatars.githubusercontent.com/u/102862945?v=4&amp;s=96" width="52" height="52" alt="@Sorenyou" /></a>
  <a href="https://github.com/Sunburst07" title="@Sunburst07"><img src="https://avatars.githubusercontent.com/u/304531735?u=18fbc1923acc4d1ae71fe6718e896fd0ac24136c&amp;v=4&amp;s=96" width="52" height="52" alt="@Sunburst07" /></a>
  <a href="https://github.com/sunyufeilaw" title="@sunyufeilaw"><img src="https://avatars.githubusercontent.com/u/135318101?u=08e89bc5e983d72be967b103494b2be217d9f3c6&amp;v=4&amp;s=96" width="52" height="52" alt="@sunyufeilaw" /></a>
  <a href="https://github.com/SZULIN02" title="@SZULIN02"><img src="https://avatars.githubusercontent.com/u/360780132?v=4&amp;s=96" width="52" height="52" alt="@SZULIN02" /></a>
  <a href="https://github.com/taohuang1998th-droid" title="@taohuang1998th-droid"><img src="https://avatars.githubusercontent.com/u/269095561?v=4&amp;s=96" width="52" height="52" alt="@taohuang1998th-droid" /></a>
  <a href="https://github.com/TingRubato" title="@TingRubato"><img src="https://avatars.githubusercontent.com/u/29974463?v=4&amp;s=96" width="52" height="52" alt="@TingRubato" /></a>
  <a href="https://github.com/tongkeliu" title="@tongkeliu"><img src="https://avatars.githubusercontent.com/u/119164437?v=4&amp;s=96" width="52" height="52" alt="@tongkeliu" /></a>
  <a href="https://github.com/topologic007" title="@topologic007"><img src="https://avatars.githubusercontent.com/u/166348729?v=4&amp;s=96" width="52" height="52" alt="@topologic007" /></a>
  <a href="https://github.com/Trut2110" title="@Trut2110"><img src="https://avatars.githubusercontent.com/u/178450668?v=4&amp;s=96" width="52" height="52" alt="@Trut2110" /></a>
  <a href="https://github.com/vexpaer" title="@vexpaer"><img src="https://avatars.githubusercontent.com/u/57309907?u=d3853c894a65da5f03e6b0f3231fe89f401f0f98&amp;v=4&amp;s=96" width="52" height="52" alt="@vexpaer" /></a>
  <a href="https://github.com/viceversah90-commits" title="@viceversah90-commits"><img src="https://avatars.githubusercontent.com/u/293065612?v=4&amp;s=96" width="52" height="52" alt="@viceversah90-commits" /></a>
  <a href="https://github.com/Vierblatt" title="@Vierblatt"><img src="https://avatars.githubusercontent.com/u/185149007?u=1b802dbf5bcdca309a5fbdf49bf731a6c15f0b3e&amp;v=4&amp;s=96" width="52" height="52" alt="@Vierblatt" /></a>
  <a href="https://github.com/visail" title="@visail"><img src="https://avatars.githubusercontent.com/u/16912179?v=4&amp;s=96" width="52" height="52" alt="@visail" /></a>
  <a href="https://github.com/w1ndz321" title="@w1ndz321"><img src="https://avatars.githubusercontent.com/u/106135010?v=4&amp;s=96" width="52" height="52" alt="@w1ndz321" /></a>
  <a href="https://github.com/weartem13" title="@weartem13"><img src="https://avatars.githubusercontent.com/u/146886523?v=4&amp;s=96" width="52" height="52" alt="@weartem13" /></a>
  <a href="https://github.com/WenjieChenfromChina" title="@WenjieChenfromChina"><img src="https://avatars.githubusercontent.com/u/159882841?v=4&amp;s=96" width="52" height="52" alt="@WenjieChenfromChina" /></a>
  <a href="https://github.com/xueli142" title="@xueli142"><img src="https://avatars.githubusercontent.com/u/186011366?v=4&amp;s=96" width="52" height="52" alt="@xueli142" /></a>
  <a href="https://github.com/Xukye" title="@Xukye"><img src="https://avatars.githubusercontent.com/u/258487684?v=4&amp;s=96" width="52" height="52" alt="@Xukye" /></a>
  <a href="https://github.com/YinkaiYu" title="@YinkaiYu"><img src="https://avatars.githubusercontent.com/u/104674783?v=4&amp;s=96" width="52" height="52" alt="@YinkaiYu" /></a>
  <a href="https://github.com/youwei16" title="@youwei16"><img src="https://avatars.githubusercontent.com/u/40784982?v=4&amp;s=96" width="52" height="52" alt="@youwei16" /></a>
  <a href="https://github.com/yuhaodi11-maker" title="@yuhaodi11-maker"><img src="https://avatars.githubusercontent.com/u/297318140?v=4&amp;s=96" width="52" height="52" alt="@yuhaodi11-maker" /></a>
  <a href="https://github.com/zaenzhang" title="@zaenzhang"><img src="https://avatars.githubusercontent.com/u/23573175?v=4&amp;s=96" width="52" height="52" alt="@zaenzhang" /></a>
  <a href="https://github.com/ZeYyX711" title="@ZeYyX711"><img src="https://avatars.githubusercontent.com/u/110070843?u=f4f7c468f87e8d2b97fcb56207a477661c8db539&amp;v=4&amp;s=96" width="52" height="52" alt="@ZeYyX711" /></a>
  <a href="https://github.com/Zhen1999" title="@Zhen1999"><img src="https://avatars.githubusercontent.com/u/64884652?v=4&amp;s=96" width="52" height="52" alt="@Zhen1999" /></a>
  <a href="https://github.com/zhoukirk" title="@zhoukirk"><img src="https://avatars.githubusercontent.com/u/197412012?v=4&amp;s=96" width="52" height="52" alt="@zhoukirk" /></a>
  <a href="https://github.com/ztygemini-tech" title="@ztygemini-tech"><img src="https://avatars.githubusercontent.com/u/262260210?v=4&amp;s=96" width="52" height="52" alt="@ztygemini-tech" /></a>
</p>
<details>
  <summary>Browse all 87 contributors alphabetically</summary>
  <p><a href="https://github.com/1152405245hwc-coder">@1152405245hwc-coder</a> · <a href="https://github.com/2334602112-collab">@2334602112-collab</a> · <a href="https://github.com/394112866-spec">@394112866-spec</a> · <a href="https://github.com/Acfufu">@Acfufu</a> · <a href="https://github.com/alan-yahya">@alan-yahya</a> · <a href="https://github.com/alexfanzong">@alexfanzong</a> · <a href="https://github.com/asecond001">@asecond001</a> · <a href="https://github.com/Athanasy-uni">@Athanasy-uni</a> · <a href="https://github.com/baiyu-bit">@baiyu-bit</a> · <a href="https://github.com/blgbin413-cmyk">@blgbin413-cmyk</a> · <a href="https://github.com/byronwangby-rgb">@byronwangby-rgb</a> · <a href="https://github.com/Charlie-Wang-03">@Charlie-Wang-03</a> · <a href="https://github.com/ChenfaZheng">@ChenfaZheng</a> · <a href="https://github.com/cjlmwcy">@cjlmwcy</a> · <a href="https://github.com/congwen-dotcom">@congwen-dotcom</a> · <a href="https://github.com/crazywoola">@crazywoola</a> · <a href="https://github.com/cuplerGan">@cuplerGan</a> · <a href="https://github.com/cursoragent">@cursoragent</a> · <a href="https://github.com/Egbertjing">@Egbertjing</a> · <a href="https://github.com/Foamfish01">@Foamfish01</a> · <a href="https://github.com/Furinaaa-Cancan">@Furinaaa-Cancan</a> · <a href="https://github.com/GarrisonDivision">@GarrisonDivision</a> · <a href="https://github.com/haotw">@haotw</a> · <a href="https://github.com/HDH666">@HDH666</a> · <a href="https://github.com/howtoenter">@howtoenter</a> · <a href="https://github.com/jianhaoling0610-dot">@jianhaoling0610-dot</a> · <a href="https://github.com/jiashenggu">@jiashenggu</a> · <a href="https://github.com/Juwan-Hwang">@Juwan-Hwang</a> · <a href="https://github.com/King-ty">@King-ty</a> · <a href="https://github.com/KoshiBebop">@KoshiBebop</a> · <a href="https://github.com/Kuwernv">@Kuwernv</a> · <a href="https://github.com/laazy">@laazy</a> · <a href="https://github.com/LaDeFire">@LaDeFire</a> · <a href="https://github.com/LaugHan">@LaugHan</a> · <a href="https://github.com/LianghongMo">@LianghongMo</a> · <a href="https://github.com/linbing110">@linbing110</a> · <a href="https://github.com/Luminous50">@Luminous50</a> · <a href="https://github.com/maix00">@maix00</a> · <a href="https://github.com/mengmengjiang1999">@mengmengjiang1999</a> · <a href="https://github.com/messyqokee">@messyqokee</a> · <a href="https://github.com/Mikkalis2">@Mikkalis2</a> · <a href="https://github.com/Mu-scorpio">@Mu-scorpio</a> · <a href="https://github.com/myYangyunfan">@myYangyunfan</a> · <a href="https://github.com/new-master">@new-master</a> · <a href="https://github.com/Nimm0ny">@Nimm0ny</a> · <a href="https://github.com/nintendomustdie">@nintendomustdie</a> · <a href="https://github.com/panh99">@panh99</a> · <a href="https://github.com/Penryn-wu">@Penryn-wu</a> · <a href="https://github.com/picasso250">@picasso250</a> · <a href="https://github.com/Practicalladder">@Practicalladder</a> · <a href="https://github.com/randomcat4">@randomcat4</a> · <a href="https://github.com/RichardHuang0001">@RichardHuang0001</a> · <a href="https://github.com/ripple-zhu">@ripple-zhu</a> · <a href="https://github.com/ruwoxichen11">@ruwoxichen11</a> · <a href="https://github.com/SamirXueFCIPS">@SamirXueFCIPS</a> · <a href="https://github.com/SCP-2048">@SCP-2048</a> · <a href="https://github.com/scruple2026">@scruple2026</a> · <a href="https://github.com/SDFSCSFDSD">@SDFSCSFDSD</a> · <a href="https://github.com/shay42z">@shay42z</a> · <a href="https://github.com/Shinyeiceblue">@Shinyeiceblue</a> · <a href="https://github.com/Sierror0908">@Sierror0908</a> · <a href="https://github.com/Sorenyou">@Sorenyou</a> · <a href="https://github.com/Sunburst07">@Sunburst07</a> · <a href="https://github.com/sunyufeilaw">@sunyufeilaw</a> · <a href="https://github.com/SZULIN02">@SZULIN02</a> · <a href="https://github.com/taohuang1998th-droid">@taohuang1998th-droid</a> · <a href="https://github.com/TingRubato">@TingRubato</a> · <a href="https://github.com/tongkeliu">@tongkeliu</a> · <a href="https://github.com/topologic007">@topologic007</a> · <a href="https://github.com/Trut2110">@Trut2110</a> · <a href="https://github.com/vexpaer">@vexpaer</a> · <a href="https://github.com/viceversah90-commits">@viceversah90-commits</a> · <a href="https://github.com/Vierblatt">@Vierblatt</a> · <a href="https://github.com/visail">@visail</a> · <a href="https://github.com/w1ndz321">@w1ndz321</a> · <a href="https://github.com/weartem13">@weartem13</a> · <a href="https://github.com/WenjieChenfromChina">@WenjieChenfromChina</a> · <a href="https://github.com/xueli142">@xueli142</a> · <a href="https://github.com/Xukye">@Xukye</a> · <a href="https://github.com/YinkaiYu">@YinkaiYu</a> · <a href="https://github.com/youwei16">@youwei16</a> · <a href="https://github.com/yuhaodi11-maker">@yuhaodi11-maker</a> · <a href="https://github.com/zaenzhang">@zaenzhang</a> · <a href="https://github.com/ZeYyX711">@ZeYyX711</a> · <a href="https://github.com/Zhen1999">@Zhen1999</a> · <a href="https://github.com/zhoukirk">@zhoukirk</a> · <a href="https://github.com/ztygemini-tech">@ztygemini-tech</a></p>
</details>
<!-- contributors:end -->

- **License**: Code, formalizations, and documentation are licensed under **Apache License 2.0** ([`LICENSE`](LICENSE)). Verbatim PRC statutory and judicial texts in `corpus/` are public-domain state-organ documents under Article 5(1) of the PRC Copyright Law ([`NOTICE`](NOTICE)).
- **Disclaimer**: This repository is strictly for legislative research, legal scholarship, and educational purposes; it does not constitute formal legal, tax, or HR advice for any specific case.

## 8. Citation

If this repository's Lean 4 formalizations, structured statutory datasets, or research reports are useful in your research, please cite the project using [`CITATION.cff`](CITATION.cff) (or click **Cite this repository** in the GitHub sidebar). When citing specific coverage figures, draft-amendment tests, or individual proofs, we recommend also noting the **access date**, **Git commit**, or **specific report URL** for reproducibility.

**BibTeX**:

```bibtex
@software{lean_cn_law,
  author  = {{Lean CN Law Community}},
  title   = {{LEAN-CHINA-LAW}: Formal Verification and Legislative Analysis of {PRC} Law},
  year    = {2026},
  url     = {https://github.com/lean-cn-law/lean-cn-law},
  note    = {Portal: https://lean-cn-law.com/}
}
```

**APA**:

```text
Lean CN Law Community. (2026). LEAN-CHINA-LAW: Formal Verification and Legislative Analysis of PRC Law [Computer software]. GitHub. https://github.com/lean-cn-law/lean-cn-law
```

For Chinese citation formats (GB/T 7714 and PRC legal footnotes), see [README.md](README.md).

## 9. Star History

Passed 100 stars in under 61 hours and 1,247 merged PRs in its launch week; ranked #2 worldwide by forks (behind only Google DeepMind) and #5 by stars among 10,000+ Lean repositories created in December 2026, #1 worldwide in both stars and forks in the `computational-law` topic, held Top 4 for 10 consecutive updates on MIT's global Lean leaderboard, and entered the Global Top 10 across all three boards (Overall, Star Growth, and Proof Activity) as #1 in Law & Policy on all three.

[![GitHub stars over time](https://api.star-history.com/svg?repos=lean-cn-law/lean-cn-law&type=Date)](https://www.star-history.com/#lean-cn-law/lean-cn-law&Date)
