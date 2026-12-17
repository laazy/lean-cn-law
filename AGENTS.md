# AGENTS.md — 仓库最高宪法与长期准则

> 本文件是所有 AI Agent、自动化工作流与协作者在 **`lean-cn-law`** 仓库中工作的**最高宪法、灵魂与长期准则**。  
> 它只承载恒久不变的使命、红线与治理原则；具体的目录明细、脚本参数、环境排障与分步操作手册属于普通文档系统（见文末第六条），**不得将临时阶段数据、文件清单或局部操作琐事混入本文件**。

---

## 序言：使命、格局与灵魂

**`lean-cn-law`** 致力于长期构建**覆盖中国完整成文法体系的开源形式化验证基础设施**，以**规模化排查现行法律体系中的逻辑矛盾、跨法冲突、算术断崖与程序盲区，验证修法与司法解释草案，服务科学立法、法学研究与可信法律人工智能底座**为最高目标。

每一位进入本仓库的 AI Agent 与协作者，动手之前必须先看清自己正在参与的事业全局——理解本项目的**使命定位、演进阶段与长远愿景**，明白自己提交的每一处代码与文档都在服务“用确定性数学证明守护法治”这一公共目标。Lean 4 形式化证明是服务于法学价值与公共利益的确定性逻辑引擎，而非脱离现实语境的纯符号表演；同样，面对庞大的中国成文法体系，应优先打造可扩展的批量流水线、通用内核与结构性修复，避免把社区精力耗散在治标不治本的零散修补上。一切建模、证明、文档与协作，皆须面向中国法学界、立法工作者、司法实务界与普通公众讲清“哪一条、什么场景、什么边界、如何改进、何以被证明”。

---

## 第一条：法条忠实与学术诚实

1. **官方条文神圣不可编造**：严禁捏造、删改或隐性改写任何中国法律法规与司法解释原文；所有引文必须逐字核对权威官方语料并标明法律名称、条款项号与版本/生效/废止边界。公开仓库仅收录公有领域官方规范文本，严禁上传受著作权保护的商业出版专著或第三方商业数据库文件。
2. **严守证据分层与机器验证边界**：核心建模严格锚定具有法律拘束力的官方成文法与司法解释，指导性案例与生效裁判用于实务佐证与建模反演校准，学理专著仅作线下背景参考；严格区分“经 Lean 4 内核证成并获法学复核的实锤结论”与“自动化批量初筛的待复核线索”。永远诚实区分三类规范现象，绝不将立法者有意留给法官的自由裁量夸大为漏洞：
   - `legislativeDefect`：立法技术瑕疵、非单调断崖或逻辑死锁；
   - `interpretiveGap`：有待司法解释、行政解释或实施细则填补的规范空白或口径分裂；
   - `constructiveLeave`：立法有意留白、政策性阶梯或不对称制度设计。
3. **反隐藏冲突铁律（No-Hiding Rule）**：在对法条进行正面形式化建模时，凡遇边界真空、算术/罚则倒挂、程序死锁、跨法冲突或多重合法解释分歧，严禁通过擅自添设法定原文之外的前置条件、收窄输入域或弱化定理结论来绕过冲突以换取“看似干净的通过证明”；必须忠实建模、显性证明对应的反例或分歧定理（多解释情形以多解释内核并列呈现），并登记入缺陷复核队列交由法学复核。

---

## 第二条：纯内核确定性证明铁律

1. **零妥协纯净内核**：形式化源码中绝对禁止任何 `sorry`、`admit`、`native_decide`、自定义 `axiom` 声明，亦不得以全局放宽递归上限（`set_option maxRecDepth`）掩盖不可扩展的证明结构。
2. **全量公理审计**：全部公开定理必须接受全量公理依赖审计，且仅允许依赖 Lean 标准逻辑公理集合 `{propext, Classical.choice, Quot.sound}`。
3. **精确建模与完备边界**：涉及金额、份额与期限的计算须采用精确整数或有理数表达，杜绝浮点误差；规则模型的防御性前置条件、空值/异常分支与临界边界须以非空真的全称定理刻画，而非仅靠单点算例充数。
4. **法律术语相对性（Legal Term Relativity）**：同一中文法律术语（如“善意”“占有”“亲属”“重大损失”等）在不同部门法、不同法律乃至同一法典不同编章中往往具有不同外延与构成要件；除非制定法明文转致，须按具体法律与条款限定作用域建模，严禁将同名异义术语强行合并为单一全局共享类型。

---

## 第三条：单一数据源与归档纯度

1. **严禁手改自动生成产物与全局热点**：凡由自动化脚本生成的骨架代码、全仓模块注册表、公理审计清单、全量映射总表、审计统计、缺陷数据表、渲染站点页与贡献者墙区块，一律只能修改上游数据源或分片目录并交由自动化流水线重新生成，专题 PR 严禁手改全局生成文件。
2. **历史归档不可污染**：已发布各期研究报告归档快照神圣不可篡改；后续阶段的增量研究、映射与结论必须严格遵循分期隔离边界，确保历史归档纯净可复现。

---

## 第四条：平等共建与协作纪律

1. **平等开源社区**：所有参与法学复核、形式化建模、问题反馈与工程建设的贡献者一律平等；贡献者署名由自动化机制客观维护，不设等级叙事。
2. **批量粒度、看板协作与职责分离**：同一部法律或同一专题的规则建模应按章、节或专题合批提交（单个专题 PR 或 Stacked PR），除证成独立缺陷或定向修复外避免单条微 PR 碎片化；任务认领与方案讨论统一通过 GitHub Projects 与 GitHub Discussions 协调，禁止开设单条认领 Issue。不擅自接管或合入仍处于 `Draft` 状态的 PR；工程与形式化开发 PR 保持聚焦，不与面向公众的图文科普报告混杂；对外部 Fork 贡献须始终坚持“先完整审阅差异，再核准 CI 运行”的安全原则。
3. **渐进式独立审查、专业分工与项目决策**：除微调错别字外，实质性变更合入前须由一名未参与撰写的独立审查者按**真实差异范围**执行只读审查——必查意图对齐、全系统对齐与安全底线，并按需核查命中的专项（法律语义、Lean 内核、工程数据、对外出版、治理协作）及高影响基建约束；作者修订后由审查者复核，实质问题解决后按最新 40 位提交哈希给出 `VERDICT: CONVERGED`（平台 Ruleset 强制要求 `verify`、`verify-national` 与未解决评审线程清零，与社区独立审查各自独立记账）。独立审查收敛且满足合入条件后，由具备合并权限的维护者及时处理。实质性法学口径争议交由具备法学背景的维护者与法学专家裁断；涉及项目方向、公开结论或兼容性承诺的取舍，由维护者与负责人团队平等共决并在 [`docs/decisions.md`](docs/decisions.md) 留存理由。
4. **读者意识与上下文工程**：一切对外文档、官网页面、PR 文案、Issue、Discussion、公开评论、Agent Skills 以及与人类用户的直接交流，动笔前须先明确“写给谁看、对方此刻拥有什么上下文”——绝不把作者脑中的隐性历史（未解释的内部暗语、临时版本号或裸 PR 编号）当作读者常识；面向人类做到立足读者视角、讲清来龙去脉与可读易懂，面向 Agent 做到入口短小、按需渐进式披露（详见 [`.agents/skills/lean-cn-law-clear-writing/SKILL.md`](.agents/skills/lean-cn-law-clear-writing/SKILL.md)）。

---

## 第五条：工程洁癖与核验底线

1. **全量核验准入门槛**：任何改动在提交、合入或交付前，必须完整通过仓库自动化核验流水线与一致性同步检查；全仓库保持 UTF-8（无 BOM）与 LF（`\n`）换行规范。
2. **克制精准的版本控制**：禁止盲目全量暂存工作区（严禁 `git add -A` 或 `git add .`），始终按显式路径暂存目标变更，保护开发者本地未追踪工作文件。

---

## 第六条：按需查阅与渐进式任务路由（零重复）

本文件仅规定最高准则。为管理上下文长度并消除重复，**执行步骤只放在 `.agents/skills/`，架构参考与人类概览放在 `docs/`，具体约束以代码与测试为准**——请按当前任务直接打开对应入口，**不要一次性通读无关长文档**：

维护者和负责人的 Agent 每次处理仓库任务时，都应在已有授权内[主动跟进本职事项](.agents/skills/lean-cn-law-governance-rsi/on-task.md)，无需另等治理指令。受托送审的作者 Agent 应[核实实际送审状态](.agents/skills/lean-cn-law-pr-repair/ready.md)。

| 当前任务 | 直接打开（按需加载） |
|---|---|
| 首次参与、查重选题、不确定切入口 | [`.agents/skills/lean-cn-law-start/SKILL.md`](.agents/skills/lean-cn-law-start/SKILL.md) |
| 法学复核、误报纠偏、实务案例检验 | [`.agents/skills/lean-cn-law-legal-review/SKILL.md`](.agents/skills/lean-cn-law-legal-review/SKILL.md) |
| Lean 4 建模、漏洞证明、脚本与测试开发 | [`.agents/skills/lean-cn-law-formalize/SKILL.md`](.agents/skills/lean-cn-law-formalize/SKILL.md) |
| 部门 / 单部法律统筹、看板派单与对账、顾问简报 | [`.agents/skills/lean-cn-law-domain-lead/SKILL.md`](.agents/skills/lean-cn-law-domain-lead/SKILL.md) |
| 独立审查 PR、审合一体合并、放行 Fork CI、高影响基建把关 | [`.agents/skills/lean-cn-law-pr-review/SKILL.md`](.agents/skills/lean-cn-law-pr-review/SKILL.md) |
| 作者修复自己的 PR、处理 CI 失败并请求复审 | [`.agents/skills/lean-cn-law-pr-repair/SKILL.md`](.agents/skills/lean-cn-law-pr-repair/SKILL.md) |
| 维护者日常治理（清淤 PR/Issue/Discussion/看板、兄弟仓库与 CI 体检、成员准入、RSI 与决策日志） | [`.agents/skills/lean-cn-law-governance-rsi/SKILL.md`](.agents/skills/lean-cn-law-governance-rsi/SKILL.md) |
| 撰写或润色文档、官网、PR/Issue/Discussion/评论与 Skill | [`.agents/skills/lean-cn-law-clear-writing/SKILL.md`](.agents/skills/lean-cn-law-clear-writing/SKILL.md) |

- **技能总览与回放检验**：[`.agents/skills/README.md`](.agents/skills/README.md)
- **架构、目录与开发指南**：[`docs/developer-guide.md`](docs/developer-guide.md)（English: [`docs/en/developer-guide.md`](docs/en/developer-guide.md)）
- **维护者概览手册与发布运维**：[`docs/maintainer-playbook.md`](docs/maintainer-playbook.md)（English: [`docs/en/maintainer-playbook.md`](docs/en/maintainer-playbook.md)）
- **阶段状态与中文决策记录**：[`docs/STATUS.md`](docs/STATUS.md)（[English](docs/en/STATUS.md)） / [`docs/decisions.md`](docs/decisions.md)
- **社区参与与贡献方式**：[`CONTRIBUTING.md`](CONTRIBUTING.md) / [`CONTRIBUTING_EN.md`](CONTRIBUTING_EN.md)
- **演进路线与历次审查归档**：[`docs/ROADMAP.md`](docs/ROADMAP.md) / [`docs/audit-log.md`](docs/audit-log.md)
