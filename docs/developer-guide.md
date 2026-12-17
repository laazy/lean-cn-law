# 仓库架构与开发者指南

> **定位说明**：仓库最高原则与不可妥协红线见根目录 [`AGENTS.md`](../AGENTS.md)；PR 审查与发布维护实操见 [`docs/maintainer-playbook.md`](maintainer-playbook.md)；阶段快照与维护者决策见 [`docs/STATUS.md`](STATUS.md) 与 [`docs/decisions.md`](decisions.md)。本文档属于仓库普通文档系统，提供目录结构、工具链环境、全量校验流水线以及新增一部中国法律的标准开发步骤。

---

## 一、目录结构与变更边界

```text
lean-cn-law/
├── .agents/skills/         # 官方 Agent Skills 套件与索引（面向所有兼容 AI 助手）
├── corpus/                 # 官方规范性文本逐字原文 + manifest.json（仅通过 fetch_corpus.py 更新）
├── CnLaw/
│   ├── Kernel/             # 手写核心原语（Basic, Fault, Norm, Index, Edition, TemporalValidity, LawSource, LegalModel, TextPosition, TimePeriod, StatutoryHolidayCalendar, Allocation, VotingThreshold, RulePair, ThresholdChange, Organization, Interpretation, InterpretiveAuthority 等）
│   ├── Generated/          # scripts/build_skeleton.py 自动生成（按法律部门分目录），严禁手改！
│   ├── Semantics/          # 手写深度语义建模与修法补丁定理（按 8 大目录 CnLaw/Semantics/<Dept>/ 维护）
│   ├── Findings/           # 全网扫描与深度证成的机器证明汇总模块
│   ├── Examples/           # 跨法条冲突、边界示例与演示模块
│   └── AxiomAudit.lean     # 全量公开定理 #print axioms 审计文件（自动同步，专题 PR 勿手改）
├── CnLawNational/          # 独立 Lake 库：全国 300 部法律 Layer-1 骨架（S/）与 Layer-2 Norm IR（N/）
├── scripts/
│   ├── civil_source_specs.json # 民法典及民事司法解释官方来源、文号、版本与 SHA-256 锁定配置
│   ├── civil_sources.py    # 民事司法解释规格加载与 fail-closed 完整性校验
│   ├── court_sources.py    # 最高法/政府官网限定正文抓取与 SHA-256 锁定器
│   ├── fetch_corpus.py     # 拉取官方条文并生成 SHA-256 清单
│   ├── parsers.py          # 多格式解析器（单文件、逐条目录及无条号批复）
│   ├── build_skeleton.py   # 生成 Lean 骨架、分块引用证明（allRefsOk_append）、reports/ 与 results/（含 --check）
│   ├── build_defect_ledger.py # 汇总跨来源线索并构建去重复核总清单 results/unified_defects_ledger.json（含 --check / --check-topic）
│   ├── build_site.py       # 合成双语研究报告、进度仪表盘、疑似漏洞复核中心与在线项目文档（含 --check / --check-topic）
│   ├── build_review.py     # 生成在线及离线复核页、试点页
│   ├── generation/site_output.py # 按需写入文件、生成 Pages 发布目录并检查本地链接
│   ├── repo_rsi_digest.py  # 维护者协同治理体检（RSI）摘要与高信噪比 Issue/PR 标签分流引擎
│   ├── sync_contributors.py # 汇总提交、PR、Issue、评论、Discussion 及公开 Project #1 卡片的作者，刷新网站与双语 README 贡献者墙
│   ├── test_labor_corpus.py # 官网抓取范围及局部废止回归测试
│   ├── tests/              # 官网正文抽取、民事语料防篡改、贡献者同步与仓库基建单元测试（目录布局见 scripts/README.md，含 generation/、verification/、reporting/）
│   ├── check_semantics_conformance.py # Semantics 架构、法源、版别与 scripts/**/*.lean 边界的增量门禁（驱动 CnLawNormVerify/Conformance.lean）
│   ├── verify.py           # 核心核验套件（语料、测试、Lean 构建、CnLawNormVerify/Inventory.lean 清单与公理审计）
│   └── verify_all.py       # 本地全量验收入口，复用 CI 核验阶段
├── reports/                # 骨架审计统计 JSON（自动生成）
├── results/                # 对齐 lexifina/lean-us-law SCHEMA.md 的结构化缺陷表（自动生成）
├── docs/                   # 中英双语研究文档、分片映射（mapping/）、专题笔记（topics/<dept>/）、开发者指南与维护者手册（含 docs/en/）
├── site/                   # 中英双语在线门户、assets/{app.js, contributors.json}、分期报告与科普页面
├── build/site/             # 由 --output-dir 生成的 Pages 发布目录，Git 忽略
├── Main.lean               # 可执行审计入口（lake exe cnlaw-audit）
├── LICENSE                 # Apache License 2.0
├── NOTICE                  # 官方规范性文本公有领域版权说明（著作权法第5条第1项）
├── .gitattributes          # 统一 LF 换行（防止 Windows CRLF 破坏 --check 与 lean-toolchain）
├── lakefile.toml           # Lake 构建清单（纯 Lean 4，无外部包依赖）
├── lake-manifest.json      # 锁定零外部包依赖清单
└── .github/                # CI 验证（ci.yml）、Pages 部署（pages.yml）、贡献者同步（contributors.yml）与 Issue/PR 模板
```

**严禁手改文件**：`CnLaw/Generated/*.lean`、`CnLaw/Generated/**/*.lean`、`CnLaw.lean`、`CnLaw/AxiomAudit.lean`、`CnLawNational/AxiomAudit.lean`、`CnLawNormVerify/AxiomAudit.lean`、`reports/skeleton_audit.json`、`results/*`、`site/assets/defects_ledger.json`、`site/defects/*.html`、`site/en/defects/*.html`、`site/research/*.html`、`site/docs/*.html`（除手写 `about-lean.html` 外）、`data/theorem_map_article_texts.json`、`data/theorem_map_coverage_snapshot.json`、`site/assets/theorem-map/{progress,explain}-data.js`、`site/{,en/}theorem-map/index.html`，以及 `README*.md`、`docs/{,en/}STATUS.md`、`docs/{,en/}legal-mapping.md` 和 `site/{,en/}index.html` 中由自动化脚本维护的标记区块。

---

> **进阶专题参考（按需查阅）**：全国法律目录对账、固定文本版本与点号条文、组织沿革与跨规范权限、通用法律公历与时效内核、历史引用废止依据，以及 `NormVerify` 绑定与门禁深度细则，已独立整理至 [**《语料版本、内核原语与 NormVerify 架构参考》**](corpus-and-kernel-internals.md)，避免打断初次环境配置与开发上手流程。

## 二、开发环境与一键校验流水线

- **锁定 Lean 工具链**：参见根目录 [`lean-toolchain`](../lean-toolchain)（纯 Lean 4 `v4.36.0`，无 Mathlib 外部包依赖；必须保持 UTF-8 无 BOM + LF `\n` 换行）。
- **Python 环境**：Python 3.10+（CI 使用 3.12）。
- **Windows / WSL 环境注意**：在 Windows 开发机上，Lean 工具链位于 WSL（`~/.elan/bin`），请按下文顺序运行全量核验，**切勿并发启动多个 `lake build` 进程**以免触发 Lake 文件锁冲突。

在专题分支上开发与提请审查时，请在仓库根目录安装固定版本的 Z3 依赖，并按**提交前**与**提交进入本地 `HEAD` 后**两阶段运行验收（`<base-ref>` 替换为本次变更要比较的本地基线提交或引用）：

```sh
python -m pip install -r scripts/search-requirements.txt
# 1) 提交前（或每次更新工作区后）：运行全量本地核验
python scripts/verify_all.py --base "<base-ref>"
# 2) 变更进入本地 HEAD 后、提请审查（Ready）前：运行增量语义架构门禁（仅检查 base..HEAD 已提交改动；追加或 amend 提交后须重跑）
python scripts/check_semantics_conformance.py --base "<base-ref>"
```

在 `main` 上执行无基线核验时，安装相同依赖后运行 `python scripts/verify_all.py --no-base` 与 `python scripts/sync_registry.py --check-semantics-imports`（`check_semantics_conformance.py` 为增量差异门禁，不接受 `--no-base`；全仓盘点请使用 `--inventory`）。PR 的 CI 核验使用实际检出的合并提交的第一父提交 `HEAD^1`。

`scripts/verify_all.py` 是全量验收入口，覆盖注册表、缺陷台账、站点、Z3 边界反例、贡献者墙、部门隔离冷构建、核心库、全国库，以及独立验证层与跨层 advisory 桥的公理审计。其中 `scripts/verify.py` 是核心核验套件，主要包括以下 8 项：
1. 现行及历史语料整文件 SHA-256 核验（对比 `corpus/manifest.json`），逐一核对逐条语料目录中的所有文件；对 `fetch_corpus.SPECS` 中配置官方来源的文本，另行核对固定正文指纹及来源、版本元数据，并保留民事司法解释专项检查；
2. `scripts/tests/` 单元测试套件；
3. `build_skeleton.py --check` 与 `sync_contributors.py --check`（离线同步一致性检查）；
4. `scripts/test_*.py` 语料抓取回归测试；
5. 平衡词法注释与字符串剥离后的全量 Lean 源码扫描（断言零 `sorry` / `admit` / `native_decide` / 自定义 `axiom`）；
6. 枚举 `CnLaw/` 下所有源码模块及根目录 `CnLaw.lean`、`Main.lean`，以显式 Lake 目标编译，避免未被根模块导入的文件漏检；
7. 通过 `CnLawNormVerify.Inventory` 的原生解析器与编译后声明元数据，检查模块级 `set_option maxRecDepth`，并核对显式公开 `theorem`、有效的 `#print axioms` 清单及 `SEMANTIC_FAULTS`；再运行 `lake exe cnlaw-audit` 输出实务算例；
8. `lake env lean CnLaw/AxiomAudit.lean`（逐项核对所有已登记声明的实际审计输出，包括不依赖公理的声明；空输出、缺项或畸形记录均失败，并断言依赖仅限 `{propext, Classical.choice, Quot.sound}`，零 `sorryAx` 与 `Lean.ofReduceBool`）。

定理清单以 Lean 给出的完整名称为准，支持跨行声明、Unicode 标识符、`«转义名称»`、命名空间和 `_root_`；`private theorem`、结构的证明字段投影及编译器生成的辅助定理不计入显式公开定理。源码中的每个显式公开声明都必须与编译后元数据的声明位置对应，缺少对应项会失败。当前支持标准声明及命名空间、section、mutual、`in` 等已列明的命令形式；自定义命令宏、`run_cmd` 和其他未支持的命令会明确报错，不会静默跳过。本检查不声称支持任意 Lean 元编程。

递归上限检查覆盖上述源码模块、审计清单及判例回放。模块根作用域内的独立 `set_option maxRecDepth` 会报告文件、行和列，即使命令之前已有声明。源码模块和判例回放仍可在 `section`、`namespace` 或限于当前命令的 `in` 作用域内设置该选项。注释、字符串和其他选项不触发此检查。

`CnLawNormVerify/AxiomAudit.lean` 是第三套审计清单，与上述两套并列：它覆盖独立验证层 `CnLawNormVerify/**` 与带 `-- @norm-verify-advisory` 标记的跨层 advisory 桥，由 `scripts/generation/build_norm_verify_audit.py` 从固定 Git 树生成，门禁为 `scripts/verification/verify_norm_verify_audit.py`（即 `verify_all.py --stage norm-verify`）。该门禁先从 Git 树枚举全部被跟踪的 `.lean` 对象并要求每个对象落入唯一声明的审计范围，新增未分类路径按路径报错；无清单的范围必须记录理由，没有替代检查的研究回放源在台账中显式记为 `GAP` 而非豁免，`COVERAGE_EXCEPTIONS` 逐项记录例外范围、原因、替代检查与尚未覆盖的部分。生成清单与门禁按名比对同一公开定理集合并一致后才把清单作为内核命令执行：内核可枚举模块的定理名由编译器环境元数据独立重新推导；扫描器覆盖对象的名字枚举在生成器与门禁两侧共用仓库扫描器，其独立证据是内核执行的实际 `#print axioms` 输出。其中携带 `#guard` 的生成桥、携带 `#guard` 的 `CnLawNormVerify/Adapter.lean` 与使用 `export` 的 `CnLawNormVerify/Comparison.lean` 不在内核清单枚举的既有命令白名单内，公开定理名改由仓库扫描器提供，审计记录仍以内核执行的 `#print axioms` 输出为准；该白名单与核心库共用，未为此放宽。核心库与全国库任何模块以任意空白或 `import all` 形式 `import CnLawNormVerify` 都会失败，仅允许 `CnLaw/Generated/**/NormVerify.lean` 形态的 advisory 桥接模块导入；对无标记模块添加 advisory 标记会被门禁拒绝，不能借此绕过内核清单。门禁还会拒绝被修改、未跟踪、被索引标记隐藏或改名为非 `.lean` 的源文件，因为内核证据必须描述固定 Git 树。

`CnLaw/AxiomAudit.lean` 是仅含导入、注释和 `#print axioms` 的审计清单；定义、字符串载体或其他命令均会被拒绝。使用完整声明名登记审计；Lean 原生解析器负责名称规范化，例如 `Example.«plain»` 与 `Example.plain` 相同，而 `Example.«a.b»` 与 `Example.a.b` 不同。实际输出按规范名称逐项核对。

官方正文指纹来自 `OfficialSource.expected_text_sha256`，离线核验直接比对本地正文，即使语料和 manifest 文件 SHA 一起更新，正文变化仍须与固定指纹一致。缺少应有的来源记录或指纹、正文分隔符异常，以及来源或版本元数据漂移都会失败；核验过程不访问网络。没有配置独立官方正文指纹的镜像文本继续接受整文件 SHA 和既有专项检查。

更新已登记的官方 PDF 时，`fetch_corpus.py --only <语料ID>` 使用 Poppler 的 `pdftotext -layout` 提取正文。已有官方 PDF 的文本抽取结果时，可命名为 `<语料ID>.txt` 并用 `--official-pdf-text-dir <目录>` 离线重建。两种路径都必须吻合已登记的正文指纹。日常离线核验无需安装 Poppler。

登记逐条语料时，将 `format` 设为 `per_article_dir`、`local_file` 设为目录路径，并在 `files_sha256` 对象中记录每个文件相对于该目录的路径（例如 `第001条.md`、`attachments/notice.pdf`）及整文件 SHA-256。骨架和引用原文仍从目录顶层的法条 Markdown 读取。版本级 `sha256` 对该对象的 UTF-8 字节计算，使用 `json.dumps(files_sha256, ensure_ascii=False, sort_keys=True, separators=(",", ":"))` 序列化且不添加末尾换行。任何文件缺失、新增或内容变化时，核验会给出仓库相对路径。

单文件和逐条语料的 `local_file` 均使用仓库相对路径，`files_sha256` 中的成员路径以语料目录为基准。使用正斜杠分隔路径，省略 `.`、`..` 和盘符。语料入口、其仓库内的上级目录及逐条目录的成员不得使用符号链接或 Windows 重解析点。

引用去重同时区分来源、目标、解析状态与错误诊断。同一端点的合法引用和非法引用分别保留，不同错误各有独立的机械发现 ID；同一诊断的重复引用仍合并。因此，调整两处引用的排列顺序不会把错误诊断隐藏在合法引用之后。

### 生成和检查静态站点

| 场景 | 在仓库根目录运行 | 检查或写入范围 |
| --- | --- | --- |
| 更新文档 | `python scripts/build_site.py --exclude-phase3` | 只刷新双语文档和跳转页，保留仪表盘、研究页、缺陷中心和复核页面 |
| 专题 PR | `python scripts/build_site.py --check-topic --check-links --base "$(git rev-parse origin/main)"` | 只读核对文档和归档，按基线检查共享页面，在内存中检查本次渲染的完整站点 |
| 刷新共享页面 | `python scripts/build_site.py --tracked-only` | `sync-status.yml` 生成账本与注册表后运行，复核页面留到 `--check --check-links` 全量检查时渲染 |
| 发布预演 | `python scripts/build_site.py --check-links --output-dir build/site` | 在 `site/` 外的新目录或空目录生成并检查完整站点，用 `python -m http.server --directory build/site` 预览 |

共享样式、脚本和数据放在 `site/assets/`，图片放在 `site/figures/`。中文页面以 `site/` 为根目录，英文页面以 `site/en/` 为根目录。发布预演从工作区复制 Git 已跟踪的静态文件及冻结报告，再写入新渲染的页面，包括 `{,en/}review.html`、`{,en/}pilot.html` 和 `review-version.json`，保留 `site/` 原状。新增静态资源需先暂存才能进入预览。原地构建只写入内容变化的文件。

链接检查覆盖 HTML 中的本地文件目标、贡献者和缺陷账本数据，以及四个复核页面的版本与模式。外部网址和页内锚点不在此项检查范围内。新增站点输入时，同步更新 `.github/workflows/pages.yml` 的推送路径和 `scripts/tests/test_site_build.py` 的回归用例。同步任务完成时若主分支仍停留在任务开始的提交，项目 Pages 跳过该次重复构建。手动触发会重新构建。只有部署任务有权发布已检查的产物。

向 `main` 推送或在 `main` 上手动触发时，`.github/workflows/publish-community.yml` 会派发[组织官网发布流程](https://github.com/lean-cn-law/lean-cn-law.github.io/blob/main/.github/workflows/pages.yml)并回报结果。官网流程单独检出本仓库的 `main`，在已提交的 `site/` 上运行 `python scripts/build_review.py`。修改复核页时也要验证这个独立入口。四个页面及版本文件无需提交。使用 `python scripts/build_review.py --portable build/review` 可导出四个离线页面。

### 从固定镜像批量导入逐条语料

在已有项目检出中运行下列命令。镜像提供本地 Git 对象，稀疏检出也可用，只须本地已有指定提交和所选法规的对象。

    git clone https://github.com/lexifina/china-law.git /path/to/china-law
    git -C /path/to/china-law checkout --detach 8cfb75cfc5f3fb8a27e225d57c8d5203f5c9c90f
    python scripts/fetch_corpus.py --mirror /path/to/china-law --only administrative_penalty_law legal_aid_law
    python scripts/build_skeleton.py
    python scripts/build_site.py
    lake build
    python scripts/verify.py

导入器依次核对锁定目录对账中的唯一候选、施行日期和独立官本正文指纹，再用已计算的文件摘要核对登记的镜像正文指纹。官本文号、发布日期、施行日和逐条指纹登记在 [固定镜像来源配置](../scripts/pinned_mirror_specs.json)。同批输入通过后才发布语料与清单。重新导入相同内容不重写语料；全量刷新可以用 `--mirror` 重新导入试点，省略该参数时核对并保留仓内逐条目录。只刷新其他法律也会核对仓内逐条目录。显式选择试点刷新时须指定 `--mirror`。

| 试点 | 官方版本 | 独立比对 |
| --- | --- | --- |
| 行政处罚法 | 2021-01-22 修订，主席令第七十号，2021-07-15 施行 | 86 条，202 个正文块。国家统计局官方全文（`.detail-text-content .trs_editor_view p`），全国人大常委会公报 2021 年第 2 号第 261–270 页。[官方全文](https://www.stats.gov.cn/gk/tjfg/xgfxfg/202503/t20250310_1958918.html) |
| 法律援助法 | 2021-08-20 公布，主席令第九十三号，2022-01-01 施行 | 71 条，151 个正文块。北京市政府官方全文（`#mainText .view p`），全国人大常委会公报 2021 年第 6 号第 1149–1155 页。[官方全文](https://www.beijing.gov.cn/zhengce/zhengcefagui/qtwj/202504/t20250402_4053713.html) |

复核所用下载件的 SHA-256 如下。

- 行政处罚法官方 HTML：`802bbaa31be4af4eead7f39002d1888378b447a8d6f945d99a4bc930a6758101`。公报 PDF：`f751b15da816b032ebd9546b03482e0b5355cdc3dee5cceb572626390fd09549`。[吉林省政府信息公开平台所载公报扫描件](https://xxgk.jl.gov.cn/zcbm/fgw_97987/zcfg/202208/P020220809564267670220.pdf)
- 法律援助法官方 HTML：`d3da4a1777d7a842b897c2edada2a20999b9ceeeea5e64db80adbeaaac1548f6`。公报 PDF：`6732b6d99aba525805c929aa3184c205225fdd62afbf0049d7ab565a0b5781d8`。[NPC Observer所载公报扫描件](https://npcobserver.com/wp-content/uploads/2023/10/2021-Legal-Aid-Law_Gazette.pdf)

从官方全文正文容器提取非空段落，按条号分组，去掉首段的条号和条号后用于排版的空白，保留首段其余文字。另行核对目录及章、节标题。逐块去除边缘空白，以单个 LF 拼接正文块，末尾不加 LF，再以 UTF-8 计算 SHA-256。块内空白、标点和项号参与比对。镜像侧核对带条号的 Markdown 标题，正文以空行分块。清单的逐文件摘要仍覆盖整个文件，包括 `README.md`、`目录.md` 和条文文件原有的空白与换行。统一核验读取仓内目录即可重查版本登记和官方正文指纹。

---

## 三、新增法规与第三阶段批量流水线开发

本仓库现已同时支持**单部法规专题精雕**（5 步 Recipe）与**第三阶段自动化批量流水线及四轨纵深**（M3.1–M3.6）两条并行研发路径：

### 路径 A：单部法规或深度专题精雕（5 步 Recipe）

1. **收录权威原文**：在 `scripts/fetch_corpus.py`（或专项配置如 `scripts/civil_source_specs.json`）中注册新法律的权威来源、效力位阶（`norm_level`）、路径与生效日期，运行 `python scripts/fetch_corpus.py` 拉取文本并锁定 SHA-256。
2. **生成规范骨架**：在 `scripts/build_skeleton.py` 的 `MODULE_NAMES` 中添加映射并运行 `python scripts/build_skeleton.py`，自动生成条号连续性、括号配对、开放纹理统计及**分块 `allRefsOk_append` 交叉引用内核证明**（无需全局 `maxRecDepth`）。
3. **语义精装与边界定理（如适用）**：在 `CnLaw/Semantics/<Dept>/<Topic>/<Module>.lean` 中编写可执行模型、性质定理、发现的漏洞定理以及**经证明消除漏洞的修法草案补丁定理**：
   - **精确算术表达**：金额统一用整数“分”（`Nat`），继承/比例份额用正分母有理数，杜绝浮点误差；
   - **防御性校验与边界定理**：对返回 `Option` 的规则函数，须做好防御性输入校验（如类别隔离、零值拦截）并补充 `none` 分支与边界值的全称量化定理；
   - **反隐藏冲突铁律（No-Hiding Rule）与法律术语相对性（Legal Term Relativity）**：建模中遇法条冲突、边界真空、罚则倒挂或多重合法解释时，严禁通过添设原文之外的人工前提静默绕过，须如实建模（多解释情形使用 `CnLaw/Kernel/Interpretation.lean`）、证明反例或分歧定理并登记入缺陷队列；同一中文法律术语（如善意、占有、亲属、重大损失等）按具体法律与条款限定作用域，避免将异义概念混为单一全局类型（详见下文「反隐藏冲突、术语相对性与官方 Agent Skills 集成」）。
4. **分片映射与结构化报表（零全局热点冲突）**：将双语法条与定理映射写入 `docs/mapping/<dept>/` 与 `docs/en/mapping/<dept>/`（或对应部门分片文件），独立专题笔记放入 `docs/topics/<dept>/`（与 `docs/en/topics/<dept>/`），并在 `Main.lean` 按需追加算例输出；无需在专题 PR 中手改 `CnLaw.lean`、`CnLaw/AxiomAudit.lean` 或 `docs/{,en/}legal-mapping.md`。若存在经严格证明的漏洞或规则盲区，将其登记入 `scripts/build_skeleton.py` 的 `SEMANTIC_FAULTS` 并重跑 `python scripts/build_skeleton.py`。
5. **双语文档同步与全量核验**：
   - 新增研究发现与修法建议分别置于 `docs/findings-for-public.md`、`docs/amendment-proposals.md` 及英文版的 `<!-- phase:v0.3 -->` 分区；一、二期归档报告以 `v0.2.0` 标签为基准不可修改。
   - 不要在开发 PR 中混入 `site/public/` 图文公众报告；
   - 如修改了站点渲染的文档页面（`ROADMAP.md`、`CONTRIBUTING.md`、`developer-guide.md`、`maintainer-playbook.md`、`audit-log.md` 等），运行 `python scripts/build_site.py --exclude-phase3` 刷新对应 HTML；
   - 按第二节的全量验收流程安装 Z3 依赖，并在仓库根目录以本次变更的比较基线运行 `python scripts/verify_all.py --base "<base-ref>"`。

### 路径 B：第三阶段批量流水线开发约束（M3.1–M3.6）

- **专题 PR（零全局热点冲突）**：新增 `CnLaw/Semantics/<Dept>/...` 模块及分片映射（推荐写入 `docs/mapping/<dept>/<topic>.md` 与 `docs/en/mapping/<dept>/<topic>.md`，或对应的 `docs/mapping/<dept>.md`）即可，**无需**手工编辑 `CnLaw.lean`、`CnLaw/AxiomAudit.lean`、`docs/{,en/}legal-mapping.md`、`site/{,en/}research/phase-3.html`，也无需改写双语 README、STATUS 与门户首页的统计块。按第二节安装 Z3 依赖，并在仓库根目录以专题 PR 的比较基线运行 `python scripts/verify_all.py --base "<base-ref>"` 完成全量验收；合入 `main` 后，自动化流水线统一刷新全部自动生成文件。

面向全国性法律全集、行政法规与两高司法解释的自动化批量工程（详见 [`docs/ROADMAP.md`](ROADMAP.md)），须遵守四条架构红线：

1. **分片与增量构建**：批量生成的 Lean 骨架与规范模块须按法律部门分包、每文件约 100–120 条分片，并沿用 64 条分块零 `maxRecDepth` 证明，禁止单文件巨石膨胀。
2. **第 1 层零大模型确定性扫描**：目录对账（对接 `lexifina/china-law` 与全国人大官方目录）、全网跨法互引、废止/重编条号检测、法定定义抽取与《立法法》位阶校验必须完全由确定性 Python 脚本与 Lean 内核完成，可 100% 离线复现。
3. **第 2 层 `Norm` IR 三道 Fail-Closed 防幻觉门禁**：LLM 批量抽取的类型化规范必须记录模型/Prompt/Schema 版本，经确定性编译器转成 Lean 时严格校验**路径存在于第 1 层骨架、引文与官方原文逐字一致、引用目标存在于结构索引**，未通过项一律丢弃并输出统计，绝不允许未经校验的生成内容进入证明层。
4. **第 3 层案例与裁判文书校准边界**：引入司法解释、指导性案例、人民法院案例库与公开脱敏裁判文书时，仅用于反向校准法条建模（纠偏过严假设）与佐证实务分歧（“同案不同判”），不得将其改造为自动化个案裁判打分工具。

`OpenTextureTag` 记录解析器在原文中命中的显性裁量用语，可供法学复核。即使条文没有命中，具体案件仍可能需要判断某项补贴是否计入工资。建模时把这类认定作为输入，再证明给定认定后适用的规则与法律后果。模型使用的解释、事实前提及其范围应写入法条映射。

#### 全国语义对照排查的试跑与复核（M3.3）

`scripts/national_semantic_sweep.py` 的在线扫描会调用模型。使用固定镜像和仓库外的私有配置。完整扫描、试跑和离线渲染都须显式传入 `--out-dir`。输出和断点目录均须位于已发布报告目录之外。带 `--limit-units` 的局部试跑要用独立的空输出目录。每次试跑可指定新的输出位置，继续使用原断点目录。

```sh
python scripts/national_semantic_sweep.py --mirror "$MIRROR" --keys-file "$KEYS" --checkpoint-dir "$CACHE" --limit-units 2 --out-dir "$TRIAL"
python scripts/national_semantic_sweep.py --render-only --out-dir "$TRIAL"
```

初筛按请求内容、法源和模型配置复用断点。盲审还核对候选、算例和邻近条文。缺少请求依据的旧记录需要重算。合法的空发现计入完成，解析失败和无效裁断可在下次运行重试。报告的 `scope` 分列选中、双路完成和未完成的单元。只有一部法律的全部单元均经两路成功扫描时，才计为整部完成。

`quote_article` 标记引文所在条，`articles` 另含有关联的条号。插条保留后缀，无条号决定按正文核验。多处同文而无法唯一定位的引文单列排除。同条同类不足以认定两模型共识，可在 `evidence` 中逐路核对引文与算例。留存结果均待法学复核。离线渲染仅重建 Markdown，沿用原摘要证据，缺失的范围信息标为未记录。

离线重建已发布分册时，先把原来的 `summary.json` 与 `all_screened.jsonl` 复制到独立目录并将它指定为 `--out-dir`。脚本拒绝直接在已发布目录中离线重写分册。

#### 明文定义抽取（M3.2）

在仓库根目录运行 `python scripts/extract_definitions.py`，离线生成 UTF-8 JSON。脚本扫描语料清单 `corpora` 中的编号条文，识别款首“本法／本办法／本编等所称……是指／包括”的直接表述。每条记录保留款文、同款下解析到的项文、条款定位、源文件行号及语料版本。清单已登记的款级废止信息随记录输出，无编号批复列入 `skipped_unnumbered`。

例如，《公司法》第 2 条可定位到“公司”，《刑法》第 91 条保留“公共财产”定义下的三项列举。`same_term_candidates` 列出两份以上语料中同字形术语的位置，供后续人工比较。首版覆盖上述款首句式，跨条隐含定义与术语含义仍需结合原文核对。[《公司法》](../corpus/company_law.md) · [《刑法》总则](../corpus/criminal_law_general.md)

---

#### 离线反查条款引用（M3.2）

```sh
python scripts/citation_index.py consumer_protection_law 55 --paragraph 1
```

这条命令反查《消费者权益保护法》第 55 条第 1 款，返回《消费者权益保护法实施条例》第 49 条第 1、2 款及其在语料中的起始行（第 167、169 行）。结果为 UTF-8 JSON，包含来源语料 ID、条号、款号、仓库相对文件路径、款起始行，以及解析器保留的引文片段和诊断。若命中发生在款下的项，行号仍指向该款起始处。[来源语料](../corpus/consumer_protection_impl.md#L167-L169)

目标使用语料 ID。民法典各编仍用各自 ID，例如 `civil_code_general`，索引中的 `law_id` 为这些分编记录共同的 `civil_code`。《刑法》总则和《保险法》节录也保留各自的语料 ID，其法律 ID 分别为 `criminal_law` 和 `insurance_law`。增设条号使用 `基本号_后缀`，如 `criminal_law_general 37_1 --paragraph 1`。省略 `--paragraph` 时只匹配整条引用。无编号正文明示为 `unnumbered`，其 `paragraph` 表示正文分节序号。诊断中的 `missing` 表示无法定位的“前条”，款号 `0` 表示解析器保留的无效款号。

已入库目标没有入边时，返回 `known: true` 和空的 `references`。`known` 只描述查询地址是否入库。若解析器记录了范围外或未解析的目标，即使该地址未入库也可反查。目标既未入库也无引用记录，或参数格式错误时，命令报错并返回退出码 2。

`status` 保留解析状态（`resolved`、`external`、`unresolved`）。`source_historical` 和 `target_historical` 分别标明端点是否是登记的历史版本或登记废止的确切款。布尔值反映登记情况，目标无法确认时用 `null`。例如首款中的非法“前款”按解析器的诊断地址保留在第 1 款，但其 `target_historical` 为 `null`。整条查询不会继承某一款的废止标记。索引收录现行语料的已抽取引用，历史版本可按自己的语料 ID 查询已入库位置。新旧条号的承继、引用是否过时，仍须另行核对。

运行 `python scripts/build_skeleton.py` 生成 `reports/citation_index.json`，加上 `--check` 可对照磁盘内容。索引按目标地址分桶，沿用解析器去重口径，同一端点的不同诊断分别保留。

#### 批量核对司法解释的上位法登记与正文引用（M3.2）

```sh
python scripts/authority_evidence.py
```

命令离线校验语料 SHA-256，复用引用索引的抽取器，向标准输出写入 UTF-8 JSON。按语料 ID 排序的 `interpretations` 为清单 `corpora` 中每部司法解释保留一行。先看原始登记 `parent_law_id`、登记状态 `registration` 和对应快照 `parent`，再看 `citations` 中指向全国性法律的普通引用。

- `relation` 区分登记版本（`registered_edition`）、同法其他语料（`same_law_other_corpus`）、其他法律（`other_law`）与没有可比登记（`no_comparable_parent`）。例如 `civil_code_succession_interp1` 登记的是继承编，引用总则编时只共享法律 ID。`public_institution_service_reply` 有引用，登记仍为空。
- `source`、`target` 保留版本、摘要、条号、增设号、路径、文件和一基起始行。条号 0 代表无编号正文，空路径代表整条。`words` 为原文片段，`citation_line` 为该款中首次符合条件的引文行。同一对端点的不同引文分别保留。
- 只收录能从解释施行日的登记记录唯一对应到所收目标版本的条款。历史版本和其他位阶不参与比对。已登记废止的条款、解析失败、只能定位到较宽范围的项或目、紧邻引文的旧版标记及版本不明等情况列入 `excluded`。例如 `traffic_accident_interp1` 施行早于所收道路交通安全法版本，相关条号留待查证。

`review_reasons` 列出登记和引用的复核原因。空引用仅表示本次范围内未定位到符合条件的条款。即使登记与引用相符，`review` 仍为 `pending`。`unverified` 列出尚未核验的授权依据、机关与事项、程序与文号、发布与备案等材料。命令不执行 `CnLaw.Kernel.InterpretiveAuthority` 的授权判断，不能据此认定授权成立或越权。

---

### 单独编译合同编和《公司法》

第 463 至 988 条分为五个 Lean 文件，每片最多 120 条。运行 `lake build CnLaw.Generated.CivilCommercial.CivilCodeContracts.Part001` 可仅编译第一片及其依赖。运行 `lake build CnLaw.Generated.CivilCommercial.CivilCodeContracts` 可编译全部五片和原有汇总模块。既有调用仍可导入该汇总模块，通过同一命名空间 `CnLaw.Generated.CivilCodeContracts` 访问 `sec_463`、`sec_988` 和 `sections`。

《公司法》按第 1–120、121–240、241–266 条分为三片。`lake build CnLaw.Generated.CivilCommercial.CompanyLaw.Part001` 只构建第一片及其依赖，`lake build CnLaw.Generated.CivilCommercial.CompanyLaw` 构建三片和原有汇总模块。既有导入继续提供 `sec_1` 至 `sec_266`、`sections` 和 `statute`。第 120 条引用第 128 条，第 251 条引用第 40 条，均跨片。

在两个各自没有 `.lake/build` 的临时源码副本中分别运行以下命令，检查单片和汇总构建。

```sh
LAKE_ARTIFACT_CACHE=false lake -v build --no-cache CnLaw.Generated.CivilCommercial.CompanyLaw.Part001
LAKE_ARTIFACT_CACHE=false lake -v build --no-cache CnLaw.Generated.CivilCommercial.CompanyLaw
```

第一个副本的公司法产物应只有 `Part001.olean`，第二个副本应有三片及汇总模块的 `.olean`。记录第二个副本的 `.lake/build/lib/lean/CnLaw/Generated/CivilCommercial/` 下这四个文件的修改时间。在第二个副本的根目录运行以下命令，把语料中第 121 条前的空行移到首段后。条文文字保持原样，重新生成时只改变 Part002 中 `sec_121` 的 `lineNo`。比对日志与修改时间，确认 Part002 和汇总模块重建，其余两片复用。

```sh
python3 - <<'PY'
from pathlib import Path

path = Path("corpus/company_law.md")
lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
i = next(i for i, line in enumerate(lines) if line.startswith("第一百二十一条 "))
assert lines[i - 1] == lines[i + 1] == "\n"
lines[i - 1], lines[i] = lines[i], lines[i - 1]
path.write_bytes("".join(lines).encode("utf-8"))
PY
python3 scripts/build_skeleton.py
LAKE_ARTIFACT_CACHE=false lake -v build --no-cache CnLaw.Generated.CivilCommercial.CompanyLaw
```

`python3 scripts/build_skeleton.py --check` 同时核对内容和过期的生成片。去掉 `--check` 可重新生成，只重写内容发生变化的文件，并删除过期的生成片。合同编第 602 条跨片引用第 510 条。两部法律的条号连续性和引用证明仍按每组 64 项核验。

## 四、常见工程排障与约定

- **换行符**：Windows 下编辑后务必确保文件为 LF（`\n`）换行，避免触发 `--check` 失败或破坏 WSL 下的 `lean-toolchain`。
- **PowerShell 脚本片段**：在 PowerShell 中运行多行 Python 检查脚本时，请使用单引号 Here-String 管道（`@' ... '@ | python -`），避免双引号被 Shell 剥离。
- **GFM 原始 HTML 块**：在 Markdown 文件中，原始 HTML 块（如 `<table>...</table>` 及其后的 `<!-- contributors:end -->`）之后必须保留至少一个空行，后续 Markdown 列表才能被 GitHub 正常渲染。
- **动态贡献者墙**：网站所有内容页通过 `site/assets/app.js` 自动读取 `site/assets/contributors.json` 渲染页脚头像，新增贡献者时无须手改任何 HTML 文件。

## 五、自动搜索边界反例

在 Python 虚拟环境中运行以下命令。第一条安装固定版本的 Z3，第二条重新搜索并对照已提交的 Lean 定理，第三条由 Lean 内核验证定理。修改搜索模型后，运行 `python scripts/search_boundaries.py` 更新定理文件。

```sh
python -m pip install -r scripts/search-requirements.txt
python scripts/search_boundaries.py --check
lake build
```

《立法法》第 27、44、52 条的搜索条件是赞成票超过出席人数的一半，同时未超过全体人数的一半。约束另取至少三分之二出席且有反对或弃权者的情形。最小人数例是全体 4 人、出席 3 人、赞成 2 人，在线性的整数约束中可以复现，无须指定会议规模。示例检验表决分母。年终奖示例在所有非负整数分上搜索，多发一分钱会使单独计税模型的税后净额降低的输入共有六个。求解器每找到一个输入，就排除它并继续搜索；Lean 独立证明每一对输入的净额关系。法学复核时应保留“居民个人符合单独计税条件并选择该方式”的前提。[2023 年《立法法》](../corpus/legislation_law.md) · [财政部、税务总局公告 2023 年第 30 号第一项及附表](https://fgk.chinatax.gov.cn/zcfgk/c102416/c5211524/content.html)

两个跨条文算例沿用相同的复现命令，分别核验期满续延的例外和旧继承模型中的互斥推定。[规则、事实和核验结果](rule-pairs.md)

批量试点运行 `python scripts/search_boundaries.py --batch scripts/tests/fixtures/boundaries.json`。输入为非空 JSON 数组。沿用上文两项模型，按样例原样填写来源（表决用语料 SHA-256，奖金用公告网址）、单位和适用条件。`vote` 的 `domain` 是全体人数闭区间，按全体、出席、赞成的顺序取字典序最小见证。`bonus` 要求相邻两笔金额均在整数分闭区间内，返回最小的较低金额。重复键、非整数数字或无效文件会使命令失败。

标准输出按原顺序保留从零开始的索引和输入。结果为 `counterexample`（候选）、`no_counterexample`（仅该域与前提下无解）、`unknown`（求解未完成）或 `insufficient`（材料、条件或取值域不符）。批量模式不写 Lean 文件，候选仍需回放与法学复核。

## 离线核验候选规范

每行一个 JSON 对象组成一批待核规则。运行下列命令可以检查同一份输入，并把合格记录生成 Lean 文件。示例中的第1、2行通过，第3行将相邻款的“劳务关系”误作本款引文，第4行在2025年9月1日引用当日已废止的第32条第1款。程序保留两条合格记录，每条错误均报告原始行号、字段和原因。只要有拒绝项，两种输出模式的退出码都是 1。空批与全数通过返回 0。

```sh
python3 scripts/norm_batch.py scripts/tests/fixtures/norm_candidates.jsonl
python3 scripts/norm_batch.py scripts/tests/fixtures/norm_candidates.jsonl --emit lean > NormSample.lean
lake env lean NormSample.lean
```

| 输入 | 约定 |
| --- | --- |
| `schema`、`model`、`prompt` | 格式版本为 `cnlaw.norm.v1`，另两个字段记录模型与提示词版本。人工标注也应注明来源。 |
| `as_of` | ISO 公历日期。按该日核验文本效力。 |
| `source`、`refs` | 来源和每个引用均包含语料版本 `corpus`、锁定的 `sha256`、整数条号 `article`、可选增设号 `suffix` 与一基路径数组 `path`。空数组代表整条。 |
| `kind`、`who`、`what`、`quote` | 规范类型、主体、行为和指定节点内的连续逐字引文。空白、标点和款项位置均参与比对。 |
| 可选字段 | 字符串 `when`、`amt`、`scope`，字符串列表 `cond`、`exc`、`external_facts`。最后一项保留须由外部查明的事实。 |

程序先核对语料文件摘要，再依官方文本的实际条、款、项、目匹配引文。日期证据与 Lean 共用条款效力窗口。找不到更具体的条款规则时继承该版本的窗口，已登记的局部废止只影响自身和下级结构。完全缺少效力依据时报告 `unknown_validity`。 若宽范围引文只出现在已废止或尚未施行的下级条款，程序拒绝该引文。草案、未收录的法域和个案时际适用须另行判断。

Lean 输出保留逐项位置、引用、版本与外部事实，并生成对应的结构、时间窗口和 `Coverage.ok` 证明。现有 `Norm.refs` 只存条或款，完整的项、目路径另存于同条记录的 `targets`。通过项在 JSON 中标为 `semantic_review: pending`。规范类型、主体、行为与例外仍须法学复核。引用核验覆盖输入列出的目标，引用是否完整也由复核确认。完整核验会实际编译示例产物。[混合样本](../scripts/tests/fixtures/norm_candidates.jsonl)

### 按条核对并发抽取结果

第一条命令离线回放试点的 39 条规则，涉及 27 个不同法条。仅凭 JSONL 无法判断哪些请求缺少响应。第二条命令会调用模型，可能产生费用。运行前设置环境变量 `NORM_LLM_API_KEY`，可用 `NORM_LLM_BASE_URL` 和 `NORM_LLM_MODEL` 指定服务和模型。

```sh
python3 scripts/run_norm_llm_batch.py --validate-only results/norm_pilot/gemini_flash_pilot.jsonl
python3 scripts/run_norm_llm_batch.py --corpora income_tax_law --out-jsonl rows.jsonl --out-report report.json --emit-lean Batch.lean
```

每条规则须提供 `refs`，无引用时填 `[]`。入口仅为缺失的 `schema`、`model`、`prompt` 和 `as_of` 补入本次请求的元数据。在线报告的 `jobs` 按请求顺序列出条文，`lines` 指向输出 JSONL 中从 1 开始的行号。按行号查 `accepted` 或 `rejected`。编译器逐行核对请求的语料、SHA-256、条号、增设号（省略为 0）和日期。串条记录不进入 Lean。单条响应中合格的规则仍保留。

`job_counts` 将任务分为三类。非空且全部规则通过计为 `covered`，一条多规则只计一次。明确返回 `{"rules":[]}` 计为 `empty`。请求异常、响应格式错误或任一规则被拒计为 `failed`。没有规则行的失败可查任务的 `error`。`counts` 单独统计规则行。任一任务失败或整批无合格规则时退出码为 1。机械核验无法确认规则抽取是否完整或语义是否正确。

### 逐款核对已读标记

在 [Norm 内核](../CnLaw/Kernel/Norm.lean) 中，调用方用 `Coverage.worded` 列出目标顺序。`none` 代表整条，`some 0` 代表第一款。`Coverage.ok` 检查每条记录的条文 ID、位置和规则引用。`Coverage.complete` 只检查目标索引是否依次出现。两款位置齐全但第二款标为未读时，两项都能通过。

单独调用 `Coverage.readComplete` 即可核对已读覆盖。它要求 `ok` 通过，所有记录（包括未读占位）的 `Sec` 与账本完全一致（包括来源和行号），再按顺序匹配 `read = true` 的记录。可以跳过多余记录。重复目标每次都要匹配一条新的已读记录。空目标只检查记录合法性和快照一致性，空账本也能通过。

`Item.read` 默认为 `true`，未读占位须显式填 `false`。已读记录允许 `rules = []`。判定只核对给定清单和标记，无法确认实际阅读、目标清单或规则抽取是否完整，也无法判断法学正确性。可运行 `lake build CnLaw.Kernel.Norm` 核验 `Coverage.readComplete_examples` 中的两款算例。

---

## 六、反隐藏冲突、术语相对性与官方 Agent Skills 集成

### 1. 官方 Agent Skills 套件（`.agents/skills/`）

通过[三句话提示词](../CONTRIBUTING.md)或[入口技能](../.agents/skills/lean-cn-law-start/SKILL.md)启动。命令、路径或协作约定变化时同步相关技能，并按[技能试用表](../.agents/skills/README.md)复测。

- `python scripts/contribution_brief.py` 离线读取路线图里未完成的里程碑任务，复用按问题复核页面的去重数据。每类选一部法律，给出至多三个样本。跳过已复核、已认领且未重开的条目，优先回看异议。可加 `--focus 劳动` 按部门、标题或编号过滤本地样本。同一份输入用输出中的 `--seed` 重放同优先级选题。
- 加 `--live` 后用已有 GitHub 凭据只读查询开放 Issue、含 Draft 的 PR、Discussion 和 Project #1。每个来源分别报告扫描量和活跃条目或 `unavailable`。离线、缺权限或结果不全时认领状态未知。选题摘要不写入看板。认领前查原帖与回复、卡片正文、在审差异及近期合入情况。
- `python scripts/semantic_coverage.py --law-id cn_03_001 --articles 937 950` 逐条查民法典物业服务合同章的本地登记，列出每条对应的 Lean 路径和公开定理。省略 `--articles` 查全法，附加 `--json` 供脚本读取。两个端点都须是骨架中的在效条号，含首尾，增补条用 `17_1`，无条号正文用 `body`。同一法律同一条有多项证明只计一次。未登记时仍须查源码和在审 PR，认领状态另查 Project。参见[统计口径讨论](https://github.com/lean-cn-law/lean-cn-law/discussions/1842)。
- 把问题转成测试。前提争议对照两组假设，条文配对核对主体、触发条件和例外，金额检验等号和两侧，引用核对来源与目标版本。法源与模型分别核查，已有相关 PR 或讨论时优先沿原处推进。
- `--focus` 同时按标题筛选显示的 GitHub 条目。加 `--json` 可取全部活跃条目和元数据。历史改动请求可能已经解决。查重也要看已合入 PR 的评审，例如 `gh pr view 1730 -R lean-cn-law/lean-cn-law --json reviews,comments,files`。

[批量法学备料](review/README.md)复用同一问题队列。在以下两条命令之间，让已授权的法学 AI、MCP 或知识库按题目返回含 `id`、`key`、`assessment`、`reason`、`sources` 的 JSONL。用[复核试点](https://lean-cn-law.com/pilot.html)导入生成的 `notes.json`，逐题核对。工具备料与本人判断分开保存。

```sh
python scripts/review_exchange.py export --focus 劳动合同法 --limit 3 -o build/questions.jsonl
python scripts/review_exchange.py import build/questions.jsonl build/results.jsonl --tool "示例工具 2026-12-13" -o build/notes.json
```

### 2. 反隐藏冲突铁律（The No-Hiding Rule）

在正面形式化一部法律或某一章节时，开发者经常会遇到原法条本身存在的边界缺口、数值断崖、罚则上限倒挂、表决死锁、失效旧法引用或多重合法解释分歧。**严禁为了凑出“全部通过的漂亮正面定理”而静默修补条文缺陷**（例如擅自添加原文未规定的前置条件、过滤掉触发倒挂的区间或弱化定理结论）：

1. **如实编码原文**：按现行有效逐字原文忠实构建可执行函数；若存在文义、体系、目的等多重可接受解释，使用 [`CnLaw/Kernel/Interpretation.lean`](../CnLaw/Kernel/Interpretation.lean) 将各候选分支连同法源依据并列建模。
2. **显性证出冲突**：编写非平凡的反例定理或分歧定理（严禁 `True`、`1 = 1` 或在假设中循环预设矛盾的假定理），明确给出触发冲突的具体输入 WITNESS。
3. **接入待复核清单**：将该项同步登记入 `SEMANTIC_FAULTS`（或分片映射与对应部门 `legal-review` 队列），并可另附消除瑕疵的候选修法补丁定理，交由法学复核者按 `legislativeDefect`（立法技术瑕疵）/ `interpretiveGap`（待补解释空白）/ `constructiveLeave`（立法有意留白）诚实定性。

### 3. 法律术语相对性（Legal Term Relativity，致谢余昊迪）

正如社区讨论与 M3.2 法定定义抽取（`python scripts/extract_definitions.py`）反复印证的，同一中文法律术语在不同部门法、不同单行法甚至同一法典不同编章中往往具有不同外延与构成要件（例如「善意」「占有」「亲属」「近亲属」「重大损失」「经营者」「行政行为」「内水」「船舶」等）：

- **按法、按条限定作用域**：除非制定法明文规定转致适用另一部法律的定义，每个法律概念的类型或谓词均须定义在对应法律/专题命名空间下（并在映射表注明定义条号与施行版本），严禁跨法混用同一全局类型；
- **通用原语边界**：仅将与具体实体法语义无关的基础结构（精确金额、有理数份额、公历日期与效力窗口、规范位阶、多解释框架）抽象至 `CnLaw/Kernel/` 或 `CnLaw/Semantics/Shared/`。

---

## 七、公有领域司法解释与指导性案例合规核验入库流程（M3.5）

M3.5 推进两高司法解释深度可执行建模与指导性案例回放校准时，若开发者本地配置了已被 `.gitignore` 隔离的 `local_refs/` 参考库，须严格执行**公有领域分流核验 + 商业出版物防火墙**流程：

1. **只从公有领域目录取源（`local_refs/public_domain/`）**：
   - 司法解释：`local_refs/public_domain/judicial_interpretations/latest_or_standalone/`（并对照 `superseded_historical_editions/` 核验修订、局部废止与时间效力衔接）；
   - 指导性案例与官方典型案例：`local_refs/public_domain/guiding_cases/` 下的 `spc/`（最高法指导性案例）、`spp/`（最高检指导性案例）与 `moj_administrative_reconsideration/`（司法部行政复议典型案例）。
2. **独立官方交叉核验与版本边界锁定**：
   - 将拟入库文本与最高人民法院公报/官网、最高人民检察院官网或国家法律法规数据库交叉核对文号（如 `法释〔2020〕15号`）、公布日、施行日及后续修改/局部废止决定（如某款已被后续解释废止的，须在 `fetch_corpus.py` 登记 `ParagraphRepeal`）；
   - 在 `scripts/fetch_corpus.py` 或 `scripts/civil_source_specs.json` 登记来源元数据与官方正文指纹（`expected_text_sha256`），运行 `fetch_corpus.py` 与 `build_skeleton.py` 锁定 `corpus/manifest.json` 的 SHA-256。
3. **可执行建模与判例回放校验**：
   - 将核心规则写入 `CnLaw/Semantics/<Dept>/<Topic>/` 并与主法条文联动验证（直接检出“主法留白但解释已填补”或“跨解释口径冲突”）；
   - 将指导性案例的核心事实与裁判要旨转化为所属 `CnLaw/Semantics/`、`CnLaw/Examples/` 或 `CnLawNormVerify/` 模块中的可执行校准与回归证明（历史 `scripts/judgments/*.lean` 仅保留既有回归并允许删除式迁出，CI 增量门禁拒绝在 `scripts/` 下新增或改写 `.lean` 文件，详见 [`scripts/README.md`](../scripts/README.md)），用于反向校准法条模型与佐证实务分歧，绝不将其改造成个案裁判打分器。
4. **严禁商业出版物污染公开仓库（绝对红线）**：
   - `local_refs/commercial_books_local_only/` 中的商业出版社专著（如出版《理解与适用》丛书、年度案例汇编、学者评析）仅可作为研究者**线下排除模型假阳性**的辅助参考；
   - **严禁**将任何受著作权保护的商业专著文件、OCR 文本或摘录片段提交至 `corpus/`、Lean 注释、Markdown 文档、Issue 评论或 PR 正文（详见 [`NOTICE`](../NOTICE) 与 [`GOVERNANCE.md`](../GOVERNANCE.md)）。

---

## 八、GitHub Projects CLI 认领与 PR 状态同步

> 本节吸收社区实践（见 [#1685](https://github.com/lean-cn-law/lean-cn-law/issues/1685)），提供完整的命令行查重、认领与 PR 状态回填流程。

在同一 Bash 会话中分段运行。需要 `gh`、`awk` 和指向项目主仓的 `upstream`。先运行 `git fetch upstream main`。任一步报错或结果不完整时先停止并核实，特别是写入超时后应先查原卡。

### 1. 只读检查与查重

```bash
repo=lean-cn-law/lean-cn-law
owner=lean-cn-law
gh auth status
identity=$(gh api graphql -f query='{viewer{id login} organization(login:"lean-cn-law"){
  projectV2(number:1){id viewerCanUpdate items{totalCount}}}}' \
  --jq '.data | .organization.projectV2 as $p |
        [.viewer.id,.viewer.login,$p.id,$p.viewerCanUpdate,$p.items.totalCount] | @tsv')
read -r user login project writable count <<< "$identity"
echo "$login $project writable=$writable items=$count"
gh project field-list 1 --owner "$owner" --format json
gh project item-list 1 --owner "$owner" --limit 1000 --format json \
  --jq '{totalCount, fetched:(.items|length), items:.items}'
read -rp 'Topic keyword: ' keyword
gh search issues "$keyword" --repo "$repo" --include-prs
git grep -n -F -e "$keyword" upstream/main --
```

核对账号和项目。缺少 OAuth 范围时可执行 `gh auth refresh -h github.com -s project` 后重查。若 `writable` 仍非 `true`，请联系维护者授予看板权限。确认 `fetched` 与 `totalCount` 及项目总数一致，超出时提高 `--limit` 让 CLI 继续分页。对照置顶公告、相关 Discussions、历史 Issue 和 PR，按范围、模块、法条及同义词查重，查看维护者最新回复。结果截断或条目不可见时，不能据此判定无人认领。

### 2. 认领并回读

优先复用可认领的原卡。核对当前负责人、状态和范围后，正式 Issue 可用 `gh issue edit "$number" -R "$repo" --add-assignee @me`，未指派的草稿可用 `updateProjectV2DraftIssue` 设置 `draftIssueId` 与 `assigneeIds: [$user]`。不要覆盖他人指派或接管在审任务。复用时跳过下面的新建操作。

**仅在没有对应卡片时执行一次。** 将认领人、范围、排除项、验收用例、交付物及分支写入本地 `claim.md`，确认内容可公开。此命令在看板创建草稿并指派给自己，不会开仓库 Issue。

```bash
read -rp 'Title: ' title
[[ "$writable" == true && -n "$title" && -s claim.md ]] &&
gh api graphql -f project="$project" -f user="$user" -f title="$title" \
  -F body=@claim.md -f query='
  mutation($project:ID!, $user:ID!, $title:String!, $body:String!){
    addProjectV2DraftIssue(input:{projectId:$project, assigneeIds:[$user],
      title:$title, body:$body}){
      projectItem{id fullDatabaseId content{... on DraftIssue{id title}}}
    }
  }'
```

记下条目 `id`（字段编辑）、`content.id`（草稿标题和正文）及 `fullDatabaseId`（看板链接）。下面以工程任务为例。其他任务按实际情况改用 `Legal Review`、`Defect Proof` 或 `Statute Batch`，并按需设置 `Skill Track`（如 `Lean Engineering`、`Legal Review`、`Cross-Disciplinary`、`Domain Lead`）及 `Department`（如 `set_choice Department '民法商法'`）。选项按看板原名匹配。部分成功时只补缺失字段，不重建卡片。

```bash
read -rp 'Project item ID: ' item
set_choice() {
  local field option
  read -r field option < <(gh project field-list 1 --owner "$owner" --format json \
    --jq '.fields[] | select(.options) | . as $f | .options[] |
          [$f.name,.name,$f.id,.id] | @tsv' |
    awk -F '\t' -v f="$1" -v v="$2" '$1==f && $2==v {print $3,$4}') || return 1
  gh project item-edit --project-id "$project" --id "$item" \
    --field-id "$field" --single-select-option-id "$option"
}
set_choice Track 'Kernel & Infra' && set_choice Status 'In Progress / 进行中'
```

```bash
check_card() {
  gh api graphql -f item="$item" -f query='
    query($item:ID!){node(id:$item){... on ProjectV2Item{
      id fullDatabaseId project{id} isArchived
      content{
        __typename
        ... on DraftIssue{id title body assignees(first:20){nodes{login}}}
        ... on Issue{id title url assignees(first:20){nodes{login}}}
      }
      fieldValues(first:50){nodes{... on ProjectV2ItemFieldSingleSelectValue{
        field{... on ProjectV2SingleSelectField{name}} name
      }}}
    }}}' --jq '.data.node'
}
check_card
```

开工前核对项目、未归档状态、标题、范围、负责人、赛道、部门及状态。将 `https://github.com/orgs/lean-cn-law/projects/1/views/1?pane=issue&itemId=<fullDatabaseId>` 中的占位符替换为数字，保存链接并写入 PR 正文。

### 3. 提交 PR 后同步

```bash
read -rp 'PR number: ' pr
gh pr view "$pr" -R "$repo" --json number,url,state,isDraft,headRefName,headRefOid,mergeable,statusCheckRollup,body
check_card
```

- 正式 Issue 可用 `gh issue view "$number" -R "$repo" --json closedByPullRequestsReferences` 核对关闭关系。仅当 PR 应当关闭该 Issue 时使用 `Closes #编号`。
- 草稿卡的正文链接不会填入原生 **Linked pull requests** 列，把 PR 从 Draft 改为 Ready 也不会改变草稿卡类型。保留草稿，建议在标题前放一个 PR 编号。复制最新完整正文到 `updated.md`，保留原始范围，更新同一进度段的 PR 链接、分支、完整 HEAD、核验、审查和 CI 结果。确认卡片未被他人修改后，仅对草稿执行下段命令。

```bash
read -rp 'DraftIssue content ID: ' draft
read -rp 'Original title without PR prefix: ' original
[[ -n "$original" && "$pr" =~ ^[1-9][0-9]*$ && -s updated.md ]] &&
gh project item-edit --id "$draft" --title "[PR #$pr] $original" --body "$(cat updated.md)"
check_card
```

跟进时重查 PR 和卡片，核对编号、双向链接与最新提交。进入法学复核阶段可执行 `set_choice Status 'Legal Review / 待法学复核'`，其余审阅期间保持 `In Progress / 进行中`。合入后仍有法学问题时保留待复核。只有代码已合入且验收和复核事项都已处理，才执行 `set_choice Status 'Done / 已完成'` 并调用 `check_card` 回读；关闭未合入时先核实原因。

### 法律专题审查导航示例

在 PR 摘要中保留独立审查提醒，先提出中性问题，再用表格定位证据。非法律专题可删除整个导航区块。

#### 单场景可用三列

收回价值比欠款总额多一分钱时，返还请求有何变化？

新增融资租赁模型，适用 2021 年 1 月 1 日起施行的《民法典》。[PR #1795 摘要中的原卡 339656536](https://github.com/lean-cn-law/lean-cn-law/pull/1795) · [登记分片](https://github.com/lean-cn-law/lean-cn-law/blob/6ac5c9fe12a8e1703c059efb00c9cb8fa0e02cb9/data/semantic_coverage/finance-lease-residual.json) · [中文映射](https://github.com/lean-cn-law/lean-cn-law/blob/6ac5c9fe12a8e1703c059efb00c9cb8fa0e02cb9/docs/mapping/civil-commercial/finance-lease-residual.md) · [英文映射](https://github.com/lean-cn-law/lean-cn-law/blob/6ac5c9fe12a8e1703c059efb00c9cb8fa0e02cb9/docs/en/mapping/civil-commercial/finance-lease-residual.md)

| 官方法源 | 关键边界 | Lean 证明 |
| --- | --- | --- |
| [第758条第1款](https://www.court.gov.cn/zixun/xiangqing/233181.html) | 其他要件成立时，收回价值恰好抵清欠租及其他费用与多出一分钱，差额如何变化？ | [等值](https://github.com/lean-cn-law/lean-cn-law/blob/6ac5c9fe12a8e1703c059efb00c9cb8fa0e02cb9/CnLaw/Semantics/CivilCommercial/Contracts/FinanceLeaseResidual.lean#L137) · [超一分](https://github.com/lean-cn-law/lean-cn-law/blob/6ac5c9fe12a8e1703c059efb00c9cb8fa0e02cb9/CnLaw/Semantics/CivilCommercial/Contracts/FinanceLeaseResidual.lean#L144) |

第一款的比较以约定期满归承租人、已付大部分租金、无力支付余租且出租人因此解除并收回为前提。模型未设定“大部分”的比例或合理补偿金额。

#### 一项任务覆盖多个场景

[PR #1800](https://github.com/lean-cn-law/lean-cn-law/pull/1800) 用一张原卡（见摘要中的 339664205）覆盖委托合同的四个场景。认领时可按下例写明范围和验收标准，审查时沿用场景编号。

- 范围 · 2021 年 1 月 1 日起施行的《民法典》第 929、930 条，核验委托双方的损失请求及越权责任。
- 验收 · A1 至 A4 逐项提供可执行模型、全称证明及边界算例，关联[登记分片](https://github.com/lean-cn-law/lean-cn-law/blob/5a85823cc893db14f7f7e5ec710d5d7b0f63d77c/data/semantic_coverage/mandate-loss.json)、[中文映射](https://github.com/lean-cn-law/lean-cn-law/blob/5a85823cc893db14f7f7e5ec710d5d7b0f63d77c/docs/mapping/civil-commercial/mandate-loss.md)和[英文映射](https://github.com/lean-cn-law/lean-cn-law/blob/5a85823cc893db14f7f7e5ec710d5d7b0f63d77c/docs/en/mapping/civil-commercial/mandate-loss.md)。

| 官方法源 | 验证场景 | 关键边界 | Lean 模型与证明 |
| --- | --- | --- | --- |
| [第929条第1款](https://www.court.gov.cn/zixun/xiangqing/233181.html) | A1 · 有偿委托 | 固定损失与因果关系，普通过失是否足够？ | [切换有偿性](https://github.com/lean-cn-law/lean-cn-law/blob/5a85823cc893db14f7f7e5ec710d5d7b0f63d77c/CnLaw/Semantics/CivilCommercial/Contracts/MandateLoss.lean#L370) |
| [第929条第1款](https://www.court.gov.cn/zixun/xiangqing/233181.html) | A2 · 无偿委托 | 普通过失与重大过失、故意有何区别？ | [过错门槛](https://github.com/lean-cn-law/lean-cn-law/blob/5a85823cc893db14f7f7e5ec710d5d7b0f63d77c/CnLaw/Semantics/CivilCommercial/Contracts/MandateLoss.lean#L129) |
| [第929条第2款](https://www.court.gov.cn/zixun/xiangqing/233181.html) | A3 · 超越权限 | 越权行为未造成委托人损失时如何处理？ | [反例](https://github.com/lean-cn-law/lean-cn-law/blob/5a85823cc893db14f7f7e5ec710d5d7b0f63d77c/CnLaw/Semantics/CivilCommercial/Contracts/MandateLoss.lean#L401) |
| [第930条](https://www.court.gov.cn/zixun/xiangqing/233181.html) | A4 · 受托人损失 | 处理委托事务时，损失事由能否归责于受托人？ | [请求条件](https://github.com/lean-cn-law/lean-cn-law/blob/5a85823cc893db14f7f7e5ec710d5d7b0f63d77c/CnLaw/Semantics/CivilCommercial/Contracts/MandateLoss.lean#L271) |

#### 多项任务合并提交

各任务保留原卡、范围和验收标准，按共同法律问题合入一个 PR。例如任务 A 覆盖 A1、A2，任务 B 覆盖 B1，在批量任务索引中每张原卡各占一行，用相同编号对应四列表格。逐场景注明验收结果及未验项，逐卡链接登记分片与双语映射，并在每张卡上回填同一 PR。独立缺陷或复杂跨法争议可单独提交或采用 Stacked PR，说明拆分理由与依赖关系。

区分法条原文、建模选择与证明范围。若存在解释分歧，关联反例或分歧定理和复核记录。仅折叠长日志，风险保持可见。每次推送后用最新完整提交 SHA 更新证明链接，核对行号、看板反链、表格与复选框。

---

## 延伸阅读：通用内核与 NormVerify 深度架构

关于精确有理数/按比例分配/多顺位清偿瀑布内核（`CnLaw/Kernel/Allocation.lean`）、法源与解释绑定属性（`@[legal_model]`）、统一版别与文本效力增量迁移以及 `NormVerify` 诊断、阻塞与人工批准暂缓机制的完整工程规范，请按需查阅 [**《语料版本、内核原语与 NormVerify 架构参考》**](corpus-and-kernel-internals.md)。
