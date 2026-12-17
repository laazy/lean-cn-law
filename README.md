<p><img src="site/assets/logo.svg" height="40" alt="LEAN-CHINA-LAW 谕示裁定枢机"></p>

# 中国法律体系形式化建模与立法验证

[**在线阅读门户**](https://lean-cn-law.com/) | [**详细进度仪表盘**](https://lean-cn-law.com/docs/dashboard.html) | [**疑似漏洞复核中心**](https://lean-cn-law.com/defects/index.html) | [**认识 Lean**](https://lean-cn-law.com/docs/about-lean.html) | [**公众报告**](https://lean-cn-law.com/public/index.html) | [**研究报告**](https://lean-cn-law.com/research/index.html) | [**演进路线图**](https://lean-cn-law.com/docs/roadmap.html) | [**English**](README_EN.md)

[![CI](https://img.shields.io/github/actions/workflow/status/lean-cn-law/lean-cn-law/ci.yml?branch=main&label=CI&labelColor=181830)](https://github.com/lean-cn-law/lean-cn-law/actions/workflows/ci.yml)
[![Pages](https://img.shields.io/github/actions/workflow/status/lean-cn-law/lean-cn-law.github.io/pages.yml?branch=main&label=Pages&labelColor=181830)](https://lean-cn-law.com/)
[![Lean 4.36.0](https://img.shields.io/badge/Lean-4.36.0-1854C0?labelColor=181830)](lean-toolchain)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-1B8CA8?labelColor=181830)](LICENSE)
[![GitHub Stars](https://img.shields.io/github/stars/lean-cn-law/lean-cn-law?style=flat&label=Stars&labelColor=181830&color=B49060&logo=github&logoColor=DFBD7E)](https://github.com/lean-cn-law/lean-cn-law/stargazers)

<p>
  <a href="https://www.gigalean.org"><picture><source media="(prefers-color-scheme: dark)" srcset="site/assets/badges/gigalean-zh-dark.svg"><img alt="MIT 全球 Lean 趋势榜：全球第 3 · 增长第 2，仅次于 Google 与 DeepMind" src="site/assets/badges/gigalean-zh-light.svg" height="70"></picture></a>
  <a href="https://github.com/lexifina/awesome-formal-law"><picture><source media="(prefers-color-scheme: dark)" srcset="site/assets/badges/awesome-formal-law-zh-dark.svg"><img alt="国际法律形式化目录：中国第 1 · 全球第 4，覆盖 282 个项目" src="site/assets/badges/awesome-formal-law-zh-light.svg" height="70"></picture></a>
  <a href="https://lszoszk.github.io/lean-law-map/#china-lean-cn-law"><picture><source media="(prefers-color-scheme: dark)" srcset="site/assets/badges/momentum-zh-dark.svg"><img alt="全球 Lean 法律社区：贡献者与 Fork 全球第 1 · 80+ 贡献者 · 1.7 万+ 公开证明" src="site/assets/badges/momentum-zh-light.svg" height="70"></picture></a>
</p>

LEAN-CHINA-LAW 是**中国首个面向成文法体系的开源 Lean 4 形式化与机器验证项目**，把现行法律、行政法规与司法解释中的硬性规则转化为计算机可严格推演的数学模型，在法律适用与修订前发现隐蔽的计算断崖、条文盲区与逻辑冲突，并提前检验修法草案的完备性。

> 汇聚 **80+** 位贡献者，累计收到 **1,800+** 份 PR（首周合并 1,247 份），完成超 **17,700** 项公开 Lean 数学证明，全国 300 部现行法律全部完成基础形式化，**289 部**（96.3%）已建立专题模型与证明。
>
> 在 [MIT 全球 Lean 趋势榜（GigaLean）](https://www.gigalean.org) 中位列 **24 小时增长第 2、综合趋势第 3**（仅次于 Google 与 Google DeepMind，领先于 Lean 4 官方仓库），在综合趋势、Star 增长与证明活动三榜同时位列全球前十，并均为法律与政策类**全球第 1**；在 GitHub 计算法学（`computational-law`）话题居 **Star 全球第 1**、**Fork 全球第 1**；在全球单一法域 Lean 法律形式化项目中，**贡献者人数全球第 1**、**Fork 数全球第 1**、**合并 PR 数全球第 1**、**Star 数全球第 3**。[查看国际榜单与学术引用 →](#国际榜单学术引用与权威收录)

当前进展一览（明细见[进度仪表盘](https://lean-cn-law.com/docs/dashboard.html)与[疑似漏洞复核中心](https://lean-cn-law.com/defects/index.html)）：

<!-- status-summary:start -->
| 核心维度 | 当前进度 | 说明 |
|---|---|---|
| **全国 300 部法律基础形式化** | `██████████` **100%** | 全部 **300 / 300 部**现行全国性法律完成结构化建模与全网排查（覆盖 **23,256 条**法条、**48,546 条**规则），同步完成 **584 部**国务院行政法规排查 |
| **专题深度建模（Lean 4）** | `██████████` **97.7%** | **293 / 300** 部全国性法律已有至少一个专题的规则模型与数学证明（每部法律只计一次），另覆盖 36 件司法解释、18 部行政法规与 39 件部门规章与地方细则，累计 23,218 项公开 Lean 证明。 |
| **逐条机器对齐核验** | `█░░░░░░░░░` **0.35%** | 已完成 **82 / 23,249** 条现行法条的逐条原文对照与规则核验（已检视 125 组条文；仅计完整通过项，不含部分通过或待确认条文）。 |
| **疑似漏洞发现与人工复核** | `█░░░░░░░░░` **2.2%** | 已人工复核确认 **16 项** · 机器筛出待复核 **721 项**（其中 **511 项**已附 Lean 4 证明） |
<!-- status-summary:end -->

---

## 一、什么是 Lean 与法律形式化？为什么这件事至关重要？

- **什么是 Lean 4**：Lean 4 是数学与计算机科学前沿的**交互式定理证明器**（2026 年底，数学家 Levent Alpöge 与 Claude 基于 Lean 4 给出了约 1,700 万行、数日内即获机器验真的**黎曼猜想与广义黎曼猜想**完整形式化证明，并进一步推进 **abc 猜想**等数论难题的形式化）。与只能抽样检查的普通软件测试和容易出现幻觉的大模型不同，Lean 能从底层公理出发，一次性证明一条规则对**所有可能输入永远成立**，或把藏在极窄临界缝隙（如“月薪多 1 元”）中的反例精准逼出。
- **什么是法律形式化与边界克制**：我们将官方成文法中的刚性算式、门槛、顺位与引用关系转译为精确的数学模型交给 Lean 推演；同时严格尊重法学裁量边界——凡“情节严重”“合理期限”等需要法官结合情理衡平判断的条文，一律保留给人类，机器绝不越界替法官判案。
- **LEAN-CHINA-LAW 的四层验证架构**：① **官方原文锁定层**（逐字收录国家法律法规数据库等官方原文并校验防篡改）→ ② **基础形式化与全网排查层**（自动核验全库条文编号连续性与跨法引用有效性，覆盖全部 300 部现行全国性法律）→ ③ **逐条深度建模与多解释对照层**（用精确整数和分数替代易出误差的浮点数，显式区分不同法学解释口径与法律效力位阶，同时验证逻辑分歧、正面性质与修法草案补丁）→ ④ **纯内核公理审计层**（纯 Lean 4.36.0、零外部数学库依赖、零未证占位符与零自定义公理，全部公开证明逐条通过自动审计）。
- **为什么是今天（大模型 × Lean 4）**：过去几百年，靠人工给整部法典做形式化建模成本极高；如今大模型打破了人力瓶颈，而 Lean 4 以 100% 确定性消灭大模型幻觉。两者结合，首次让“为中国成文法体系建立立法事前风洞与可信法律 AI 确定性底座”成为可落地的开源基础设施。完整原理与交互演示见 [《认识 Lean：原理、架构与前景》](https://lean-cn-law.com/docs/about-lean.html)。

---

## 二、这个项目能做什么？

简单来说，我们把中国现行法律里的硬性规则翻译成计算机能严格推演的逻辑模型，主要做四件事：

- **给现行法律做“全网体检”与漏洞排查**：自动排查条文编号、跨法失效引用与上下位法冲突，并将条件、顺位、表决门槛和税费补偿公式交给数学证明器检验，找出程序死锁、规则盲区与“多赚 1 元反亏几十万”的算术断崖。
- **给修法草案做“事前风洞”**：在法律修订或司法解释出台前，用数学证明检验修改方案能否真正堵住漏洞，同时不误伤原本没问题的情形。
- **为法律 AI 沉淀零幻觉确定性底座**：把机器能算清的硬规则和需要法官结合情理判断的弹性空间分开，让未来的法律 AI 算账不出错、引条不瞎编、要件不遗漏。
- **支撑独立衍生的律师与公众实用生态**：面向律师与公众的实用工具（如 MCP Server、办案 Skills 等）将在 `lean-cn-law` 组织下的独立衍生仓库中调用本仓库内核孵化，确保主仓库始终保持纯粹、中立与学术级验证标准。

### 一个真实案例：无担保债权人全票反对，破产决议却能以“150% 占比”通过？

现行 2006 年《企业破产法》里有两条单独看都很清楚的规定：

- **第 59 条第 3 款**：对债务人特定财产享有担保权的债权人，只对“通过和解协议”和“通过破产财产的分配方案”两项**没有表决权**——对其余一般事项（如财产变价方案、管理方案等）**照常享有表决权**。
- **第 64 条第 1 款**：债权人会议的决议，由出席会议的有表决权的债权人过半数通过，并且“**其所代表的债权额占无财产担保债权总额的二分之一以上**”。

两条联立起来，立刻暴露出一个跨条文口径错位：**分子里的“有表决权债权人”包含担保债权人，分母却只算“无财产担保债权总额”。**

假设一场破产财产变价方案表决，5 户有权债权人全部出席：3 户担保债权人（各 500 万元，共 1,500 万元）全投赞成票，2 户无担保债权人（600 万元、400 万元，共 1,000 万元）**全投反对票**。按两种都有文义依据的读法去算，结论截然相反：

- **读法 A（分子计入全部赞成者）**：赞成人数 3/5 过半，赞成债权额 1,500 万 ÷ 无担保总额 1,000 万 = **150% ≥ 50%**，决议**通过**——无担保债权人无一同意，连“所占比例”都超过了 100%。
- **读法 B（分子限缩为仅无担保债权）**：分子变为 0，决议**不通过**——但担保债权人的表决权在金额门槛上凭空归零，只剩“人头”意义。

借助 Lean 4，我们不仅证明了现行法上的逻辑分歧，还对 **2026 年 8 月《企业破产法（修订草案二次审议稿）》第 81 条**做了事前压力测试：

- **严格定位逻辑分歧**：证明上述两种解读在同一场投票上必然推出截然相反的决议结论。
- **验证草案补丁有效且无回归**：二审稿将分母改为“对该事项有表决权的债权总额”；Lean 4 证明同口径后赞成比例恒不超过 100%，且在无担保债权人单独表决的情形下与现行法完全一致。
- **提前测出草案新边界**：若另有一名持有 1,000 万元债权的**缺席**债权人，其是否享有表决权会直接改变分母（2,500 万 vs 3,500 万）并翻转决议结果。

更多经机器验证的案例与修法建议，见 [第二期研究报告](https://lean-cn-law.com/research/phase-2.html)。

---

## 三、阅读导览

全部报告与交互工具均可在 [**在线门户（lean-cn-law.com）**](https://lean-cn-law.com/) 直接浏览（支持中英双语与手机阅读）：

- **零基础入门**：[认识 Lean：原理、架构与交互演示](https://lean-cn-law.com/docs/about-lean.html)
- **公众报告**（通俗直观、结合生活算例）：[第一期：三部民生法律边界检视](https://lean-cn-law.com/public/phase-1.html) · [第二期：全国 300 部法律数学体检](https://lean-cn-law.com/public/phase-2.html)
- **研究报告**（面向法学与立法实务界，含完整证明与修法建议）：[第一期](https://lean-cn-law.com/research/phase-1.html) · [第二期（民法典与商刑专题）](https://lean-cn-law.com/research/phase-2.html) · [第三期（全国 300 部法律扩展）](https://lean-cn-law.com/research/phase-3.html)
- **进度与互动复核**：[进度仪表盘](https://lean-cn-law.com/docs/dashboard.html) · [疑似漏洞复核中心](https://lean-cn-law.com/defects/index.html)
- **规划与复核记录**：[演进路线图](https://lean-cn-law.com/docs/roadmap.html) · [多轮独立复核记录](https://lean-cn-law.com/docs/audit-log.html) · [参与共建指南](CONTRIBUTING.md)

---

## 四、参与共建

欢迎法学研究者、立法工作者、实务律师、财税与人力从业者以及开发者一起参与：

### 方式一：零代码参与法学复核或提交线索

- **无需编程或 GitHub 账号**：打开 [按问题复核](https://lean-cn-law.com/review.html) 或 [抽三题试试](https://lean-cn-law.com/pilot.html)，搜索熟悉的法律并写下一句实务反例、遗漏前提或司法解释依据即可参与，署名方式完全由您决定；手头已有法学 AI 或知识库时，也可先让助手[批量备料](docs/review/README.md)再由您逐题判断。
- **在 GitHub 参与**：通过 [Issues 表单](https://github.com/lean-cn-law/lean-cn-law/issues/new/choose) 提交漏洞线索、法学复核或提名新法规，认领任务可看 [Projects 看板](https://github.com/orgs/lean-cn-law/projects/1)，架构与方案讨论请前往 [Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions)。

### 方式二：三句话提示词，让 AI 助手带你完成一次贡献

将下方三句话直接发给支持读取仓库的 AI 助手（Claude Code、Codex、Cursor、Antigravity、OpenCode、WorkBuddy、千问、DeepSeek、豆包等）。**不懂法律、不会编程也可以原样发送**；如有明确关注方向，可顺手补一句“我做劳动争议，只想判断一个实务问题”：

```text
请读 https://github.com/lean-cn-law/lean-cn-law 最新 main 的 AGENTS.md 和 .agents/skills/lean-cn-law-start/SKILL.md。
结合路线图和社区进展，查重后直接做完并验证一个有价值的专题，只有部分材料也请先交付能核对的结果。
需要我判断时再问，代我公开发布前先确认。
```

仓库内置的[官方 Agent Skills 套件](.agents/skills/README.md)会自动按你的目标分工：有代码环境的助手负责查重、建模与验证，仅用浏览器也可直接参与法学复核。

### 方式三：加入社区微信群与交流互动

诚邀法学专业人士、立法与司法实务工作者及开源维护者扫码入群交流（若二维码过期，点击图片即可获取最新群码）：

<p>
  <a href="https://lean-cn-law.com/wechat/"><img src="site/assets/wechat-group-qr.png" width="200" alt="Lean CN Law 社区微信群二维码"></a>
</p>

参与过社区贡献或觉得项目有价值时，如果还没给本仓库点过 Star，欢迎顺手在页面右上角点亮一颗 ★，帮更多法律人与开发者看见这项公益工程，也欢迎常来社区微信群与 [GitHub Discussions](https://github.com/lean-cn-law/lean-cn-law/discussions) 多多交流。公众交流与电子证书申领请联系 [`hello@lean-cn-law.com`](mailto:hello@lean-cn-law.com)，报名 Maintainer 或领域负责人请联系 [`join@lean-cn-law.com`](mailto:join@lean-cn-law.com)，机构科研合作请联系 [`partners@lean-cn-law.com`](mailto:partners@lean-cn-law.com)。

---

## 五、国际认可与开源生态

### 国际榜单、学术引用与权威收录

**MIT 全球 Lean 趋势榜（[GigaLean](https://www.gigalean.org)）**

- **综合趋势全球第 3、24 小时增长全球第 2**：仅次于 Google 与 Google DeepMind，领先于 Lean 4 官方仓库；曾连续 10 期位居全球前四，多次与 OpenAI、Anthropic、Meta、Google DeepMind、Google 同列榜单前列。
- **三榜同时位列全球前十**：在全网 1,900 余个 Lean 项目中，综合趋势、Star 增长与证明活动三个榜单同时跻身全球前十。
- **法律与政策分类三榜均为全球第 1**：在综合趋势、Star 增长与证明活动三项榜单的法律与政策分类中均居第 1（综合趋势与证明活动前 25 名中唯一上榜的法律项目）。

**全球法律形式化社区与 GitHub 排名**

- **全球单一法域 Lean 法律项目（[Lean Law Map](https://lszoszk.github.io/lean-law-map/#china-lean-cn-law)）**：
  - **贡献者人数全球第 1**
  - **Fork 数全球第 1**
  - **合并 PR 数全球第 1**（开源不到 5 天合并破千，首周合并 1,247 份）
  - **Star 数全球第 3**（亚太第 1，仅次于美国、加拿大同类项目）
- **GitHub 全球与分话题排名**：
  - **2026 年 12 月全球新建超 10,000 个 Lean 仓库中 Fork 数第 2**（仅次于 Google DeepMind）、**Star 数第 5**
  - **开源首周全球新建 Lean 仓库 Fork 数第 1**
  - **计算法学（`computational-law`）话题 Star 数全球第 1**
  - **计算法学（`computational-law`）话题 Fork 数全球第 1**
  - **中国法律（`china-law`）话题 Fork 数全球第 1**
  - **法律科技（`legal-tech`）Lean 仓库 Fork 数全球第 1**
- **Open Math Index 全球数学软件增长榜**：在收录 106,000 余个数学与形式化项目的 [Open Math Index](https://github.com/FelixJiashengFu/open-math-index) 周增长榜中位列**全榜第 11、Lean 语言项目第 2、逻辑与形式化分类第 2**（同期增长领先于 Google Anneal、Meta Code Proof、Lean 4 与 Mathlib）。
- **国际权威目录中国代表**：在收录 284 个各国项目的 [Awesome Formal Law](https://github.com/lexifina/awesome-formal-law) 中位列**中国第 1、全球第 4**；在覆盖 64 国的 [World Laws in Lean](https://github.com/kaminskypavel/lean-world-laws) 中列为中国最大代表项目；获 [Legalese](https://github.com/legalese/legal-formalization-resources)、[Silent Stars](https://github.com/capuz/silentstars) 与 [Ssalmukstar](https://git.ssalmukstar.com/en/c/learn/) 收录。

**跨法域借鉴、学术引用与基准收录**

- **跨法域借鉴与参考**：美国移民法形式化项目 [lean-us-immigration](https://github.com/TingRubato/lean-us-immigration) 在其 `NOTICE` 中正式声明借鉴本项目的证明规范与语料复核流程；菲律宾法律合规项目 [ph-compliance-lean](https://github.com/raphaelmans/ph-compliance-lean)（用于 `balaod.ph` 实验性合规验证）亦将本项目列为中国法律形式化代表参考。
- **学术引用**：研究论文 [StatuteCert-CN](https://github.com/ctf714/lean-china-law) 正式引用本项目，评价我们**开创**（*pioneered*）了中国法 Lean 4 形式化探索；[LawDiff](https://github.com/hhr2449/LawDiff) 与 [Policy-Comparison](https://github.com/sgly2004/Policy-Comparison) 亦直接引用我们的案例与方法。
- **语料与基准收录**：入选 [vjeux/slean](https://github.com/vjeux/slean) Lean 4.36 法律测试集与麻省理工学院 [GigaLean Corpus](https://github.com/ricfulop/mit-cba-gigalean-corpus)（收录 1,939 份形式化文件），官方 Agent Skills 套件已获 [AI SOTA Feed](https://github.com/FutureGadget/ai-sota-feed-bot) 与 [LLM Digest](https://www.llm-digest.com/skills/lean-cn-law-lean-cn-law) 收录。

### 与美国同类项目 `lexifina/lean-us-law` 的直接对比

- **[`lexifina/lean-us-law`](https://github.com/lexifina/lean-us-law)** 侧重对美国联邦法典做大规模自动化浅层结构翻译，整体不深入逐条可执行规则建模，也缺少成体系的法学复核闭环。
- **LEAN-CHINA-LAW** 走**广度与深度并重、机器证明与法学复核闭环**的路线：在完成全部 300 部现行全国性法律与 584 部行政法规基础排查的基础上，深入开展超 17,700 项 Lean 4 数学证明与修法草案事前压力测试（如《企业破产法》2026 年修订草案二审稿），并配套面向法学界的零代码在线复核中心与公众/研究报告。

### 中文及大中华区形式化法学开源生态

我们长期关注并尊重中文及大中华区法律形式化与开放法学社区的同行探索（集成模块的完整 MIT 归属见 [`NOTICE`](NOTICE)）：

- **[`lexifina/china-law`](https://github.com/lexifina/china-law)**：高质量归档中国法律法规历史修订版本，本仓库批量语料接口与其保持数据兼容。
- **[`vespertinewater/PRCLaw`](https://github.com/vespertinewater/PRCLaw)**（MIT）：建模《民法典》动产担保顺位规则，已按 MIT 协议重构集成至本仓库。
- **[`hrf666666/china-tax-lean`](https://github.com/hrf666666/china-tax-lean)**（MIT）：覆盖中国 18 税种与征管流程模型，已按 MIT 协议重构集成至本仓库。
- **[`laubeing-droid/legal-math-modeling`](https://github.com/laubeing-droid/legal-math-modeling)**：侧重统一法律数学框架与多法域法理建模。
- **[`ctf714/lean-china-law`](https://github.com/ctf714/lean-china-law)**：纯 Lean 4 分片验证中央级法规互引与过时表述。
- **[`ai-yang/china-law-lean-atlas`](https://github.com/ai-yang/china-law-lean-atlas)**：面向《民法典》与三部税法的交互式规则图谱与跨条文检查。
- **[`OdeenChang/cn-law-lean`](https://github.com/OdeenChang/cn-law-lean)**：面向海量法规语料的跨法失效援引与循环引用静态核查。
- **[`futuremeng/OpenLaw`](https://github.com/futuremeng/OpenLaw)**：Go + SQLite 离线开放法律知识库与规则快照探索。
- **[`yanadsl/tw-law-lean`](https://github.com/yanadsl/tw-law-lean)**：面向中国台湾地区法规体系的静态引用核验工具链。
- **[`Witmanyin/lean-macau-law`](https://github.com/Witmanyin/lean-macau-law)**：面向中国澳门特别行政区法律文本的 Lean 形式化探索。

---

## 六、常见问题（Q&A）

**Q1：像“公序良俗”“情节严重”这类模糊概念，机器怎么判断？平时看着很清楚的词，遇到新案子不也可能变模糊吗？**

我们绝不让机器替法官判断“什么算违背公序良俗”。遇到这类弹性概念时，模型里只留出一个空白输入接口，现实中到底算不算完全交给人来认定；但只要法官给出“是”或“否”的结论，后面该怎么走（合同无效、财产返还、条款衔接），机器就能严格检查逻辑通不通。我们也知道再普通的词在极端新案子里都可能产生歧义（如历史上著名的“番茄算蔬菜还是水果”之争），因此在具体建模中，所有现实定性都留作外部人工输入，机器只检验定性之后的推演和计算。

**Q2：怎么保证 Lean 代码忠实于自然语言法条？如果翻译漏了前提，把正常条文误报成漏洞怎么办？**

我们采用“**AI 交叉核对 + 可复现反例 + 开放法学复核**”的漏斗式把关。每条疑似漏洞都会附上对应法条、建模前提与可复现证明，请法学研究者、实务律师和社区直接判断：这个场景在实务中成立吗？是法条确有改进空间，还是建模漏掉了隐含前提或司法解释？此前《民法典》第 1121 条同时死亡推定与《公司法》失权股权表决分母等问题，都是经社区法学复核后迅速校准修正的，并沉淀为多解释建模机制，防止把单一字面读法误报成无条件漏洞。

**Q3：这个项目能用来“自动判案”，或者检查过去的判决书对不对吗？**

不能，我们也不打算做这个。真实判案涉及证据采信、事实认定、情理衡平和法官裁量，远远超出纯规则推演的范围。本项目只聚焦**法律条文本身**——检查法条内部的逻辑矛盾、遗漏分支、算术断崖与过时引用，服务于科学立法和法学研究。同时，我们也会结合指导性案例与公开脱敏裁判来反向校准模型，及时修正写得过死的误报。

**Q4：这套方法只适合中国这样的大陆法系吗？英美等普通法系行不行？**

只要有成文法，就能用这套方法，区别只是发挥作用的范围不同。法律推理可以分成两步：第一步是“这条规则适用于眼前这个案子吗？”，第二步是“如果适用，能推出什么结论？”。在普通法系里，第一步很依赖过往判例，但第二步依然可以交给机器严格检验，照样能筛查成文法的逻辑和算术漏洞——事实上，我们一开始就是受到美国联邦法律项目 `lexifina/lean-us-law` 的直接启发。

**Q5：宪法、法律、行政法规、地方性法规之间的效力高低和冲突，也能检查吗？**

非常适合。中国《立法法》规定的上下位法效力关系本身就是一套清晰的层级规则，非常契合逻辑建模。我们已经在底层加入了基础的位阶检查，后续会逐步把《立法法》与更多层级法规纳入跨法冲突排查。

**Q6：我既不懂 Lean 也不懂编程（或者我不懂法律），也能参与吗？**

完全可以。懂法律的朋友可以帮我们把关法条理解、挑出误报、提名新法规；懂编程或数学的朋友可以参与建模与证明；哪怕两者都不熟，直接把第四节的三句话发给你的 AI 助手，或阅读 [参与共建指南](CONTRIBUTING.md)，就能迈出第一步。

**Q7：上世纪 80 年代就有人尝试过“法律专家系统”但大多失败了，今天有什么本质不同？**

当年法律专家系统主要卡在三道墙上：纯手工编码耗时数年追不上修法、零散 `if-else` 分支覆盖不了极端边界、以及试图替法官作价值判断。今天的路线在这三点上完全不同：大模型把数年人工建模压缩到天级，并通过逐字核对与引用检查拦杀幻觉；Lean 4 定理证明器在全称空间上做数学证明，直接覆盖无穷多种输入；同时我们把价值裁量明确留给人类法官，机器只处理刚性规则。

**Q8：算税费、查法条冲突，用普通 Python 脚本不就能做吗？为什么非要上 Lean 4？**

普通 Python 脚本本质上只能做有限样例测试——哪怕跑完一万组工资、股权或投票数额，依然可能漏掉藏在某个极端边界里的断崖。Lean 4 是数学定理证明器，能提供脚本做不到的三项保障：对**任意合法输入**做全称证明（确保修法补丁彻底消除漏洞）、在编译期一次性检验全库数千条跨法引用是否有效闭合，并在类型层面严格区分全国性法律、行政法规、司法解释与学理观点的效力层级。

**Q9：法律实务很大程度上靠人的执行、证据采信与法官裁量，把成文法形式化到底有什么现实价值？**

成文法形式化从不替代法官裁量、律师庭审博弈或现实执行，它补上的是现代法治与法律科技长期缺失的另一块基石——一个**零幻觉的确定性规则底座**。纯概率生成的大模型在日常办案与法律问答中，常出现同一问题前后矛盾、算错补偿税费、漏掉但书要件甚至编造法条的问题；有了经数学证明器核验的规则底座，律师、立法者和法律 AI 在核查请求权基础、诉讼时效、清偿顺位与金额公式时，就能做到“算必无误、引必有据”。

**Q10：把法律漏洞公开出来，会不会被人拿去钻空子？**

恰恰相反。有动机且有资源钻法条空子的逐利者，早就凭借信息差在暗处套利；把潜伏在法条临界点里的算术断崖、程序盲区和罚则倒挂透明公开，既能打破信息不对称、帮助普通劳动者、纳税人和中小当事人提前避坑，也能为立法和司法机关提供清晰可复现的修法证据，推动漏洞在阳光下及时修补。

---

## 七、贡献者、版权协议与免责声明

一次提交、一条评论、一则讨论回复或一次法学复核都算贡献，按 GitHub 用户名排序展示。感谢每一位参与者！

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
  <summary>按字母查看全部 87 位贡献者名单</summary>
  <p><a href="https://github.com/1152405245hwc-coder">@1152405245hwc-coder</a> · <a href="https://github.com/2334602112-collab">@2334602112-collab</a> · <a href="https://github.com/394112866-spec">@394112866-spec</a> · <a href="https://github.com/Acfufu">@Acfufu</a> · <a href="https://github.com/alan-yahya">@alan-yahya</a> · <a href="https://github.com/alexfanzong">@alexfanzong</a> · <a href="https://github.com/asecond001">@asecond001</a> · <a href="https://github.com/Athanasy-uni">@Athanasy-uni</a> · <a href="https://github.com/baiyu-bit">@baiyu-bit</a> · <a href="https://github.com/blgbin413-cmyk">@blgbin413-cmyk</a> · <a href="https://github.com/byronwangby-rgb">@byronwangby-rgb</a> · <a href="https://github.com/Charlie-Wang-03">@Charlie-Wang-03</a> · <a href="https://github.com/ChenfaZheng">@ChenfaZheng</a> · <a href="https://github.com/cjlmwcy">@cjlmwcy</a> · <a href="https://github.com/congwen-dotcom">@congwen-dotcom</a> · <a href="https://github.com/crazywoola">@crazywoola</a> · <a href="https://github.com/cuplerGan">@cuplerGan</a> · <a href="https://github.com/cursoragent">@cursoragent</a> · <a href="https://github.com/Egbertjing">@Egbertjing</a> · <a href="https://github.com/Foamfish01">@Foamfish01</a> · <a href="https://github.com/Furinaaa-Cancan">@Furinaaa-Cancan</a> · <a href="https://github.com/GarrisonDivision">@GarrisonDivision</a> · <a href="https://github.com/haotw">@haotw</a> · <a href="https://github.com/HDH666">@HDH666</a> · <a href="https://github.com/howtoenter">@howtoenter</a> · <a href="https://github.com/jianhaoling0610-dot">@jianhaoling0610-dot</a> · <a href="https://github.com/jiashenggu">@jiashenggu</a> · <a href="https://github.com/Juwan-Hwang">@Juwan-Hwang</a> · <a href="https://github.com/King-ty">@King-ty</a> · <a href="https://github.com/KoshiBebop">@KoshiBebop</a> · <a href="https://github.com/Kuwernv">@Kuwernv</a> · <a href="https://github.com/laazy">@laazy</a> · <a href="https://github.com/LaDeFire">@LaDeFire</a> · <a href="https://github.com/LaugHan">@LaugHan</a> · <a href="https://github.com/LianghongMo">@LianghongMo</a> · <a href="https://github.com/linbing110">@linbing110</a> · <a href="https://github.com/Luminous50">@Luminous50</a> · <a href="https://github.com/maix00">@maix00</a> · <a href="https://github.com/mengmengjiang1999">@mengmengjiang1999</a> · <a href="https://github.com/messyqokee">@messyqokee</a> · <a href="https://github.com/Mikkalis2">@Mikkalis2</a> · <a href="https://github.com/Mu-scorpio">@Mu-scorpio</a> · <a href="https://github.com/myYangyunfan">@myYangyunfan</a> · <a href="https://github.com/new-master">@new-master</a> · <a href="https://github.com/Nimm0ny">@Nimm0ny</a> · <a href="https://github.com/nintendomustdie">@nintendomustdie</a> · <a href="https://github.com/panh99">@panh99</a> · <a href="https://github.com/Penryn-wu">@Penryn-wu</a> · <a href="https://github.com/picasso250">@picasso250</a> · <a href="https://github.com/Practicalladder">@Practicalladder</a> · <a href="https://github.com/randomcat4">@randomcat4</a> · <a href="https://github.com/RichardHuang0001">@RichardHuang0001</a> · <a href="https://github.com/ripple-zhu">@ripple-zhu</a> · <a href="https://github.com/ruwoxichen11">@ruwoxichen11</a> · <a href="https://github.com/SamirXueFCIPS">@SamirXueFCIPS</a> · <a href="https://github.com/SCP-2048">@SCP-2048</a> · <a href="https://github.com/scruple2026">@scruple2026</a> · <a href="https://github.com/SDFSCSFDSD">@SDFSCSFDSD</a> · <a href="https://github.com/shay42z">@shay42z</a> · <a href="https://github.com/Shinyeiceblue">@Shinyeiceblue</a> · <a href="https://github.com/Sierror0908">@Sierror0908</a> · <a href="https://github.com/Sorenyou">@Sorenyou</a> · <a href="https://github.com/Sunburst07">@Sunburst07</a> · <a href="https://github.com/sunyufeilaw">@sunyufeilaw</a> · <a href="https://github.com/SZULIN02">@SZULIN02</a> · <a href="https://github.com/taohuang1998th-droid">@taohuang1998th-droid</a> · <a href="https://github.com/TingRubato">@TingRubato</a> · <a href="https://github.com/tongkeliu">@tongkeliu</a> · <a href="https://github.com/topologic007">@topologic007</a> · <a href="https://github.com/Trut2110">@Trut2110</a> · <a href="https://github.com/vexpaer">@vexpaer</a> · <a href="https://github.com/viceversah90-commits">@viceversah90-commits</a> · <a href="https://github.com/Vierblatt">@Vierblatt</a> · <a href="https://github.com/visail">@visail</a> · <a href="https://github.com/w1ndz321">@w1ndz321</a> · <a href="https://github.com/weartem13">@weartem13</a> · <a href="https://github.com/WenjieChenfromChina">@WenjieChenfromChina</a> · <a href="https://github.com/xueli142">@xueli142</a> · <a href="https://github.com/Xukye">@Xukye</a> · <a href="https://github.com/YinkaiYu">@YinkaiYu</a> · <a href="https://github.com/youwei16">@youwei16</a> · <a href="https://github.com/yuhaodi11-maker">@yuhaodi11-maker</a> · <a href="https://github.com/zaenzhang">@zaenzhang</a> · <a href="https://github.com/ZeYyX711">@ZeYyX711</a> · <a href="https://github.com/Zhen1999">@Zhen1999</a> · <a href="https://github.com/zhoukirk">@zhoukirk</a> · <a href="https://github.com/ztygemini-tech">@ztygemini-tech</a></p>
</details>
<!-- contributors:end -->

- **开源协议**：本项目代码、验证模型与研究文档采用 **Apache License 2.0**（详见 [`LICENSE`](LICENSE)）；`corpus/` 目录内收录的中国法律法规与司法解释原文依据《中华人民共和国著作权法》第五条第（一）项属于公有领域文件（详见 [`NOTICE`](NOTICE)）。
- **免责声明**：本项目全部内容仅用于立法技术研究、法学教育交流与公共讨论，**不构成任何具体案件、劳动争议、遗产分配或税务申报的正式法律意见、律师建议、税务筹划方案或司法裁判依据**。现实个案请结合全部证据材料、最新有效规定与专业律师、税务师意见处理。

## 八、学术引用

如果本仓库的 Lean 4 形式化模型、法规结构化数据或研究报告对您的学术论文、立法研究或技术工作有所帮助，欢迎使用根目录的 [`CITATION.cff`](CITATION.cff)（也可在 GitHub 右侧栏点击 **Cite this repository** 一键复制），或参考以下格式引用。若引用特定覆盖进度、修法草案测试或具体证明，建议同时注明**访问日期**、**对应代码版本**（Git commit）或**研究报告页面链接**，便于他人复现核对。

**BibTeX**（英文论文与国际会议推荐）：

```bibtex
@software{lean_cn_law,
  author  = {{Lean CN Law Community}},
  title   = {{LEAN-CHINA-LAW}: Formal Verification and Legislative Analysis of {PRC} Law},
  year    = {2026},
  url     = {https://github.com/lean-cn-law/lean-cn-law},
  note    = {Portal: https://lean-cn-law.com/}
}
```

**GB/T 7714**（中文参考文献）：

```text
中国法律形式化开源社区（Lean CN Law）. 中国法律体系形式化建模与立法验证[CP/OL]. (2026)[引用日期]. https://github.com/lean-cn-law/lean-cn-law.
```

**中文法学脚注**（引用特定研究报告时，可将标题与链接替换为对应报告页，如《第二期研究报告：民法典与商刑专题》）：

```text
参见中国法律形式化开源社区（Lean CN Law）：《中国法律体系形式化建模与立法验证》，载 https://lean-cn-law.com/，[引用日期]访问。
```

## 九、Star History

开源不到 61 小时破百星、首周合并 1,247 份 PR；在 2026 年 12 月全球新建超 10,000 个 Lean 仓库中 Fork 数位列第 2（仅次于 Google DeepMind）、Star 数第 5，计算法学话题 Star 与 Fork 均居全球第 1；曾在 MIT 全球 Lean 趋势榜连续 10 期位居前四，并在综合趋势、Star 增长与证明活动三榜同时位列全球前十、均为法律类第 1。

[![GitHub Star 数量随时间的变化](https://api.star-history.com/svg?repos=lean-cn-law/lean-cn-law&type=Date)](https://www.star-history.com/#lean-cn-law/lean-cn-law&Date)
