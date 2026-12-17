# 维护者手册

本手册面向仓库维护者与 AI 协作代理，规范维护者主动领航、PR 分流、独立审查、人类决策沉淀、本地核验与版本发布。仓库最高原则见 [`AGENTS.md`](../AGENTS.md)，开发架构见 [`docs/developer-guide.md`](developer-guide.md)，当前进度见 [`docs/STATUS.md`](STATUS.md)。

## 零、扁平平等共治与维护者主动领航：Maintainer 与负责人即共同 Owner

本项目高度扁平，所有贡献者一律平等。**每一位社区 Maintainer 以及部门法、单部法律、技术、社区等各类负责人，在项目治理、方向引领与决策拍板上都与 GitHub Owner 处于同等地位——请直接把自己当作仓库的共同 Owner**，不要把本应由维护者团队共同推进的审查、治理和决策事务全部往某一位特定 Owner 身上推。维护者不只是被动的“代码合规质检员”，更是开源社区的共同舵手与引擎：

1. **主动审查与合并其他社区贡献者的 PR**（而不仅仅是只审、只推自己的 PR）
   - Maintain / Merge 权限不是荣誉徽章，更不是“只推进自己改动”的私人通道，而是为整个社区疏通合并队列、守护他人贡献热情的公共杠杆。
   - 建议养成定期巡检开放 PR 队列的习惯——在仓库根目录运行 `python scripts/repo_rsi_digest.py --hours 168` 即可一眼查看久等独立审查、待放行外部 Fork CI 或已绿灯待合入的 Ready PR。**优先审查、反馈并合入其他社区开发者提交的 PR**（尤其关照首次贡献者、跨界伙伴与久候反馈的高价值专题 PR），绝不陷入“只顾写自己代码、只盯自己 PR、把别人的热情晾在队列里”的局部视角。
   - 在主动提速的同时严守底线：尊重 `Draft` PR、外部 Fork 先完整审阅差异再放行 CI、高影响基建变更走非作者对称审查；遇到实质法学口径分歧或超出自身专业域的 PR，及时打上 `needs-legal-review` 或转交对应领域维护者，确保每份社区贡献都有清晰回应与着落。
2. **平等行使治理与决策权：运行 RSI 自进化、提出洞见并沉淀决策到 `docs/decisions.md`**
   - 每一位 Maintainer、负责人及其协作 AI Agent 都可以直接运行 [`.agents/skills/lean-cn-law-governance-rsi/SKILL.md`](../.agents/skills/lean-cn-law-governance-rsi/SKILL.md) 开展全仓递归自我改进（RSI），定位重复瓶颈并落地结构性修复。
   - 请积极在 [GitHub Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions)、[演进路线图](ROADMAP.md) 与 [Project #1 认领看板](https://github.com/orgs/lean-cn-law/projects/1) 中大胆提出自己的法学、架构或协作洞见，并在专长与同行共识范围内**自主拍板重要决策**，无需事事等待某一位特定 Owner 审批。
   - 凡由任意 Maintainer 或负责人确立、具有长期约束力的重大决定，均应一视同仁地**提炼写入 [`docs/decisions.md`](decisions.md)**（并定期清理已过时或冗余的旧条目），确保决策日志反映全体维护者的集体智慧，而不是只记录某一个人的历史流水账；同时及时校准偏航，确保社区始终锚定 [`AGENTS.md`](../AGENTS.md) 使命与 [`docs/ROADMAP.md`](ROADMAP.md) 高价值靶点。
3. **系统性地最大程度调度其他社区开发者的贡献热情，加快推进路线图**
   - 一位优秀维护者最大的杠杆，不只在于自己亲手写了多少行代码，更在于**把全社区分散的贡献热情充分调度与放大**：
     - **清晰拆解与引路**：把宏大路线图拆解成边界清晰、顺手可接的任务卡（`good-first-review` / `Statute Batch`），帮初来乍到的开发者与法律人迅速找到最匹配专长的切入口；
     - **主动排障与结对**：及时帮卡在 CI 报错、冲突 rebase、门禁迁移或缺少法学搭档的贡献者疏通阻塞，撮合法律人与开发者结对协作；
     - **有温度的具体认可**：在审查与对话中对扎实工作给予有据可依的具体肯定（对话式正反馈策略见[贡献正反馈指南](../.agents/skills/lean-cn-law-start/contributor-feedback-loop.md)），引导贡献者加入社区交流、持续深耕并逐步成长为下一批独立审查者与领域负责人，形成高速推进路线图的正循环。
4. **不默认熟悉 GitHub 开源协作：让 AI 副驾驶承接操作门槛**
   - 许多优秀的法学研究者、律师与行业专家维护者并不常做开源软件维护——**完全不需要先精通 Git 或 GitHub 命令行**。审阅 PR 时可直接让 AI 助手执行 [`.agents/skills/lean-cn-law-pr-review/SKILL.md`](../.agents/skills/lean-cn-law-pr-review/SKILL.md)，先将 Lean 4 代码差异自动转译为平实中文的《法条—前提—结论对照表》；涉及 Approve、Squash Merge 合并、外部 Fork CI 放行、打标签、运行 RSI 或更新 `docs/decisions.md` 时，均可让助手用直白中文说明网页点击位置，或准备好命令与文案经本人确认后代为执行。
5. **日常维护、审合一体与待决流程**
   - 维护者在职责内直接推进常规修复、看板对账、已解决 Issue 的关闭并留痕。Agent 只执行本次获授权的操作。
   - **默示同意（[待共决方案](https://github.com/lean-cn-law/lean-cn-law/pull/2676)）**。维护者明确确认并在 [`docs/decisions.md`](decisions.md) 记录理由后，方可用于需要同行知晓的可逆流程或文档调整。公开方案、影响、起算时间和 24–48 小时内的明确截止时间，注明时区。出现实质异议即暂停执行并公开讨论，异议解决前不得执行。到期无实质异议仍须完成适用的独立审查和检查。
   - 权限、核心门禁、项目方向、许可和兼容承诺须显式共决。实质法学争议交具备法学背景的维护者和专家裁断。
   - **审合一体**。未参与编写的审查者不得修改 PR 分支。具备合并权限者核对最新提交的独立结论、必需检查、评审线程、待决标签、旧异议、主干变化和堆叠关系后，符合条件默认及时合入。暂缓须说明原因和下一步。Agent 未获本次合并授权时按实际状态交接。

---

## 一、PR 接收与分流规范

1. **Draft PR 边界原则**
   - 严禁擅自合入、关闭或强行接管仍处于 `Draft` 状态的 PR。
   - 若发现规范偏差，应在 PR 评论区一次性给出具体、可执行的修订建议（例如拆分公众报告、消除全局 `maxRecDepth` 等），等待作者将其转为 `Ready for review` 后再启动审查与协同修订。
2. **开发 PR 与公众报告严格分离、保持批量粒度与热点隔离**
   - 面向语料收录、语义建模与技术文档的常规开发 PR（改动 `corpus/`、`CnLaw/`、`scripts/`、`docs/mapping/` 等）**不得顺带撰写或改动图文公众报告**（`site/public/`）。公众科普长文应使用独立 PR 或 Issue 协同打磨，确保技术核验进度不被文字排版阻滞。
   - **按法/按章合批与零冲突隔离**：引导贡献者将同一法律、同一章节或同一专题的规则合批为一个专题 PR 或 Stacked PR（除非系证成独立法定缺陷或定向修补）；任务认领引导至 [GitHub Projects](https://github.com/orgs/lean-cn-law/projects/1) 与 [GitHub Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions)，不新开单条认领 Issue；专题 PR 只写自身模块与 `docs/{,en/}mapping/<dept>/` 分片，不手改全仓自动生成文件，按第四节完成本地全量核验，合入后由自动化刷新生成文件。
3. **历史归档纯度红线**
   - 涉及增量更新时，在 `docs/findings-for-public.md`、`docs/amendment-proposals.md`、`docs/legal-mapping.md`（及对应 `docs/en/` 英文版）中的所有新增内容**必须置于最新分期标记下方**（专题映射优先写入 `docs/{,en/}mapping/<dept>/` 分片）。
   - 合入前须检查已冻结的一、二期研究与公众报告归档 HTML 对 `main` 保持零预期外差异。
4. **堆叠 PR（Stacked PR）安全合并策略**
   - 若开放中的后续 PR（如 PR #B）以先发 PR 的分支（如 PR #A）为 `base`，**先合入 PR #A 时严禁传递 `--delete-branch`**。
   - 合入 PR #A 之前，先将 PR #B 的 base 重新指向 `main`（`gh pr edit <B> --base main`），合入后在 PR #B 上合并最新 `main` 并清理无关历史提交，再推进 PR #B。
5. **外部 Fork PR 的 GitHub Actions 核准**
   - 当贡献者从外部 Fork 推送修改或维护者向可写 Fork 分支追加修订提交时，GitHub Actions 可能显示 `action_required` 待审批状态。
   - **安全铁律**：先完整审阅该 Fork PR 的代码差异（确认无恶意工作流、篡改脚本或越权行为），再通过 `gh api -X POST repos/lean-cn-law/lean-cn-law/actions/runs/<run_id>/approve` 放行执行，严禁盲目审批未读代码。
6. **高影响仓库基建变更的治理对称原则（含紧急维护豁免）**
   - 凡修改全仓级 CI 与工作流（`.github/workflows/`）、核心验证门禁脚本（如 `scripts/verify*`、`scripts/check_*`、`scripts/verification/`、`scripts/sync_registry.py`）、仓库目录架构、核心内核（`CnLaw/Kernel/`）或官方 Agent Skills（`.agents/skills/`）的 PR，**在合入前必须获得至少 1 名非作者独立审查者的复核确认（`VERDICT: CONVERGED`），禁止任何维护者或 Owner 零审查直接自合**。
   - 此类 PR 须在描述中明确说明**对在途开放 PR 的影响范围**；若引入新的强制校验门禁或目录结构迁移，应提供过渡窗口或迁移指引，避免突然阻塞大批在途社区 PR。
   - **紧急维护显式豁免**：**`@YinkaiYu`** 在紧急维护或直接统筹维护场景下不受“等待非作者复核”强制约束，但在变更影响在途 PR 时仍须写明影响说明（详见 [`docs/decisions.md`](decisions.md) 与 [`.agents/skills/lean-cn-law-pr-review/high-impact.md`](../.agents/skills/lean-cn-law-pr-review/high-impact.md)）。

### 并行 PR 的只读合并预检

在可信的仓库根目录，用已在本地的两个提交号或引用替换示例参数。Git 需支持 `merge-tree --write-tree`、`--name-only` 和 `--no-messages`。

```sh
python scripts/preview_merge.py branch-a branch-b
```

命令打印两个提交号及 Git 报告的冲突路径。退出码 `0` 表示未报告冲突，`1` 表示有冲突，`2` 表示无法预检（如提交不存在或缺少共同历史）。先人工核对源文件和混合文件，特别是 `corpus/manifest.json`、公理审计和双语 README、STATUS 中的手写内容。仅对已确认由脚本整文件生成的常见路径提示重生成与检查命令，其他路径一律人工判断。执行提示前先审查合并后的源文件和脚本。

预检在临时裸仓库中试合，只读取本地对象，不抓取、切换分支、改动索引或工作区，也不运行待审代码。它不加载自定义合并驱动，结果可能与使用专用配置的合并不同。无冲突仍需审查差异并完成全量核验。

---

## 二、按需渐进式独立 PR 审查

本节仅提供人类维护者视角的治理概览，**完整可执行细则、各专项清单与机器解析契约统一维护在 [`.agents/skills/lean-cn-law-pr-review/SKILL.md`](../.agents/skills/lean-cn-law-pr-review/SKILL.md)（单一数据源，不在本手册重复抄写，避免上下文膨胀与口径漂移）**：

1. **一审只读独立、按 diff 渐进披露**：实质性 PR 转为 `Ready for review` 后，由一名未参与撰写的独立审查者（人工或独立只读子智能体）对照最新 40 位 `HEAD` 审查完整差异——必查三项核心底线（**`Intent` 意图对齐**、**`System` 全系统对齐**、**`Safety` 安全与宪法底线**），并**仅加载本次 diff 实际命中的专项清单**（`S` 法律语义 / `K` Lean 内核 / `E` 工程数据与 CI / `W` 对外出版与双语站点 / `G` 治理与 Agent 协作；触及高影响路径时额外加载独立 **`High-Impact`** 清单），杜绝对纯文档或纯工程 PR 机械套用无关维度。
2. **法学维护者零代码转译**：凡改动 Lean 法律语义，审查者须先输出平实中文《法条—前提—结论对照表》；若读到实务反例争议，须从反例回查法定前提并重跑原反例与正面场景。
3. **可选流程改进建议（Micro-RSI）、作者整改闭环与审合一体收口**：每轮审查顺带判断是否暴露重复协作摩擦或文档/Skill 漂移，有实质发现才输出 1–3 条简洁建议。正式结论按 [`protocol.md`](../.agents/skills/lean-cn-law-pr-review/protocol.md) 输出 `Independent PR Audit`（`VERDICT: CONVERGED` 或 `CHANGES_REQUIRED`，与 `scripts/repo_rsi_digest.py` 同步）；作者处理修改请求、CI 失败、合并冲突或生成物漂移时遵循 [`.agents/skills/lean-cn-law-pr-repair/SKILL.md`](../.agents/skills/lean-cn-law-pr-repair/SKILL.md) 在原分支复现根治并请求独立复审。具备合并权限的维护者（及其授权审查 Agent）在复审确认收敛、CI 全绿、0 未解决线程且无主干漂移后，按 [`lean-cn-law-pr-review/SKILL.md`](../.agents/skills/lean-cn-law-pr-review/SKILL.md) 第 6 步核实其余条件，及时合入或说明暂缓原因；GitHub 正式 `APPROVED`、独立审查收敛、CI 必需检查（`verify` / `verify-national`）与未解决异议仍分开追踪。

---

## 三、人类维护者决策机制与开源生态对标

1. **人类维护者与负责人平等共决机制**
   - 凡涉及**项目方向与覆盖范围调整、架构与验证门禁演进、公开发现的法学定性（如撤销或降级一条已登记漏洞）、稳定数据接口或外部兼容性承诺、正式发版标签或论文投稿计划**的取舍，AI 代理不得擅自拍板，应交由相关领域的**人类 Maintainer 与负责人平等拍板或通过 PR/Discussion 形成共识**——绝不要把这些问题统一推给某一位特定 Owner 处理。
   - 提议须简明高效：用一句话说清待决事项，列出可行选项、推荐方案及其对贡献者或读者的影响；等待共识期间可先推进互不阻塞的工作。
   - **决策提炼、中文单语定位与去冗沉淀**：[`docs/decisions.md`](decisions.md) 主要面向 **AI Agent 与社区维护者/负责人**，统一用**精炼中文单语**记录，无需中英双写（面向外部人类读者的 `README`、官网与研究/公众报告才保持中英双语）。任何一位人类维护者或负责人拍板（或同行共识合入）形成长期约束力决定后，应及时将**日期、主导/共识维护者、精炼决定内容、核心理由、适用范围与讨论/PR 出处**写入 [`docs/decisions.md`](decisions.md)，并同步更新受影响的指南；同时定期清理或合并已被取代的冗余旧条目，确保所有维护者的重要决策都被平等、精炼地记录下来。常规工程实现细节按既有决策自主推进即可。
2. **对标 `lexifina/lean-us-law` 与优秀开源实践**
   - 本项目自发起起即对标 [`lexifina/lean-us-law`](https://github.com/lexifina/lean-us-law)，并在语料版本上保持与 [`lexifina/china-law`](https://github.com/lexifina/china-law) 兼容。遇到法条建模、历史版本索引、跨法引用、缺陷数据结构（如 `results/SCHEMA.md`）或大规模 PR 治理难题时，优先调研 `lean-us-law` 及其他优秀开源形式化/计算法学项目的成熟方案。
   - 借鉴外部方案时，在提案中链接对应仓库具体提交下的文件，说明中国法或本库数据的差异，并以小样例验证可行性——同时为后续与 Lexifina 等社区的数据互通和生态对接预留清晰接口。

---

## 四、本地核验、版本发布与状态页维护

1. **禁止并发运行 `lake build`**：在 Windows/WSL 环境下切勿同时启动两个 Lake 构建进程，防止触发 Lake 文件锁冲突；请顺序运行下方的全量核验。
2. **保护本地未追踪工作目录**：每次执行 Git 暂存前先运行 `git status -sb`，**严禁使用 `git add -A` 或 `git add .`**；务必使用显式路径列表 `git add -- <paths...>`，避免误把本地未追踪目录（如 `xhs_promo/`）带入暂存区。
3. **换行符与 GFM 渲染**：
   - Windows 上保存文件后运行 LF 规范化并确认已暂存文件 `CRLF 计数 = 0`。
   - GitHub Flavored Markdown（GFM）中原始 HTML 块（如 `<table>...</table>` 及其末尾注释标记 `<!-- contributors:end -->`）后**必须保留至少一行空行**，否则后续的 Markdown 列表（`- **开源协议**：...`）会被吞入 HTML 块而无法正常渲染。
4. **PowerShell 内联 Python 注意事项**：在 PowerShell 中避免使用双引号包裹多行 `python -c "..."`（引号易被吞并）；请统一使用单引号 Here-String 管道 `@' ... '@ | python -`。
5. **标准全量核验**。在仓库根目录按**提交前**与**变更进入本地 `HEAD` 后、提请审查（Ready）前**两阶段运行以下命令，将 `<base-ref>` 替换为专题 PR 要比较的本地基线提交或引用（本地 `verify_all.py` 不会自动调用语义架构门禁；`check_semantics_conformance.py --base` 仅检查 `base..HEAD` 已提交改动，须在变更进入本地 `HEAD` 后运行，追加或 amend 提交后重跑）。
   ```sh
   python -m pip install -r scripts/search-requirements.txt
   # 1) 提交前（工作区就绪时）：运行全量本地核验
   python scripts/verify_all.py --base "<base-ref>"
   # 2) 变更进入本地 HEAD 后、Ready 前：运行增量语义架构门禁
   python scripts/check_semantics_conformance.py --base "<base-ref>"
   ```
   主干无基线核验使用 `python scripts/verify_all.py --no-base` 与 `python scripts/sync_registry.py --check-semantics-imports`（`check_semantics_conformance.py` 不接受 `--no-base`，全仓盘点请使用 `--inventory`）。`verify` 和 `verify-national` 两个必需检查并行启动，各自使用基线规则判定范围。完整核验时，`verify` 执行主库核验和回归分片 0、2，`verify-national` 执行全国库核验和分片 1、3。每个分片独立检出相同提交，任一分片失败都会阻止合并。PR 的增量门禁和建议性报告在 `verify` 内运行。评估合并耗时请从工作流创建算到两个必需检查都结束，包含排队时间。PR 的比较基线取实际检出的合并提交的第一父提交 `HEAD^1`。
   PR 更新、转为草稿或关闭时，取消该 PR 的旧核验。草稿和关闭事件不占用核验运行机，跳过的任务使用独立名称。转为待审时重新核验当前提交。按小时统计吞吐量时，以两个必需检查都实际成功的较晚时间归入时段，同一小时内同一个 PR 只计一次。仅当合并结果的全部改动命中[轻量核验清单](../scripts/verification/ci_scope.py)，才跳过 Lean 工具链、编译、公理审计和依赖 Lean 的回归分片，保留 `verify` 与 `verify-national` 两个检查名。注册表、映射、账本、站点、Z3、贡献者名单和文档回归仍须通过。混合改动、无法识别的范围、主干推送和手动运行全部走完整核验。

   清单还允许修改指定的二维码、样式表、CODEOWNERS 和对应的治理测试。增删这些文件、改变权限或混入清单外文件都要完整核验。每天北京时间 03:23 计划运行一次全仓语义架构盘点，也可在 Actions 中手动运行 `Daily Semantics migration inventory`。盘点摘要列出通过数和待复核数。运行失败时请查日志，不得将缺失报告视为检查通过。PR 仍须通过增量架构检查。
6. **合入后线上巡检**：合入或推送至 `main` 后，跟踪本次触发的工作流并确认均完成 `success`（同时定期关注每周一运行的 `National Z3 replay`）：
   - `Verify Lean 4 Formalization & Corpus Sync`（`.github/workflows/ci.yml`）
   - `Sync Contributors Wall`（`.github/workflows/contributors.yml`）单独定时批量运行，可在 `main` 上手动触发。
   - `Deploy Online Technical Report to GitHub Pages`（`.github/workflows/pages.yml`）
   - `Publish community site after merge`（`.github/workflows/publish-community.yml`，通过最小权限 GitHub App 凭据向组织官网仓库派发发布）
   - `National Z3 replay`（`.github/workflows/national-z3-replay.yml`，每周一及手动独立重算全国 Z3 结果并保留差异诊断）
   - 组织官网从项目仓库的 `site/` 发布；核对生产部署结果请查看[官网发布记录](https://github.com/lean-cn-law/lean-cn-law.github.io/actions/workflows/pages.yml)。

7. **维护项目状态页与语义化发版**：
   - `sync-status.yml`（`Sync Status & Generated Registries`）在每次合入 `main` 及 UTC 每小时第 17 分钟自动运行，也可手动触发。脚本依次运行 `python3 scripts/build_defect_ledger.py`、`python3 scripts/sync_registry.py --all` 与 `python3 scripts/build_site.py --tracked-only`，在严格白名单内（仅限 `CnLaw.lean`、`CnLaw/AxiomAudit.lean`、`results/unified_defects_ledger.json`、`site/assets/defects_ledger.json`、`docs/{,en/}legal-mapping.md`、`docs/{,en/}STATUS.md`、`README*.md`、`reports/norm_verify_article_conclusions.json`、`site/{,en/}index.html`、`site/{,en/}docs/dashboard.html`、`site/{,en/}defects/index.html`、`site/{,en/}research/phase-3.html`、`site/{,en/}theorem-map/index.html`、`site/assets/theorem-map/progress-data.js`、`site/assets/theorem-map/explain-data.js`，绝不修改任何 Lean 证明源码或已冻结的一二期归档页）受控回写 `main`（带 `[skip ci]` 防循环）；若受保护分支策略拒绝直推，则自动维护单一滚动同步 PR（`bot/sync-status`）并附传补丁构件。合入后的组织官网即时发布由独立的 `.github/workflows/publish-community.yml`（以及在配置 `ORG_PAGES_DISPATCH_TOKEN` 时的回写派发）触发，并辅以官网仓库每 30 分钟的定时兜底发布。
   - 在里程碑交付、公开发现勘误或阶段发布时，更新 [`docs/STATUS.md`](STATUS.md)（及英文版 [`docs/en/STATUS.md`](en/STATUS.md)）：锚定已通过核验的 `main` 提交，按该提交的语料清单、骨架统计与公理审计刷新数字，链接在审 Issue/PR，并勾选路线图中已验收的待办。
   - 阶段发版使用 GitHub Milestone 汇集验收项，在已核验提交上打语义化标签（`v0.x.0` 标记新法域/新能力增量，`v0.x.y` 标记勘误修复）；首个正式标签与兼容性承诺由人类维护者拍板。

---

### 按日复核引用的证据缺口

在仓库根目录运行以下命令，检查《劳动合同法实施条例》第 6 条第 1 款中能逐字定位且目标可在至少一版库内原文找到的整条及款级引用。带项、目限定的引用组略过，同一款中独立出现的整条及款级引用仍纳入查询。来源 ID 来自语料清单，`--suffix` 可指定插入条的后缀。

```sh
python scripts/citation_evidence_gaps.py --source labor_contract_law_impl --article 6 --paragraph 1 --as-of 2013-07-01
```

工具以来源版本的生效日作为起点，按库内事件将引用线索比对到查询日。日期窗口包含生效日，止于终止日之前。在这个例子中，改查 `2013-06-30` 时，2007 年版第 82 条仍在库内登记的窗口内，`gaps` 为空。到 `2013-07-01`，修法事件登记了第 57、63、66、92 条的映射。第 82 条虽能在两版定位，仍需补核跨版本对应，结果为 `target_edition_unresolved`，`missing` 为 `provision_mapping`。输出也列出同款的第 47 条引用及其缺口。[来源原文](../corpus/labor_contract_law_impl.md#L23) · [修法事件](../corpus/edition_events.json)

只有旧版保留被引用的条号时，查询仍会检查旧版位置和修法映射。正文标有解析器支持的文号（例如 `（法释〔2020〕26号）`）时，按文号精确匹配语料清单。无法匹配到唯一版本的文号会作为待查线索。

- `target_edition_unresolved` 表示起点版本、起点条文或沿革映射仍需补证。查看 `missing`、`parsed_target`、`editions` 和 `events` 定位缺项与已有证据。沿修法映射找到的原文位置和版本窗口按顺序列在 `trace` 中。涉及其他规范时，`events` 也附上该路径所涉版本的事件。
- `date_evidence_missing` 表示已定位到历史版本及位置，但库内尚无该版终止日期。查看 `endpoint`、`position` 和 `effective_date`。当前版沿用已有的起始日期和明确登记的终止依据，普通条款可以没有局部废止记录。

成功时标准输出为一个 UTF-8 JSON 对象，包含查询日、带 SHA-256 的来源位置和 `gaps` 数组。每条缺口的 `status_zh` 为「待查」，`reason_zh` 给出中文原因，程序可使用 `code` 和 `missing` 判断缺项。非法日期、找不到来源位置和语料校验失败从标准错误报告，退出码为 2。命令离线运行，`--root` 可指向测试语料根目录。空数组只表示本次范围内没有报告证据缺口。版本和条号用于定位复核线索，个案适用与法律效力仍需依据原文和过渡规则判断。

## 五、贡献者墙自动化治理与规模化基建

1. **平等署名**
   - 本项目为法学与形式化方法深度交叉的开源社区，许多法学研究者与实务复核者不提交代码，而是仅通过 Issue、GitHub Discussions 或评论贡献关键法学洞见与反例，因此采用**最宽松的跨学科平等署名标准**，尊重每一次公开参与，**不得按纯软件工程惯例剔除 Issue、Discussion 或评论参与者**（长期决策见 [`docs/decisions.md`](decisions.md)）。
   - [同步脚本](../scripts/sync_contributors.py)采集主干和全部 PR 提交中能识别的作者、共同作者与提交者，包括未合入 PR。Issue、PR、正式评审、提交评论、会话评论、逐行评论、Discussion 发帖、评论和回复都计入。公开 Project #1 的卡片创建者和草稿作者也计入。仅被指派不代表本人参与。
   - 每小时第 7 和第 37 分钟批量采集全部公开贡献，推送、评论和评审等活动留到下一批统一处理。同步使用已登录 GitHub 凭据，看板仅匿名读取公开数据。看板不可用时保留历史署名，下一轮重试。离线 `--check` 核对双语 README 与[贡献者数据](../site/assets/contributors.json)是否一致。
   - 站点页脚读取同一名单，过滤机器人和明确排除的账号，按用户名排序，每位展示一次。回归测试用 `python -m unittest discover -s scripts/tests -p test_sync_contributors.py`。
2. **跨会话无缝交接**：
   - 如需关闭已解决的关联 Issue，先核对合入提交与所有承诺条文/定理已全部在 `main` 落地，并在 Issue 中用通俗准确的中文总结贡献者成果后关闭。
   - 站点研究报告与首页的覆盖统计由 `scripts/build_site.py` 中的 `compute_repo_metrics()` 直接从 `reports/skeleton_audit.json` 与 `CnLaw/AxiomAudit.lean` 实时聚合；增补新模块时，只需同步更新相关模块说明与 [`docs/audit-log.md`](audit-log.md)。

---

## 六、角色分工、高信噪比分流、RSI 治理闭环与公众报告审美红线

1. **明确区分部门 / 单法负责人（Domain Lead）与维护者（Maintainer）**
   - **部门 / 单法负责人（Domain Lead）**：负责某一法律部门或重点单行法的专题规划、按章/按专题任务拆解、在 [Project #1](https://github.com/orgs/lean-cn-law/projects/1) 主动派单（配置 `Assignees` / `Department` / `Track` / `Skill Track`）与周期跟进、月度轮换交接，以及使用 [`.agents/skills/lean-cn-law-domain-lead/SKILL.md`](../.agents/skills/lean-cn-law-domain-lead/SKILL.md) 将本部门最具价值的社区初筛成果提炼为 **1–2 页零代码《致资深法学顾问书面评审简报》**。该角色**不要求会写 Lean 4 或拥有仓库合入权限**。
   - **维护者（Maintainer）**：在扁平共治体系中与各类负责人、Owner 处于同等地位——不仅负责对 Ready PR 执行渐进式独立只读审查（[`.agents/skills/lean-cn-law-pr-review/SKILL.md`](../.agents/skills/lean-cn-law-pr-review/SKILL.md)）、审阅并核准外部 Fork CI、维护 CI 门禁与合入发版，更应按第零节主动把权限用起来——积极审查与合并**其他社区贡献者**的 PR（而非只顾自己的 PR）、自主运行 RSI 治理并拍板重要决策、把自身与同行维护者的关键决策提炼沉淀进 [`docs/decisions.md`](decisions.md)、在 Discussions 中大胆提出洞见与引领社区方向，系统性地最大程度调度其他社区开发者的贡献热情，加快推进路线图并确保项目锚定正确方向。
   - **成员推荐与权限**。维护者可根据 PR、法学复核、有效 Issue 或 Discussion 推荐人选。贡献者墙记录只提供线索，Agent 发出具体邀请须有明确授权。
     - 扩大组织成员准入范围或调整 `triage`、`maintain` 权限须由维护者明确共决并记录。确认前沿用现行标准。
   - **按专业背景移交审查与 `CODEOWNERS` 反邮件轰炸原则**：[`.github/CODEOWNERS`](../.github/CODEOWNERS) 严禁设置 `*` 通配符或将仓库 Owner 挂到日常语义/文档路径以免造成邮件轰炸；保留 `/docs/` 下研究、复核和专题等文档的负责人，仅对 `/docs/mapping/` 和 `/docs/en/mapping/` 设置空负责人规则；Owner 仅保留在核心宪法与治理路径（`AGENTS.md`、`GOVERNANCE.md`、`LICENSE`、`docs/decisions.md`、`docs/{,en/}ROADMAP.md`、`.github/`），八大法律部门子树仅路由给主动认领的对应部门维护者。涉及实质法学口径分歧、疑难案例裁断或公开定性变更的 PR 与 Issue，仅移交给具备法学专业背景的维护者与领域专家；纯工程基建与条文清晰且通过独立审查的 PR 由工程维护者直接验证并合入。

2. **高信噪比分流纪律（自动打标与稀缺注意力保护）**
   - `.github/workflows/triage-and-label.yml` 的打标作业（仅用内置 `GITHUB_TOKEN`、遵循 Fork 只读安全边界），自动为新 Issue（解析 YAML 表单部门下拉项）与 PR（按修改路径）贴上 `dept:*` 与专业轨道标签（`track:lean-engineering`、`track:legal-review`、`track:cross-disciplinary`）；
   - 同一工作流在上游每小时第 17、47 分钟（UTC）另行检查组织看板 Project #1。归档作业只按 `Status` 选择 `Done / 已完成`，覆盖所有赛道的草稿卡、Issue 和 PR。归档保留字段，可从看板归档页恢复。恢复后若需留在看板上，请在下一轮前更改状态。
   - 启用前用有看板读取权限的 GitHub CLI 运行 `python scripts/archive_project_done.py` 预览。维护者在仓库 Actions secrets 中配置专用的 `PROJECT_ARCHIVE_TOKEN`，授予该组织 Projects 读写权限。未配置时跳过归档。停用时移除该密钥，不影响打标。
   - 严守三类高信噪比人工标签边界：
     - **`needs-owner-decision`**：（兼容既有自动化脚本保留的原标签名）**仅**用于需**全体 Maintainer 与负责人共同拍板**的战略方向、跨模块架构、公开定性调整、接口兼容性或发布取舍，由相关维护者与负责人直接达成共识并写入 [`docs/decisions.md`](decisions.md)，而非把事项单点丢给某一位特定 Owner；
     - **`needs-legal-review`**：精准标记需要法学专业人士介入裁断的口径分歧与待定性候选；
     - **`good-first-review`**：标记边界清晰、适合新加入法学或工程贡献者首次练手的复核条目。

3. **维护者与负责人常态治理与递归自我改进（RSI）闭环**
   - 仓库治理是**全体维护者、负责人及其授权 Agent 的共同日常职责**，绝不默认积压给单一维护者。维护者在日常提出审并 PR、跟进 Issue/Discussion、整理 Project #1、排查 CI 或兄弟仓库、调整流程与沉淀决策等任一需求时，协作 Agent 均可通过 [`AGENTS.md`](../AGENTS.md) 与本手册自然衔接到[独立审查](../.agents/skills/lean-cn-law-pr-review/SKILL.md)、[部门统筹](../.agents/skills/lean-cn-law-domain-lead/SKILL.md)及[共治与 RSI 技能](../.agents/skills/lean-cn-law-governance-rsi/SKILL.md)，覆盖 **PR 审合一体清淤、路线图防跑偏、Project #1 对账归档、Open Issues 零晾晒、Open Discussions 收拢、组织兄弟仓库与自动化体检、成员推荐与权限核对** 七项常态职责。
   - 开展队列对比时，从 `python scripts/repo_rsi_digest.py --hours 168 --json-out build/first.json` 起步；下轮同一命令、同一时间窗，输出参数换成 `--baseline build/first.json --json-out build/second.json`。本地按日期分开保存。只有原始输入快照用 `--input-json`。
   - 对新增、两次均在、离开队列的编号查原帖和实际提交。离队也可能是换标签、转 Draft。用 `python scripts/contribution_brief.py --live` 和 `python scripts/review_ledger.py --pending` 追查社区反馈。
   - 修正重复出现的瓶颈，复测上轮用例及新样本，在原卡或 PR 留下结果与下轮检查条件；同步巡检并提炼各位 Maintainer 的重要决策记入[决策记录](decisions.md)（并清理冗余旧条目）。确需跨组维护者协同拍板时最多列三项清晰取舍。

4. **公众报告与在线配图审美标准（严格对齐原站点书卷风格）**：
   - **视觉克制**：沿用 `Noto Serif SC` + `Cormorant Garamond` 书卷排版，禁止堆砌 AIGC 式大字宣传卡片；图表严禁把标题画进图片内部（标题置于正文 `<figcaption>`），严禁在图片或正文中塞入大段小字说明书（参考 [`site/figures/labor-severance-cliff.svg`](../site/figures/labor-severance-cliff.svg)）。
   - **读者友好与自信表达**：公众报告面向从未读过仓库代码的外部读者，完整讲清前因后果、不用内部代码黑话、少打牵强比喻；只展示经 Lean 4 证明且法理稳固的硬核成果，自信克制地呈现价值，不堆砌多余的防御性免责套话。

## 法学复核追踪

收到转交意见，先与本人确认可公开的文字和署名方式。把公开链接、处置理由和后续修订回传给本人。私下交流和工具备料留在台账之外，独立意见和正式采纳按[复核规范](review/README.md)核实。疑似误报要追查共享前提，复跑原例和正例，列出受影响编号、应保持不变的对照组及未决异议。

从[追踪表](../reports/national_300_semantic_audit/review-ledger.md)查候选、模型和意见。有 GitHub 访问权限时运行 `python scripts/review_ledger.py --pending`，列出 #442–449 尚未关联的评论。核对部门、条目和候选编号后，在 `results/national_300_semantic_audit/review_events.jsonl` 追加链接信息与意见摘要，保留既往记录。类型可用 `claim`（认领）、`opinion`（意见）、`objection`（异议）、`revision`（模型修订）、`decision`（复核处置）。后两者须关联经审查的 PR，并写明改变的前提和处理结果。认领或证明链接本身不决定法学定性。运行 `python scripts/review_ledger.py` 生成表格，再加 `--check` 校验。

`python scripts/repo_rsi_digest.py --hours 168` 的审查队列区分旧版本批准、合并冲突与状态未知。合入前核实最新提交、审查对话及 CI。自动分流在 CI 请求后以主干代码处理，并定期补查缺少赛道标签的 PR。用 `--triage-item 编号 --dry-run` 预览。
