# 项目状态与文档分工

**当前阶段**：第三阶段（自动化批量编译与全网体检进行中，第二阶段已完成） · [第二阶段里程碑](https://github.com/lean-cn-law/lean-cn-law/milestone/1) · [文档总导航](README.md) · [English](en/STATUS.md)

> 本页「主干核验快照」由 `python scripts/sync_registry.py --sync-status` 自动计算生成，请勿手工修改数字。

---

## 一、主干核验快照

<!-- status:start -->
| 指标 | 数值 | 数据源 |
|---|---:|---|
| 现行语料条目（民法典分编、单条节录分列）/ 另存历史版本 | **135 份（对应 109 部法律法规：含 16 部全国性法律、36 件司法解释、18 部行政法规、39 件部门规章与地方细则）/ 2 个历史版本** | [语料清单](../corpus/manifest.json) |
| 现行编号条文 / 款 / 项 | **5,158 条 + 10 处无条号正文节点 / 7,800 款 / 2,840 项** | [结构核验](../reports/skeleton_audit.json) |
| 库内已解析条号互引 / 历史定位 / 库外 | **1,295 / 1 / 1**（0 编号错误、0 括号失衡、0 未解析体内互引） | [引用证明](../CnLaw/Generated/SkeletonProofs.lean) |
| 核心精证库 Lean 源文件 / 公开定理（`CnLaw`，零 `sorry` / 零自定义公理） | **1679 个 / 23,218 条** | [公理审计](../CnLaw/AxiomAudit.lean) |
| 深度精证登记发现与法学定性 | **22 项（16 项沿用定性、6 项待复核；沿用定性中含 4 项立法技术瑕疵）** | [现行分类统计](../results/summary.json) |
| 300 部全国性法律静态体检（零大模型） | **300/300 部现行法 · 23,257 条 · 137 处高信号发现（24 项 Lean 证成）** | [全网静态体检报告](../reports/national_310_static_audit.md) |
| 300 部全国性法律双模型语义对照排查与复筛 | **300 部 / 854 单元 · 复筛留存 393 项（高优先 148 项，已筛除 799 项）· 首批 Lean 新证成 10 项** | [全量语义对照排查总览](../reports/national_300_semantic_audit/README.md) |
| 300 部全国性法律条文结构骨架（`CnLawNational.S`） | **300/300 部 · 23,258 条/正文单元 · 37,894 款 · 376 个文件 · 1,235 条定理** | [结构骨架索引](../CnLawNational/S/Index.lean) |
| 300 部全国性法律逐条原文规范库（`CnLawNational.N`） | **300/300 部 · 23,256/23,257 条（100.00%）· 48,546 条原文校验规范 · 543 个文件 · 922 条定理（另导出 6,937 条数值/罚则、2,079 组张力候选）** | [逐条规范覆盖报告](../reports/national_300_norm_coverage.md) |
| 300 部全国性法律数值与边界自动求解（Z3 / `NationalZ3Discoveries`） | **300 部 / 6,937 条数值规则 · 36 项高置信数值/边界问题（基准召回 5/5，求解器独家 6 项）· 22 条款（10 大专题 / 38 条定理）Lean 4 纯内核新证成** | [全网数值边界求解报告](../reports/national_300_z3_audit.md) |
| 国务院行政法规文本与引用核查基线 | **584 部现行行政法规 · 22,155 条 · 534 处高信号线索（58 项确定性证成）** | [行政法规核查统计](../results/admin_regs/summary.json) |
| 国务院行政法规数值与边界求解（Z3 / `AdminRegsZ3Discoveries`） | **584 部现行行政法规 · 22,155 条 · 95 项高置信数值/边界问题（横跨 50 部法规 · 62 条 Lean 4 定理全证成）** | [行政法规数值求解报告](../reports/admin_regs_z3_audit.md) |
| 两高司法解释文本与引用核查（`JudicialInterpAudit`） | **727 件目录 / 576 件现行有效（9,016 条 · 4,310 处引用）· 80 处高信号线索（71 项 Lean 证成 + 9 项旧称检出）** | [司法解释核查报告](../reports/ji_static_audit.md) |
| 跨来源去重后的疑似问题复核总清单 | **去重总计 737 项：已人工复核确认 16 项 · 机器筛出待人工复核 721 项（其中 511 项已附 Lean 4 证明，专题建模新暴露 21 项）** | [复核总清单 JSON](../results/unified_defects_ledger.json) |
<!-- status:end -->

## 二、近期交付

| 工作方向 | 已核验成果 |
|---|---|
| 法学复核与多解释内核 | 同时死亡推定模型比较双方有无其他继承人，三人情形另列两种解释；32 件配套司法文本已与全库登记逐项对照；回应 [#160](https://github.com/lean-cn-law/lean-cn-law/issues/160) 与 [#169](https://github.com/lean-cn-law/lean-cn-law/issues/169)，新增通用多解释内核 `CnLaw/Kernel/Interpretation.lean`，对照国市监注发〔2026〕5号（2026-05-01 施行）修正公司法失权减资表决模型并将 `98879a7ec5f6` 移入待复核。[模型修订](https://github.com/lean-cn-law/lean-cn-law/pull/25) · [司法解释复核清单](interpretation-crosscheck.md) · [现行勘误](https://github.com/lean-cn-law/lean-cn-law/pull/49) · [项目决策](decisions.md) |
| 破产与公司 | 公司法核验六类股份回购、存量出资期限及多类别减资表决。破产法第 87 条的六项强批条件已连到同一现金重整草案，另核反对者的个别清算利益、职工债权分层和撤销期间起点。2026 年二审稿另有四组对照。[商事专题](commercial-rules.md) · [二审稿对照](amendment-proposals.md) |
| 民法典 | 七编及附则第 1–1260 条连续入库，条号引用可跨编定位，正文的编号编章节引用可查到具体条文区间。代表性证明包括宣告死亡与继承开始、担保顺位、合同清偿、肖像许可、协议离婚期间、数人侵权及诉讼时效与撤销权。[法条映射](legal-mapping.md) · [编章节引用](../reports/civil_structure_refs.json) |
| 刑法总则 | 核验刑责年龄、从旧兼从轻、追诉时效的起算与中断、不受追诉期限限制的条件、同种与异种刑并罚，以及减刑、假释专题。[刑法总则专题](https://github.com/lean-cn-law/lean-cn-law/pull/71) |
| 边界搜索与跨条文例外 | Z3 搜索表决门槛和奖金税后倒挂的候选，Lean 复核具体输入。第三阶段首组用例复现劳动合同保护性续延、受控误译及一期继承模型的双向先死，并验证修订模型排除了后者。[开发指南](developer-guide.md) · [两组冲突检验](rule-pairs.md) |
| 税务与备案 | 个税法两张税率附表已收录，可逐档核对综合所得模型。受益所有人信息管理办法第 3 条已核验全部免报条件，包括资本恰为 1,000 万元与高出 1 分的边界。[税率表](https://github.com/lean-cn-law/lean-cn-law/pull/43) · [承诺免报](https://github.com/lean-cn-law/lean-cn-law/pull/46) |
| 全国 300 部法律全量编译与数值边界自动求解 | 完成全国 300 部现行法律 100.00% 逐条原文规范（`Norm` IR）编译（23,256/23,257 非空条文、48,546 条原文校验规范、6,937 条数值/罚则规则）及 Z3 数值与边界全网自动求解（基准召回 5/5，检出 36 项高置信问题，其中 22 处条款 / 10 大专题 / 38 条定理在 `CnLaw/Findings/NationalZ3Discoveries.lean` 中完成纯内核 Lean 4 证成，含 6 项常规大语言模型排查未检出的求解器独家线索）；同步落地国务院行政法规全量目录锁文件底座。[逐条规范覆盖报告](../reports/national_300_norm_coverage.md) · [数值求解报告](../reports/national_300_z3_audit.md) · [法条映射](legal-mapping.md) |
| 版本与立法权限 | 劳动合同法两版正文可按生效日和条文位置核对。2023 年修正的《立法法》已逐条核对 120 条。可按条查阅法源、规则和需要有权机关认定的事实。[逐条核验表](legislation-law.md)。[版本沿革](https://github.com/lean-cn-law/lean-cn-law/pull/54) · [立法法核验](https://github.com/lean-cn-law/lean-cn-law/pull/57) |

可认领工作见[四阶段路线图](ROADMAP.md)，任务认领统一在 [GitHub Projects 看板](https://github.com/orgs/lean-cn-law/projects/1)，方案探讨见 [GitHub Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions)，最新进展见 [Issues](https://github.com/lean-cn-law/lean-cn-law/issues)、[Pull Requests](https://github.com/lean-cn-law/lean-cn-law/pulls)、[在线详细进度仪表盘](https://lean-cn-law.com/docs/dashboard.html) 与 [《疑似漏洞复核中心》](https://lean-cn-law.com/defects/index.html)。**第三阶段优先招募认领**：① **去重复核清单分部门法学复核（[在线复核中心](https://lean-cn-law.com/defects/index.html) · [`reports/national_300_semantic_audit/`](../reports/national_300_semantic_audit/README.md) · [`reports/expert_review_packets/`](../reports/expert_review_packets/)，含已全部完成纯内核 Lean 证明的 36/36 数值求解线索与 148/148 高优先语义线索）**；② **两高司法解释深度形式化与指导性案例/裁判文书反演校准（[`scripts/judgments/`](../scripts/judgments/)）**；③ **国务院行政法规（已完成 584 部文本与引用核查基线 [`results/admin_regs/summary.json`](../results/admin_regs/summary.json)）、高频部门规章与跨省市地方性法规专题对照**。

第三阶段财税专题：[税款追征期限与十万元边界](topics/economic/tax-recovery.md)。

## 三、仓库文档体系分工

为避免长期规范与阶段性数字混杂，仓库文档按职责严格分层：

| 文档 | 定位与更新频率 |
|---|---|
| [`AGENTS.md`](../AGENTS.md) | **最高宪法与红线**（长期稳定，不写临时数字） |
| [`README.md`](../README.md) / [`README_EN.md`](../README_EN.md) | **公众门户、核心示范与 Q&A**（面向所有读者） |
| [`CONTRIBUTING.md`](../CONTRIBUTING.md) / [`docs/developer-guide.md`](developer-guide.md) / [`docs/maintainer-playbook.md`](maintainer-playbook.md) | **长期操作手册**（贡献流程、架构开发、审查与发版） |
| [`docs/ROADMAP.md`](ROADMAP.md) | **四阶段愿景与可认领任务清单**（随里程碑推进勾选） |
| [`docs/STATUS.md`](STATUS.md)（本页） | **阶段状态快照**（在里程碑交付、勘误或发版时刷新） |
| [`docs/decisions.md`](decisions.md) | **人类维护者决策记录**（沉淀架构、定性与兼容性取舍） |
| `site/research/phase-1.html` / [`docs/audit-log.md`](audit-log.md) | **已归档研究报告与历史审查日志**（归档快照不可篡改） |

## 四、版本发布与复现说明

- **版本控制**：里程碑交付使用 GitHub Milestone 聚合验收项，在已核验的 `main` 提交上打语义化标签——`v0.x.0` 标记新法域或新能力增量，`v0.x.y` 标记勘误或模型修正，待底座成熟后发布 `v1.0.0`（首个正式标签与兼容性承诺由人类维护者决定）。
- **学术复现**：引用或复现研究结论时，请同时注明对应的 Git 提交哈希与语料版本。
