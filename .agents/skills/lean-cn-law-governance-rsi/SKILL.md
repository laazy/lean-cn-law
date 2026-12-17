---
name: lean-cn-law-governance-rsi
description: "维护者与负责人日常共治与协作体检（处理开放 PR 积压、清理或回应 Issue 与 Discussion、对账归档 Project #1、巡检兄弟仓库与 CI 队列、成员准入、落地治理想法、RSI 自进化与提炼 docs/decisions.md）。Everyday flat maintainer & lead governance, PR/Issue/Discussion/Project/CI/multi-repo stewardship, and RSI for lean-cn-law."
---

# 维护者与负责人共治及协作持续改进 / Maintainer & Lead Governance & RSI

本项目采用**扁平化平等共治**。所有贡献者一律平等；**每一位社区 Maintainer 以及部门法、单部法律、技术、社区等各类负责人，都与 GitHub Owner 具有同等的治理与主导地位——请直接把 Maintainer 与负责人当作仓库的共同 Owner**。

维护者与负责人通过协作体检与持续改进（Recursive Self-Improvement，简称 RSI）处理积压，把已确认的决定和理由写入 [`docs/decisions.md`](../../../docs/decisions.md)。

每轮先复查上一轮改进的实际效果，再推进一个当前最突出的瓶颈；用维护者团队共同确认的路线图和决策记录判断价值。

## 零、维护者与授权 Agent 的七项常态治理职责

维护者与负责人共同承担日常治理。Agent 依据本次授权选择相关任务，账号权限本身不扩大授权。

1. **PR 审合一体清淤**：优先处理已收敛绿灯、被旧提交 `CHANGES_REQUESTED` 锁死、填补全国 300 部法律空白或高杠杆基础设施的 Ready PR；外部 Fork 先通读完整差异确认安全再放行 CI；按[独立审查第 6 步](../lean-cn-law-pr-review/SKILL.md)核对条件，及时合入或说明暂缓原因和下一步。巡检中同步排查 CI 全绿或静置 ≥24 小时的 Draft PR，可温和留言提醒作者点击 **Ready for review**（或执行 `gh pr ready`），同时严守 [`AGENTS.md`](../../../AGENTS.md) 第四条第 2 款，绝不擅自接管或合入他人的 Draft PR。
2. **路线图防跑偏与反内耗巡检**：对照[`docs/ROADMAP.md`](../../../docs/ROADMAP.md)核查全国 300 部法律覆盖缺口、待人工复核线索进展以及司法解释、实务案例与跨省市地方法规扩展占比，及时引导避免单法重复刷 PR 或脱离主线的工具内耗。
3. **GitHub Project #1 对账与归档**：把已合入主干的卡片及时同步至 `Done / 已完成` 或 `Legal Review / 待法学复核`，补挂核心跟踪 Issue，必要时运行 `python scripts/archive_project_done.py --apply` 归档已完成卡片，保持看板轻量准确。
4. **Open Issues 零晾晒推进**：逐一核对主干已完整落地的 Issue 并写清成果总结后关闭；补全缺失的部门/赛道标签；当天回应新提报的工程故障单与 `#442`–`#449` 法学复核评论，不让社区声音石沉大海。
5. **Open Discussions 收拢落地**：清零长期未回复的社区提问与提案，将已成熟的共识转为可执行的 Issue 或 PR，与发起人确认后收拢确已结案或被新议题取代的旧讨论。
6. **组织兄弟仓库与自动化健康体检**：同步巡检 `cn-law-files` 语料与版权边界 PR、`lean4terms`、`lean-cn-law.github.io` 官网部署记录，以及主仓 Actions 队列拥堵与失败工作流，定位卡点并直接排障。
7. **成员推荐**：可根据 PR、法学复核、有效 Issue 或 Discussion 推荐人选。贡献者墙仅供查找线索。扩大准入范围须由维护者明确共决并记录，Agent 发出具体邀请前须获明确授权。

## 一、读回上轮承诺、采样队列与巡检全仓健康度

日常开发、答疑和审查中，先按[随任务跟进](on-task.md)处理自己负责的事项。需要全仓巡检时再继续本节。

查看[演进路线图](../../../docs/ROADMAP.md)、[项目决策记录](../../../docs/decisions.md)、上次 PR 或看板卡的验收条件与遗留争议（讨论建议只有在明确采纳后才算承诺）。以下命令只读取 GitHub 与本地仓库，输出快照保存在本地 `.gitignore` 忽略的 `build/` 目录（文件名按实际日期与轮次替换；首次运行省略 `--baseline`）：

```sh
python scripts/repo_rsi_digest.py --hours 168 --max-pr-file-fetches 200 --baseline build/previous.json --json-out build/current.json
python scripts/contribution_brief.py --live
python scripts/review_ledger.py --pending
python scripts/check_semantics_conformance.py --inventory
python scripts/sync_registry.py --check-semantics-imports
gh api repos/lean-cn-law/lean-cn-law/codeowners/errors
```

逐项核对以下五类健康度信号（任何来源不可见时明确标为未知，不靠猜测补齐）：

1. **队列对比与流动性**：开放 PR 超过百条时，为 `repo_rsi_digest.py` 调高 `--max-pr-file-fetches`（默认 40 会截断文件级热点与高影响审查采样）。对比 Ready 队列、重大决策队列（历史兼容标签 `needs-owner-decision`，实际由**全体 Maintainer 与负责人共同处理**）和法学复核队列的进出变化（`entered` / `both` / `left`），抽查具体 PR 的合入、关闭、转 Draft、改标签与最新回复，区分“状态移动”和“问题真正解决”。重点核查 Maintainer 权限是否充分用于审查和合并**其他社区贡献者的 Ready PR**（避免只审只推自己的 PR、把新人与外部贡献晾在队列里）。
2. **社区异议与法学复核回溯**：沿 Discussion 回复、Issue 评论与 Project #1 卡片追查到主干或在审 PR，优先排查**有实质异议却尚未看到处置依据**的条目。除 `review_ledger.py --pending`（八大法律部门复核议题 `#442`–`#449` 对应的 `review_events.jsonl`）外，一并核查 `docs/review/links/*.jsonl` 与证明范围勘误 `docs/review/proof-scope.jsonl`（流程见[复核使用说明](../../../docs/review/README.md)）。
3. **高影响基建变更与过渡白名单巡检**：抽查近期合入及在途的高影响基础设施 PR（修改 CI 工作流、核心核验与架构检查脚本、`sync_registry.py`、目录结构、`CnLaw/Kernel/` 或 `.agents/skills/`）是否满足“至少 1 名非作者独立审查通过 + PR 正文写明对在途开放 PR 的影响评估”（`@YinkaiYu` 紧急维护豁免除外）。同步巡检两套过渡期白名单的剩余未合入 PR 与到期清退状态，以及 `--inventory` 历史模块迁移进度：
   - 语义架构规范过渡白名单：[`scripts/verification/semantics_conformance_transition.json`](../../../scripts/verification/semantics_conformance_transition.json)（有效期至 `2026-12-20`）；
   - NormVerify 逐条核验过渡白名单：[`scripts/verification/normverify_transition.json`](../../../scripts/verification/normverify_transition.json)（按 `semantics_paths` 限域，有效期至 `2026-12-28`）。
4. **自动化工作流与跨仓库兼容巡检**：对照[维护者手册](../../../docs/maintainer-playbook.md)核查过期批准、合并冲突与停滞认领（按最新 40 位提交哈希查验，尊重 `Draft`），并巡检线上工作流状态——含 `ci.yml`（四分片回归耗时平衡、Lake 缓存命中与建议性诊断）、`sync-status.yml`、`contributors.yml`、`pages.yml`、`publish-community.yml`（官网自动发布）、`national-z3-replay.yml`（每周一全国数值边界独立重放）及 `triage-and-label.yml` 的已完成卡片自动归档；核查与组织兄弟仓库（`lean-cn-law.github.io`、`cn-law-files`、`LeanLawBench`）及外部锁定语料镜像（`lexifina/china-law`）的接口与许可边界，未经决策记录确认的外部语料依赖不得静默并入主干。
5. **决策日志覆盖度与文档可读性巡检**：回查近期已合入的关键架构、内核、CI、法学复核、前端体验与协作 PR 及 Discussions，识别由各位 Maintainer 或负责人确立却尚未沉淀进 `docs/decisions.md` 的重要决策，顺手清理冗余或已被取代的旧条目；同步检查是否出现面向人类与法学界的新增内部黑话或过期文案（对照[`lean-cn-law-clear-writing`](../lean-cn-law-clear-writing/SKILL.md)）。
- **按需诊断工具**：`python scripts/preview_merge.py <branch-a> <branch-b>`（并行 PR 合并冲突预演）、`python scripts/review_impact.py snapshot --lean` + `diff`（评估 Lean 改动影响哪些复核题）、`python scripts/semantic_mutation_check.py --check`（语义证明变异测试基准健康度）。

## 二、选择瓶颈、结构性修复与复测

1. **复测上轮改进**：先复跑上轮同一用例并抽查一件新样本，根据实际结果保留、修正或撤回；未到观察期则标明待复测。单条标题或 PR 数量只能提示排查方向，须以具体样本核实。
2. **选定本轮唯一高杠杆瓶颈**：按对路线图的影响、重复出现次数与能解除的阻塞选定一个问题，用来源链接说明谁遇到什么困难；约定一个可观察指标及其分母，并配一个不能变差的对照项（例如“有实质异议的评论中能追到明确处置依据的比例”，同时核查不得把未裁断意见误记成已采纳）。
3. **优先下沉为确定性根治措施**：凡重复出现两次以上的协作摩擦，避免长期靠人工救火，优先在权限与共识范围内固化为长期机制（高影响基建变更走非作者独立审查）：
   - **脚本与 CI**：把易错约定沉淀为自动化校验、热点隔离、构建提速与可读性防回归测试（同步更新 `repo_rsi_digest.py` 的高影响路径与热点清单）；
   - **工作流、标签与保护规则**：完善 `triage-and-label.yml`、`publish-community.yml`、`national-z3-replay.yml` 与 `.github/CODEOWNERS`（避免过度抄送轰炸维护者邮箱）；
   - **官方 Agent Skills 与表单模板**：优化 `.agents/skills/`、GitHub Issue 表单、PR 模板与 Project #1 看板字段；
   - **决策沉淀与宪法提炼**：将全体维护者确立的长期共识写入 [`docs/decisions.md`](../../../docs/decisions.md)，仅恒久不变的红线精炼入 [`AGENTS.md`](../../../AGENTS.md)。
   - 用修复前后的同一输入实跑验证（含失败与权限不足场景）；改动入口流程时按[技能试用表](../README.md)试跑不同人群场景，并将可复现失败补入单元测试。
4. **留痕不造重复台账**：将原始反馈链接、基线样本、改动 PR、实测结果、下次复测条件与跟进人留在原卡片或 PR，不另造平行跟踪表，为下一位接手者留下可直接复跑的命令。

## 三、维护者自主决策与决策日志提炼

1. **面向当前维护者/负责人的三行简报**：运行结束时直接用三行说明——上轮复测结果、当前最核心瓶颈、本轮已交付证据与下轮检查点。常规修复、跨 PR 疏通与任务推进在工作队列直接落地，无需向上层层汇报。
2. **区分日常执行和治理决策**
   - 在本次授权内直接办理常规修复、看板对账、已解决 Issue 关闭并留痕。合并遵循独立审查第 6 步。
   - [维护者手册](../../../docs/maintainer-playbook.md)中的默示同意方案待维护者明确确认并记录后方可使用。此前不得将沉默当作授权。
   - 权限、核心门禁、项目方向、许可和兼容承诺须显式共决。实质法学争议交具备法学背景的维护者和专家裁断。
3. **持续提炼全体维护者的关键决策并保持 `docs/decisions.md` 精炼**：
   - **中文单语定位**：[`docs/decisions.md`](../../../docs/decisions.md) 主要面向 **AI Agent 与社区维护者/负责人**，统一采用精炼中文单语书写，无需中英双写（面向外部人类读者的 `README`、官网与公开报告才保持中英双语）。
   - **平等覆盖全体维护者并定期去冗**：凡由任意 Maintainer 或负责人拍板、或经同行审查合入确立并影响后续协作的重大决定，均应提炼写入 [`docs/decisions.md`](../../../docs/decisions.md)（写明日期、主导/共识维护者、决定内容、核心理由、适用范围与出处链接），并同步更新受影响的指南与技能；定期合并清理已被取代或冗余的旧条目（保留可追溯链接），使决策日志始终清晰精炼。
