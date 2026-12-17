---
name: lean-cn-law-domain-lead
description: "部门法与单部法律负责人日常统筹（处理本部门 Issue 与复核线索、Project #1 建卡对账与派单跟进、按章合批拆解、月度交接、生成零代码资深法学顾问评审简报；权限范围内可逆动作直接执行）。Department and single-statute lead coordination workflow for lean-cn-law."
---

# `lean-cn-law-domain-lead` — 部门 / 单法负责人统筹轨道 / Department & Statute Lead Track

本技能面向负责八大法律部门之一（宪法相关法、民法商法、行政法、经济法、社会法、生态环境法、刑法、诉讼与非诉讼程序法）或单部重点法律/司法解释专题的**部门 / 单法负责人（Domain Lead）**。

## 一、明确职责边界：Domain Lead ≠ Maintainer

两类角色分工清晰，可由不同成员搭档，也可由同一成员兼任：

| 维度 | 部门 / 单法负责人（Domain Lead） | 维护者（Maintainer） |
|---|---|---|
| **核心职责** | 本部门路线拆解、选题排期、在 Project #1 主动派单与跟进、跟踪法学复核共识、组织月度轮换交接、编制资深法学顾问书面评审简报 | 主动对其他社区贡献者的 Ready PR 执行渐进式独立审查、核准外部 Fork CI、推动合并与版本维护，并在 Discussions 提出洞见、引领方向与调度社区贡献热情 |
| **所需门槛** | 熟悉对应部门法体系或具备项目推进能力，**不需要会写 Lean 4，也不需要仓库 merge 权限** | 熟悉仓库审查规范与 CI 门禁（使用 `lean-cn-law-pr-review`） |
| **核心工作台** | [Project #1 认领看板](https://github.com/orgs/lean-cn-law/projects/1)、部门复核 Issue（`#442`–`#449`）与 [GitHub Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions) | Pull Requests、CI 检查与 `.github/CODEOWNERS` |

> 本项目扁平平等：负责人、Maintainer 与 GitHub Owner 在社区治理与方向主导上处于同等地位（请把负责人与 Maintainer 视同项目共同 Owner），分工仅代表公共志愿协作侧重而非等级头衔；所有贡献者一律平等。

## 二、工作流 A：本部门盘点、拆解与 Project #1 主动派单

先用 `python scripts/contribution_brief.py --live` 找关联线索。单次帮忙跟进讨论的人可以直接交付一份核查结果，无须承担长期职责。按[入口](../lean-cn-law-start/SKILL.md)确认其意愿，再按兴趣和可用时间安排协作。对外发布、改看板和指派按已有授权与本人意愿执行。

先逐张数出眼前可见的卡片及各状态数量，再与历史描述核对。过去的数量不能当作当前积压。即使只看到部分卡片，也直接把这几张的核对结果写成原帖回复。逐卡列出 **卡片链接、关联 PR 与版本、已核事实、未决问题、建议状态**。区分曾经发生的问题和现在仍存在的差异。标题里的 PR 编号只是线索，查正文、仓库、合入记录和实际主干差异。草稿卡与原生 PR 卡分别核对。保留待法学复核卡，遇到多 PR、状态矛盾或缺失证据就列明原因。

- **日常维护**：在本次授权内直接核对看板、补全字段、按章合批建卡，更新已合入且无待决事项的卡片并留痕。缺少写权限时准备回复草稿。涉及流程变更时遵循[维护者手册](../../../docs/maintainer-playbook.md)，不得提前采用待决的默示同意方案。

1. **拉取本部门现存线索与进度**：
   - 每周用 `python scripts/semantic_coverage.py --uncovered --department <Dept>`（按部门过滤，如 `Economic`、`CivilCommercial`）核查本部门尚未登记专题的法律，结合开放 PR、已有模块及看板卡片区分“已有模型待补登记”与“尚未建模”；严格遵守 [`docs/decisions.md`](../../../docs/decisions.md) 确立的**实质建模准入红线**，不派发仅照搬单句固定罚款的浅层占位任务凑部数。每轮优先安排能填补真实缺口或修正既有规则的批次，为已就绪批次协调独立审查；有积压时先协助疏通再增加并行任务。
   - 核查本部门的各类待复核材料：全国 300 部法律条文语义初筛分册（[`reports/national_300_semantic_audit/`](../../../reports/national_300_semantic_audit/README.md) 对应 `01`–`09` 文件）、全国法律与行政法规数值边界排查报告（[`reports/national_300_z3_audit.md`](../../../reports/national_300_z3_audit.md)、[`reports/admin_regs_z3_audit.md`](../../../reports/admin_regs_z3_audit.md)）、引用与名称静态核查及跨版本条号映射报告（[`reports/national_310_static_audit.md`](../../../reports/national_310_static_audit.md)、[`reports/ji_static_audit.md`](../../../reports/ji_static_audit.md)、[`reports/edition_links.md`](../../../reports/edition_links.md)）、法定定义分歧评审包（[`reports/expert_review_packets/`](../../../reports/expert_review_packets/)）、公开案例实务检验进展（[`reports/practice-review/README.md`](../../../reports/practice-review/README.md) 与 [`docs/review/practice.md`](../../../docs/review/practice.md)）、跨来源合并去重总清单（[`results/unified_defects_ledger.json`](../../../results/unified_defects_ledger.json)）以及待关联复核意见（`python scripts/review_ledger.py --pending`）；
   - 查询本部门开放 Issue（`#442`–`#449`、`dept:*` 标签）与 [Project #1](https://github.com/orgs/lean-cn-law/projects/1) 上按 `Department` 筛选的全部卡片（含实务案例检验轨道生成的 `Legal Review` 卡片）。
2. **按章 / 按专题合批拆解（拒绝碎片化）**：
   - 将零散条文聚合为有清晰法理边界的**整章、整法、司法解释联动或同类缺陷合批卡片**（单张卡片覆盖 1 个连贯专题或 3–6 条关联高优线索），避免诱发单条微 PR；
   - 在 Project #1 为每张卡片补全 `Department`、`Track`、`Skill Track`（`Legal Review` / `Lean Engineering` / `Cross-Disciplinary` / `Domain Lead`）与清晰的验收边界，并主动配置 `Assignees`（命令行参考 [`docs/developer-guide.md`](../../../docs/developer-guide.md)「GitHub Projects CLI」）。
3. **周期跟进与防卡顿**：
   - 每周巡检本部门 `In Progress / 进行中` 卡片：对超过 7–14 天无提交或无评论的卡片，先礼貌询问进展，经贡献者确认无暇继续并获授权后释放 `Assignees` 回退为 `Todo / 待认领`，绝不强行接管仍在推进的 `Draft` PR；待法学复核的卡片切换为 `Legal Review / 待法学复核`，合入完成且验收与待决事项均已处理后再更新为 `Done / 已完成`（注意 `triage-and-label.yml` 的 `archive-done` 任务每 30 分钟会自动归档 `Done` 卡片，勿在仍有未决复核项时提前置为 `Done`）；
   - 将需要法学把关的条目贴上 `needs-legal-review`，仅将影响公开定性、跨部门路线方向或需维护者团队共同裁断的重大事项贴上 `needs-owner-decision`（兼容既有标签名，由全体 Maintainer 与负责人共同决策，而非单点丢给某一位 Owner）；
   - **新人欢迎与分阶段正反馈（按需加载）**：当社区成员在本部门完成认领、复核或 PR 时，按需读取 [`../lean-cn-law-start/contributor-feedback-loop.md`](../lean-cn-law-start/contributor-feedback-loop.md) 对应阶段在对话中给予回执与共治引导（绝不写入源码、PR 审查结论或第三节《致资深法学顾问书面评审简报》）。
4. **月度轮换与无损交接**：
   - 负责人如需轮换或休假，由 AI 一键生成 1 页《部门月度交接备忘》（含：已完成专题与合并 PR、在审 PR 与阻塞点、待复核 Top 10 高优线索、下一月优先拆解清单），发至本部门 Discussion 或部门复核置顶回复完成平滑交接。

## 三、工作流 B：一键生成《致资深法学顾问书面评审简报》（零代码，1–2 页）

面向**时间极为宝贵、不使用 GitHub、也不阅读代码**的资深法学教授、学部委员、资深法官或立法工作顾问，AI 按下列严格规格从本部门已获社区初筛与 Lean 核验的成果中提炼一份 **1–2 页、5–10 分钟可读完的零代码书面简报**：

### 1. 选材铁律（宁缺毋滥）
- 每次简报仅精选 **3–5 项**本部门含金量最高、争议最清晰的问题；
- **前置过滤**：所有入选条目必须先经 AI 与社区核查过现行司法解释、行政法规与部门规章，已排除低级误报，只把真正值得资深专家把关的硬核问题呈上桌。

### 2. 排版铁律（绝对零代码、零黑话）
- **严禁出现** Lean 代码片段、变量名、文件路径、Git 哈希、Issue/PR 编号刷屏或 `@handle` 缩写；
- 仅引用公有领域官方成文法、司法解释、部门规章与指导性案例原文，严禁摘录受著作权保护的商业专著；
- 全文严格控制在 **A4 纸 1–2 页**（总字数约 900–1,600 字），便于直接导出 PDF、Word 或微信文档发送审阅。

### 3. 标准模板（严格按此结构生成）

```markdown
# 《致资深法学顾问书面评审简报》——[部门法名称]专题

- **编制日期**：YYYY 年 MM 月 DD 日　｜　**建议审阅用时**：约 5–10 分钟
- **核验依据**：仅据现行有效官方规范文本与公报司法解释（标注具体施行版本）
- **审阅说明**：以下 [N] 项条目已经形式化逻辑核验并完成现行司法解释初筛，恳请就法教义学定性与修法方向惠予简明批注（直接勾选或留 1–2 句意见即可）。

---

### 条目一：[法律名称]第 [X] 条——[12 字以内精准概括核心冲突]

1. **精准条文原文**（[法律名称] [施行版本] 第 [X] 条第 [Y] 款）：
   > “[逐字抄录关键原文，不擅改一字]”
2. **一句话具体反例**：
   [给出最小、最直观的数值或逻辑反例，例如：“违法所得 4,999 元适用固定档最高罚 10 万元；多赚 1 元达 5,000 元适用倍数档，最高反降至 5 万元。”]
3. **法教义与实务张力**：
   [1–2 句说明已核查的关联司法解释/规章及仍未消解的文义与体系矛盾。]
4. **请教顾问判断（可直接勾选或简批）**：
   - [ ] 现行实务/司法解释或体系解释是否已解决该情形？（如已解决，请提示规范依据或裁判口径）
   - [ ] 性质更偏向：`[ ] 立法技术瑕疵`　`[ ] 待补解释空白`　`[ ] 立法有意留白`
   - [ ] 备选修改方向（“[1 句拟议修法/解释案文]”）在体系上是否存在副作用？
```

### 4. 顾问反馈回流闭环
- 收到资深顾问的书面批注或口头反馈后，AI 负责将其整理为规范的中文复核记录，取得公开许可并确认署名方式后回写至对应部门复核 Issue（`#442`–`#449`）；
- 若顾问意见推翻或修正了既有公开定性，立即交由维护者按 [`docs/maintainer-playbook.md`](../../../docs/maintainer-playbook.md) 登记入 [`docs/decisions.md`](../../../docs/decisions.md) 并派发模型纠偏任务。
