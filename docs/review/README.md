# 按问题参与法学复核：使用说明与维护手册

> **读者分流**：
> - **法学研究者、律师与零代码复核者**：只需阅读**第一、二节**即可三分钟直接上手网页复核（无需安装软件或看代码）。
> - **协作者、法学 AI / MCP 批量备料用户与维护者**：请按需阅读**第三节起与附录**（命令行批量导出/导入、多争点 JSONL 校验、跨版本快照比较与复核事件入账）。
>
> **在线入口**：[按问题复核法条（`review.html`）](https://lean-cn-law.com/review.html) · [三题一轮复核试点（`pilot.html`）](https://lean-cn-law.com/pilot.html) · [《疑似漏洞复核中心》（去重总清单）](https://lean-cn-law.com/defects/index.html)  
> **延伸阅读**：[三个可重算的复核示例](examples.md)（[English](../en/review/examples.md)） · [社区讨论 #1023](https://github.com/lean-cn-law/lean-cn-law/discussions/1023#discussioncomment-20350745)

---

**实务检索入口** · [让自己的 Agent 认领证据检索](practice.md) · [30 条试验记录](../../reports/practice-review/README.md)

## 一、为什么做一个“按问题复核”页面？

面对数百条机器筛出的法条线索，很多法律实务者和研究者第一次打开台账时，往往不知道该从哪一条入手。**按问题复核页面**（`review.html` 与 `pilot.html`）把待核对的任务按四种日常法学判断拆开，让您无需懂任何代码，三分钟就能上手核对一条规定：

- **原文支持结论吗？** 对照官方条文原文与触发情形，核查机器推导是否遗漏了适用前提、但书例外或现行司法解释。
- **两条规定冲突吗？** 并排阅读两条规定的主体、行为与时间前提，判断二者是“义务与违约/违法后果”“一般规定与例外”，还是在同一情形下确实存在冲突。
- **计算结果合理吗？** 核对金额单位、上下限与临界点，检查边界算例的各个假设在现行法下能否同时成立。
- **名称和引用对吗？** 核对机构名称、术语定义以及跨法条号引用是否与现行有效版本一致。

> **口径提示**：页面上方显示的数字是**按问题归类的待核对任务数**，不等同于已认定或疑似法律漏洞总数。其中「两条规定冲突吗？」收纳了总清单之外补充的 2,079 组规范配对核对任务（含同条不同款），「名称和引用对吗？」另包含 534 项行政法规文本与引用检查；完整的跨来源合并去重总清单请以 [《疑似漏洞复核中心》](https://lean-cn-law.com/defects/index.html) 为准。

---

## 二、如何三分钟完成一轮复核？

1. **直接试手**：在 [复核中心](https://lean-cn-law.com/defects/index.html) 或 [问题索引页](https://lean-cn-law.com/review.html) 点击 **「抽三题试试」**，页面会从八大法律部门的对照样本中为您挑出待核题目；也可以在索引页按部门、材料类型或关键词自由筛选。
2. **核对原文并写下依据**：展开条目核对官方原文与适用前提，勾选您的判断并写明具体条号、法规版本和理由，点击 **「记下这一题」** 即可点亮一枚进度印记（每三题完成一轮，换题与重复编辑不计次数）。
3. **保存与公开反馈**：
   - 您的笔记正文只在当前页面的内存中保留。离开前请点 **「导出我的记录」** 保存为 JSON 文件。浏览器只持久保存已见和已完成的材料标识，个人记录不会自动上传。
   - **请保留导出的原文件。** 导入时按主编号核对，跳过社区已复核、找不到或仅匹配别名的题目。语料版本不同则拒绝整份文件，保留页面现有记录。
   - 同一语料版本下，若导入文件含材料标识一致的记录，这批记录会替换页面中的当前答案和草稿。有未导出的编辑时，页面会先请您确认。只导入材料标识已变化的历史记录会保留当前答案和草稿。
   - 在同一页面连续导入多个文件，可从「回看我的记录」查看同一题的多份历史记录。旧判断、意见和 AI 备料只供参照，不计进度，不会填入新回答、复制给协作者或随新记录导出。刷新或离开页面后，需从原文件重新导入历史记录。
   - 只想说一句时，写下疑问后点「复制给协作者」，把带题号、链接和原话的文字发给邀请人或[社区邮箱](mailto:hello@lean-cn-law.com)。无需勾选或注册 GitHub。个人意见、转交范围和署名由本人确认。也可选择判断并写明依据，点「复制意见」自行贴回原帖。
   - **想先查资料**可点「复制给 AI 备料」。复制内容只包含公开题目和依据，交给自己的助手即可。请它对照条文和例外，找出只需改变一个事实就会影响结论的地方。例子里的引文和解释仍需回到官方来源核对。

---

## 三、进阶：协作者与法学 AI / MCP 批量备料及多争点校验

> **零代码法学复核者可跳过本节**：以下内容面向希望接入自有法学 AI / MCP / 知识库批量准备复核资料，或需要按单题多个争点做 JSONL 校验的协作者与工具维护者。

### 用法学 AI、MCP 或知识库批量备料

直接告诉助手“我关注劳动合同法。请从待复核题里先拿三题，用我接好的知识库核对，分别找支持和反对的依据。相同争点合并问我，判断由我逐题给。”助手或协作者按下面的步骤准备。你只需在[复核试点](https://lean-cn-law.com/pilot.html)点「导入记录」，打开收到的 `notes.json`。逐题查看「AI 备料」，写自己的判断。离开页面前请导出记录。

```sh
python scripts/review_exchange.py export --focus 劳动合同法 --limit 3 -o build/questions.jsonl
python scripts/review_exchange.py import build/questions.jsonl build/results.jsonl --tool "示例工具 2026-12-13" -o build/notes.json
```

1. **第一条命令导出问题。** 在同一版仓库中按 `--offset 3` 继续取题。可用 `--kind premises`、`pairs`、`arithmetic` 或 `references` 限定题型。题目保留原始编号、材料版本、合并来源和异议。链接可能指向报告、语料镜像或模型，不能据此推定现行效力。先核对原帖及认领情况。
2. **两条命令之间，由助手调用已授权的工具。** 脚本仅处理本地文件。用法名、条款、适用时点检索，按版本复用检索结果。对照配套规范、过渡条款和例外。把结果保存为 UTF-8 的 `build/results.jsonl`，每题一行，只含下列五个字段。

```json
{"id":"<id>","key":"<key>","assessment":"unknown","reason":"请核对例外条款在该日期是否生效。","sources":[]}
```

原样复制题目的 `id` 和 `key`，从该题 `choices` 取一个键作 `assessment`。在 `reason` 写建议、相反依据或待问的问题。`sources` 是可公开的依据列表，每项写法名、条款、版本及官方出处。缺依据用 `unknown` 和空列表。商业库仅用于检索定位，返回公开原文的位置。案情、账号、密钥和付费内容留在本地。

3. **第二条命令核对后生成本地备料。** 替换工具名与日期，每次使用新输出文件。允许乱序，重复、漏题、错题、材料或状态变化会报错。重新取题后只重查变动项，按同批编号配齐。单题备料上限 10,000 个 UTF-16 单元，整份文件上限 5 MB。脚本检查题目和格式，法源真伪与适用性仍需逐项核实。工具意见只进入 `preparation`，不会勾选答案、生成署名或更新台账。

### 一道题有多个争点时，如何分别核对？

[English](../en/review/points.md)

第 97 条演示题把两个问题放在了一起。按月模型能否确定满一年节点的具体日期？补签期限能否确定二倍工资的起算日？复核者可以只答其中一个，另一项保持未答。整题判断不会拆成两份争点意见。

在仓库根目录运行以下离线示例。清单标明演示用途，意见均为模拟记录，不能当作模型实测、律师意见或法律结论。

```sh
python scripts/review_points.py scripts/tests/fixtures/review_points/points.json scripts/tests/fixtures/review_points/records.jsonl --allow-demo
```

[争点清单](../../scripts/tests/fixtures/review_points/points.json)包含两个争点。[记录](../../scripts/tests/fixtures/review_points/records.jsonl)包含三条模型记录和两条人工修订，共四条修订链。其中一名模拟复核者对同一争点改判一次。两个争点都有记录，只有一个收到人工判断。校验结果只报告覆盖和修订数量，不计票、不写入台账。整题的五字段 `results.jsonl` 和试点页面保持原有用法。

**准备自己的争点清单**　由出题方从当前可领取的题包复制 `id`、`key` 和 `edition`，使用 `review-points/1`，将 `demo` 设为 `false`。一份清单只对应一题，交接时由接收方保管可信版本。每个争点填写题内唯一的 `id`、问题 `prompt` 和至少一处 `anchors` 选区。争点沿用原题的选项，提问时要明确选项针对的命题。例如「原文不支持」只针对该争点中待核对的说法。

- `field` 取原题的 `quote`、`headline`、`example`、`summary` 或 `objection`。从该字段第 0 个 Unicode 码点起计，`start` 指向原样截取的 `quote` 首字。浏览器中可用 `Array.from(text)` 按码点定位。题面、算例和异议各自保留来源，选区匹配只能证明题内定位正确。双侧对照题可用 `sides[0].quote` 和 `sides[1].quote` 分别定位第一侧和第二侧的引文，偏移从各自的引文开头计算。即使两侧文字相同，也要按侧标明。外部法条须另行核对。
- 每个争点的 `point_key` 是完整争点对象经 `build_review.canonical` 序列化后的 UTF-8 SHA-256。可用以下命令列出各争点的键。改写问题或移动选区后，需要重新核对相应记录。题包换版时重新导出核对，勿仅替换旧记录的键。原题已不可领取时，校验器会拒绝该清单，历史演示请在对应提交上复现。

```sh
python scripts/review_points.py scripts/tests/fixtures/review_points/points.json --list-keys --allow-demo
```

**提交给校验器的记录**　使用 UTF-8 JSONL，每行一条 `review-point-record/1`，字段以样例为准。复制清单的题号、题版、语料版本和演示标志，填入 `point_id` 和 `point_key`。争点 ID 与参与者代号 `actor` 使用 1 至 64 个 ASCII 字母、数字、点、下划线或连字符，以字母或数字开头。

- `kind` 区分 `model` 与 `human`。仅模型记录附带 `model`、`snapshot`（未知填 `null`）和 `prompt_version`。参与者与模型信息均为自报，摘要不验证身份、独立性或来源真伪。
- `assessment` 从原题 `choices` 取值，`reason` 写可公开的依据、反例、异议或待补材料，`sources` 列出可核对的出处。缺少依据时选 `unknown`，允许空列表。不得填写私密案情、凭据或未公开推理过程。
- `round` 为正整数。同一争点、身份类别、参与者和轮次内，`revision` 按文件顺序从 1 连续递增，不同修订链可交错。保留历次修订，不覆盖原行。

校验自己的文件时去掉 `--allow-demo`。即使带此参数，清单与记录的演示标志也须一致。出现错版、错引、重复或跳号时命令以非零状态退出，按提示核对清单或记录行后重试。

---

### 哪些变化需要重新核对？

统一账本的题目保留原编号，个人完成标记改为绑定主、次来源的材料，包括语料版本、已提供的施行日、引文、情形、异议、合并来源、证明文件和定理。全国法律和行政法规的 Z3 题目也核对施行日。各来源明确列出的支持定理分别核对，勘误指定的首个证明单独识别。辅助定理换序、报告或证明行号移动不会改变标记。模型修订或明确重开仍会要求重新核对。命令行备料另行核对整份导出题包，即使只移动了行号，也可能需要重新导出。

首次使用新版时，统一账本旧标记没有足够信息确认当时的证明依据，原已记录的题目可能再次出现。补充的规范配对和行政法规静态检查沿用原标识。网页只比较已列出的材料，无法从同名定理判断其前提或所依赖的定义是否改变，维护者可用下文的离线检查进一步核对。

有些合并来源没有独立展示卡，材料标识只记录其编号和证明关联。例如，题目 `e0120b2694c9` 的次来源 `1ef86e766bb8` 若仅修改 `ExportControlFineJump.lean` 注释中的引文，页面标记不会变化。这类改动仍需人工核对原文件。

## 四、社区复核意见如何进入公开台账？

页面与《疑似漏洞复核中心》共用同一套去重账本与公开复核历史，确保同一问题在多份材料中出现时不会重复打扰复核者：

- **自动分流状态**：已在台账中确认、有正式处置、登记了独立法学复核或已获维护者采纳的条目，会自动归入 **「社区已复核」**；已有公开认领的待核项单列在 **「有人认领」**，不再进入默认自动出题队列。再次访问时，新发现、需要重审（`reopened`）及高优先级条目会排在前面；在线访问期间若检测到站点清单更新，页面顶部会提示刷新。
- **证明范围勘误**：原筛查或索引概括超过定理范围时，在 [proof-scope.jsonl](proof-scope.jsonl) 用候选编号和原定理全名定位，写明同文件内支持更正的定理（`proof`）、复核问题与准确摘要。在专题 PR 中运行 `python scripts/review_ledger.py` 与 `python scripts/verify_all.py --base "<base-ref>"` 核验（勿在专题 PR 中提交全局热点 `results/unified_defects_ledger.json` 或 `site/assets/defects_ledger.json`，合并后由 `sync-status.yml` 自动重算并同步站点展示；本地预览可另行试跑 `build_defect_ledger.py` 与 `build_site.py` 后丢弃热点改动）。原扫描材料与公开复核状态保留，另按下列流程处理法律意见。
- **全国语义体检事件**：认领、意见、异议、模型修订与复核处置统一按 [维护手册](../maintainer-playbook.md) 登记在 `results/national_300_semantic_audit/review_events.jsonl`。
- **对照样本与专题复核事件**：可在 `docs/review/links/` 下新增按日期命名的 JSONL 分片（按文件名和行号顺序追加，使用完整记录 ID 及仓库内公开相对路径），支持以下事件类型：
  - `work`（专题工作）、`opinion`（社区意见）、`self`（作者自查）；
  - `independent`（独立法学复核者的公开判断）、`adopted`（维护者在独立复核后明确采纳）、`reopened`（出现新证据需要重审）——这三类必须写明 `reviewer`、`reason`（含法源、版本、条件与理由）及 `edition`（语料镜像完整提交号），合入前由维护者核实身份、独立性、依据与范围；语料换版后需重新确认，不得静默沿用。
- **隐私边界**：公开台账绝不收录私下交流或未脱敏的个人案情，试点页面导出的本地草稿也不会自动写入公开记录。

---

## 附录：本地构建、抽样规则与回放校验

### 本地生成与离线预览

- **随站点构建**：运行 `python scripts/build_site.py`（或 `--exclude-phase3`）即可生成 `site/review.html`、`site/pilot.html` 以及英文版 `site/en/review.html`、`site/en/pilot.html`。为避免向 Git 仓库提交数 MB 的重复索引数据，生成产物已加入 `.gitignore`，每次部署时自动重建。
- **生成离线单文件包**：运行 `python scripts/build_review.py --portable build/review` 可在 `build/review/` 下生成自带样式与脚本的四个独立 HTML 文件（跳转外部法规原文与 GitHub 讨论区仍需联网）。

### 数据归并与确定性核对规则

- **共用去重引擎**：页面构建时直接调用 `build_defect_ledger.build_ledger` 合并多通道重复项，保留原始材料与历史编号；含数值算例的条目归入「计算结果合理吗？」，其余按主要来源分入对应问题栏，并补充台账外的规范配对与行政法规静态检查。
- **语义与配对回溯**：
  - 语义线索取自九份部门分册（宪法与宪法相关法共用同一部门入口），按原始 ID 关联 `proof_index_part_a.json` / `proof_index_part_b.json` 及数值发现；证明链接仅指向对应 Lean 模型中的定理。
  - 规范配对采用原始对象规范化 SHA-256 编号（实现见 [`scripts/build_review.py`](../../scripts/build_review.py)），按法律、条款、主体、规范类型、行为和引文离线查回生成文件中的条件与例外，并采用骨架实际记录的语料镜像路径（原文未写明条件时绝不推定无限制）。
  - 程序生成的分类、复核标记与证明链接均不构成独立法学复核结论；各清单数字代表不同核对维度，不可简单相加。
- **分层试点抽样**：试点样本按部门与重合分（`4` 与 `≥ 5`）分层；每层从待复核项中选取 `SHA256("pilot-20261213|" + 规范化原记录)` 最小的 5 组（不足 5 组时全取），已完成条目由同层下一组自动递补，页面展示时再打乱同优先级顺序。该分层抽样仅服务于试行复核流程，不能直接用于估计全库漏报率（严谨评测还需对未入选条文作独立标注）。

### 比较两个版本的复核材料

在两个要比较的检出目录分别运行一次 `snapshot`，使用相同版本的工具和 Lean 工具链。将输出保存在仓库外的新文件中。最后一条命令可以在任一目录执行。

```sh
python scripts/review_impact.py snapshot --lean -o ../before.json
python scripts/review_impact.py snapshot --lean -o ../after.json
python scripts/review_impact.py diff ../before.json ../after.json
```

快照只收录统一账本题目的公开材料，含已认领与已复核项。工具记录 Git HEAD，工作区有修改时加上 `+local`。需要复现确切提交时请用干净检出。摘要校验用于发现文件损坏，不能证明来源或署名。

- 只查材料变化可省略 `--lean`。启用时，工具先构建 `CnLaw`，从定理命题追踪项目内定义与类型。编译失败或依赖图缺项时会终止。`uncompiled_sides` 列出未启用编译核验的版本（`before` 或 `after`）。只有两侧都启用时，`compared_declarations` 才为真。
- 先按题号和版本查看覆盖范围。`unlinked` 列出没有关联任何根定理的题目，含未启用编译核验的版本。`unresolved` 仅列出已启用核验、已有定理名却未能解析的依据。覆盖缺口本身不会让题目进入 `affected`。
- 在 `affected` 中按题号查 `material` 变化字段和 `paths` 依赖路径。每个受影响的根定理给出一条最短路径，按定理到变化声明的方向排列。例如 `896a74238945` 的 `laborContract_art97_month_boundary` 依赖 `inArt82DoubleWageWindow`。即使定理名称和命题保持不变，窗口定义的修改也可沿此路径查到。可在 `declaration_changes` 区分类型、定义体和依赖变化。新增或移除指在本次比较的依赖范围中出现或消失。
- 结果供安排复验。工具不比较证明策略或外部库实现，不判定数学等价、法源适用性或法律结论。未关联的依据和未解析的声明仍需另查。报告不会自动改动浏览器进度、公开事件或确认统计。

维护提取器时，可用 `lake build CnLawNormVerify.ReviewDeclarations` 单独构建 `CnLawNormVerify/ReviewDeclarations.lean`。运行 `python scripts/tests/review_declarations_e2e.py` 可检查同名定理的前提变化和依赖定义变化。

### 跨版本核对模型绑定

要追查法源、解释和模型如何影响复核题，请在 Linux 或 WSL 中安装 Lean 和 Lake，从两个版本的仓库根目录各生成一份绑定快照。两边须使用同一版复核工具。请使用新文件名，采集期间保持检出内容不变。比较时只读两份文件。

```sh
# 在旧版目录运行
python scripts/review_bindings.py -o ../before-bindings.json
# 在新版目录运行
python scripts/review_bindings.py -o ../after-bindings.json
python scripts/review_binding_impact.py ../before-bindings.json ../after-bindings.json
```

绑定快照复用编译环境中发现的法源和模型。采集时会按需加载绑定所在的专题模块，包含尚未由 `CnLaw` 根模块导入的声明。配套依据按原顺序与解释中的角色和范围一一配对，再统一排序。法源标识中的版别与复核题库的语料版本各有含义，不能互相代替。空发现或编译失败会中止采集。导出文件用于本工具离线比较，摘要只用于检查文件完整性。

先看 `changes` 的新旧证据，再按 `affected` 中的题号查看各自版本的依赖路径。只有从题目的支持定理沿依赖路径到达绑定或所用模型，才能将变化列为该题的复验线索。一个模型可被多个版别共用，命中共享模型时仍需核对适用的版别及条款。声明摘要变化可能源于定义重排，不能据此推断法律含义变化。

即使没有题目引用某个绑定，也会单独比较它和模型的定义。请查阅 `unmatched_changes` 中尚未归题的变化。两侧的 `coverage` 分列未列定理、未解析和未命中绑定的题目。零命中也可能只是当前题库没有覆盖相应模型。

解释已声明只说明模型提供了解释信息。涉及历史版本时，缺少相应 Norm 或独立核验记录的部分仍待核验。报告不认定法律解释正确，也不写入个人记录或正式台账。

### 生成增量题包和前后对照页

要把变化交给协作者核对，请在**新快照对应的检出目录**运行第一条命令。第二条命令只读取两份快照，可单独运行。请在已有目录下为题包和页面各选一个新路径。

```sh
python scripts/review_queue.py ../before.json ../after.json --bundle ../follow-up
python scripts/review_diff.py ../before.json ../after.json -o ../comparison.html
```

- 终端输出按主编号排序的队列。省略 `--bundle` 可只看队列。目录中的 `questions.jsonl` 仅包含受影响、当前可领且材料和标识均匹配的题目。非空时可直接用于上文的 `review_exchange.py import`，导入结果仍为待核备料。
- `manifest.json` 保留前后依据、变化字段、依赖路径和覆盖缺口。先查 `excluded` 了解哪些题未发出。移除和材料过期分别列出。`missing_or_unavailable` 表示没有当前可领题包，具体认领或复核状态请查公开台账。
- 用浏览器离线打开 `comparison.html`，按主编号查新旧材料和声明变化。加 `--lang en` 可生成英文界面，引用保留原文。对照页包含所有受影响题，队列只列出可发出的题目。

若只改了 Lean 定义，材料标识可能不变。此时请沿依赖路径复验，不能从标识相同推定证明等价。生成题包和页面均不读取个人意见，也不修改本机完成标记或正式复核状态。

#### 在本机工作台重核题包

在生成题包的同一检出中，使用同一对已核实的快照和队列目录。输出目录须为新目录。

```sh
python scripts/review_desk.py ../before.json ../after.json ../follow-up ../desk
```

若来自自动交接，请保留完整公开产物和收件目录。从可信推送事件取前后完整 SHA，不要从待验文件推定。用以下入口替代上面的快照命令。它先复算公开产物，再核对收件包与当前题库。不得直接剥去公开快照外层。完整工件复算后，报告为 `incomplete` 时即使有题也停止。含绑定变化时，页面分别列出前后两端的绑定依赖和模型候选，后者仅提示核查。区间不符、声明缺编译、未解析或目标题只剩匿名替代材料时停止。回收命令也须使用同一个收件包的 questions.jsonl。

```sh
python scripts/review_desk.py --artifact ../artifact "$BEFORE" "$AFTER" "../work/$BEFORE-$AFTER/bundle" ../desk
```

打开 `../desk/pilot.html` 或 `../desk/en/pilot.html`。程序用当前公开题库和两端快照复算清单，逐题核对完整原包和顺序。缺包、混入邻题、重复、陈旧或无可用题时停止，不能据此判定没有影响。页面展示变化字段、新增证明或依赖路径。覆盖提醒与排除项请结合原清单查看。内容核对不认证快照来源。

换包或反向比较时重新生成页面。同一语料版的旧记录可在「导入记录」查看。材料标识和整份清单摘要都相同才可续写，其他记录仅供回查；换语料版时请保留原页与原文件。重新核对前不会沿用浏览器的完成标记。需离开时用「导出我的记录」保存草稿。

整批保存后可「导出整批待核结果」。每条需写理由，除「材料不足」外还要逐行填写公开依据。下载的 `results.jsonl` 只含原交换协议五个字段。以下命令按原包回收为**未完成的备料**，不会产生正式意见。它不校验路径版本，请保留配对的清单与快照，不要将同键结果跨批复用。导出前按以下工具名和最长判断标签保守预留单题及整批容量。更长的工具名可能需要进一步缩短输入。不要在依据中写入私人信息。

```sh
python scripts/review_exchange.py import ../follow-up/questions.jsonl results.jsonl --tool "离线重核及日期" -o ../notes.json
```

### 算例与边界重放校验

安装 `scripts/search-requirements.txt` 中的依赖后，在仓库根目录依次运行：

```sh
python scripts/search_boundaries.py --check
python scripts/verify.py
```

其中金额临界点算例使用规范目录中已校验的整句原文与罚款提取器，两则劳动法算例均显式声明适用前提与固定法源版本；新增专题须逐项核对事实前提与计量单位，不得仅凭字面相似推定规范互斥。

### 推送区间的复查验收

用三个连续提交 A、B、C 检查一次从 A 到 C 的推送。可先运行 `python -m unittest discover -s scripts/tests -p test_review_queue.py`，对照其中的 `test_dependency_only_change_preserves_path_and_may_keep_the_key`。

1. A 中题目关联 `Example.main`，它引用 `Example.helper`。B 只改变该定义的值，C 只改注释。对比 B 与 C 应无新增题目，对比 A 与 C 则须保留主编号和 `Example.main → Example.helper`，即使材料标识相同。只比较末次提交会漏掉这条提示。
2. 用 A、C 的完整提交号重放，核对受影响编号、路径和排除原因。已确认或仍在认领中的题只提示人工复查，移除项单列。重复运行不得新增认领或改写原意见。
3. 分别让 A 无法检出、C 缺少根声明。前者应报告比较未完成，后者应列明无法解析的范围。两者都不能作为“未发现变化”的证据。

### 主干推送后的只读复查建议

新增的 `review-evidence-followup.yml` 是独立建议工作流，在 `main` 推送或人工指定两个完整提交号时运行。它复用 `review_impact` 的快照、声明比较和 `review_queue` 的公开题包；不写复核事件，不认领题目，不重开或修改既有判断，也不改变双门禁和浏览器进度。结果只说明哪些公开证明依据值得复验，不是新的法学结论。

推送必须比较事件携带的完整 `before` 与 `after`，不能用 `HEAD^` 代替。一次推送可能包含多个提交；最后一个提交只改注释，也不能遮蔽前面提交对共享定义的修改。手动入口填写同一对完整 SHA，按这两个提交重放，不使用当前 `main` 代替缺失端点。分支新建的全零 `before`、不可取得的提交、工具链或协议不兼容均报告“未完成”。

#### 隔离、覆盖与成本

规划阶段和执行阶段重验均先只读 Git 对象：核对**两端**的完整工具链 pin、协议文件摘要与当前执行器的一致性及无外部 Lake 包约束。任何端点不兼容时，两个端点的 Python 导入、注册同步、材料收集和 Lean 都不执行。检查通过后，每端从其原提交独立检出，确认干净，再运行该端自己的 `scripts/sync_registry.py --sync-imports`。只允许在临时检出中派生 `CnLaw.lean`；不使用 `--all`，不提交派生文件。这使新增语义文件在根注册暂未同步时也进入本端构建。例如 `SecuritiesFunds/PublicOffering.lean` 不会因为随后才有一次注册同步提交而被遗漏。记录原 SHA、原根文件和派生根文件摘要，以及实际编译输入身份；不要把派生检出冒称未修改的 Git 树。

预检清单包括注册同步、材料采集与声明提取使用的本地脚本。同步阶段会校验 `sync_registry.py`、`practice_portal.py` 等依赖。采集阶段还会校验 `build_review.collect()` 使用的 `review_ledger.py`、`build_defect_ledger.py` 和 `numeric_rule_trace.py` 等依赖，避免因两端对认领记录或题目证据的解析方式不同而错误分发题包。任一端的文件缺失或相对受信任执行器漂移都会在执行注册同步前拒绝；两端同时换成相同但未经当前执行器核对的版本也不放行。回归测试检查同步与采集依赖，避免新增依赖后漏登记。协议检查仍不等于任意端点代码的执行沙箱，手动重放的信任边界见下文。

零构建判断须同时满足：外部输入可界定并允许复用、两端临时同步后的编译输入身份相同、实际收集的公开材料相同、实际状态投影相同。路径分类只能辅助计划，不能替代这三项相等证据。审计命令清单 `CnLaw/AxiomAudit.lean`、`CnLawNational/AxiomAudit.lean` 只有在这两个独立文件之外的 Lean 源码和构建配置均未出现 `AxiomAudit` 组件，且没有其他已识别读取或不透明输入限制时，才从编译输入身份中排除；报告在 `omitted_build_files` 记录 `unreferenced_standalone_audit_commands` 原因。组件出现即保守纳入两个候选，覆盖 `import «CnLaw».AxiomAudit`、`CnLaw.«AxiomAudit»` 等等价写法；不要求整串模块名相同。两个独立审计文件自身的生成标题不构成外部引用，因此保留纯同步优化。

编译身份还纳入 Lean `include_str` 读取的受跟踪非 Lean 数据。两次检查分别读取原 Git 树和注册派生后的检出，扫描全部受跟踪 Lean 文件，因此新模块暂未注册也不会漏掉它读取的数据。扫描先屏蔽行注释、嵌套块注释及普通/raw 字符串中的示例，并保留 token 边界和原偏移；字符串里的 `include_str` 示例不形成读取。只对实际代码中的封闭 `(include_str "相对路径")` 形式确认具体依赖，路径按该 Lean 文件所在目录归一；实际内容摘要进入 `inputs.compile`，即使文件原本属于 README/政策说明白名单，也不得视为无关。缺失、越出仓库或未跟踪的字面量输入报告未完成。

其他 `include_str` 形式、路径表达式、未识别的插值/语法引用或未闭合词法区域，以及可执行 `lakefile.lean` 采用保守策略：记录 `scope=all_tracked`、全部受跟踪文件的派生后摘要，并设置 `reuse_allowed=false`；零构建和一次声明复用均关闭。它可能多构建，不能将没理解的读取方式判为无输入变化。这不是通用 Lean 解析器，也不证明任意自定义 IO、环境变量、网络或未跟踪外部文件可复现；手动端点必须满足下节的可信且自包含边界。

独立验收脚本 `scripts/norm_verify_witnesses.lean` 的字节仍在编译身份中；只有任何其他 Lean 文件均未提及其文件名词干 `norm_verify_witnesses`（含带引号的模块名形式） 时，不把该未运行脚本的函数体当成本次构建的读取动作，原因记在 `external.excluded_read_sources`。一旦被提及则保守纳入。这保留当前基线中封闭字面量输入未变时的纯同步优化，不对脚本进行改写。

后续自动同步可能同时更新根注册、审计清单与状态展示。临时归一后的根注册、按上述条件排除的独立审计命令清单，以及实际材料和状态投影均未变时，可走零构建路径；任何实际材料或认领/确认状态变化都不能被“只是同步提交”的名称遮蔽。验收应覆盖根注册、审计清单、状态展示一起更新的真实同步形态，而非仅改一行 import 的简化样本。

两端没有共同可写的 `.lake`、`.olean` 或构建缓存。先核对工具链、快照/比较协议及声明提取器，再复用可证明相同的结果；不能只比较定理名或证明文件名来跳过共享定义。原比较器返回的影响路径可以来自两版依赖图的并集，新增报告另外列出每端实际存在的依据路径，避免把跨版本拼出的路径当作某一侧的真实依赖。

工作流仅以 `actions/cache/restore` 消费主干 CI 已有的 `~/.elan` 工具链缓存：计划须完成预检、确需 Lean、未找到同区间完整产物，且两端 pin 均与执行器的 `lean-toolchain` 一致。使用与 `ci.yml` 相同的操作系统和完整 pin 文件 key，不使用前缀回退、不保存缓存、不恢复 `.lake` 或端点编译产物。缓存未命中或恢复失败时继续安装计划中的精确 pin；命中后仍执行 pin 安装确认和原有运行版本检查。不同 pin 的可信历史端点跳过该缓存，按原流程安装。安装耗时文件记录 `cache_hit`、恢复步骤结果及 `measurement=install_after_cache_restore`；其秒数不包含缓存恢复时间，不能当作工具链准备的完整耗时。

| 路径 | 构建次数与结果含义 |
| --- | --- |
| 外部输入允许复用，且临时同步后的编译输入身份、实际材料、实际状态投影三项均相同 | 零构建；报告写明跳过依据和未执行的编译覆盖，不宣称本次检查过所有根声明 |
| 公开材料/状态需要比较，外部输入允许复用且派生编译输入及根集合相同 | 至多一次构建；只复制经校验的不可变声明 JSON，不共享可写编译产物 |
| 编译输入发生变化，或外部读取不能被封闭字面量界定 | 每端各一次独立构建；注释和证明策略不能仅靠文本过滤宣布无关，编译投影相同才得到“本比较范围未变化” |
| 任一端失败、未取得或不兼容 | 明确未完成；不能转换为“未发现变化”，也不能发布供自动领题的完整结果 |

`unlinked` 表示某题没有关联根定理；`unresolved` 表示题目有根定理名，但本次已编译环境没有解析到；`uncompiled_sides` 表示未进行相应声明检查。三者与“完成比较且没有变化”分别保留。题目移除单列，不据此评价旧判断。相同区间重复运行不会新增事件、认领或意见。

#### 当前状态、隐私与公开题包

按主编号查看两端材料、原材料标识、变化字段、依赖路径和排除理由。普通确认状态和认领状态不属于证明材料变化，报告可单独显示状态变化，不能把它们伪造成新证明差异。

- `confirmed`、`independent`、`adopted`、`decision` 及仍在认领中的题目只提示人工复验，不进入自动出题队列。
- 沿用既有 `build_review.available`：`reopened` 即使仍有 `claimed` 标记也具有可领取资格。`eligibility` 单独记录这项状态资格；是否受影响看完整 `compare`，能否分发原题包看 `distribution`，三者不能互相代替。
- 已有根声明却未能解析的题目不发题包，另列 `unresolved_root` 排除理由及 `unresolved` 覆盖缺口；不能因其他题目已成功解析而放行本题。
- 移除项、当前不可领取、材料或标识过期、重复题包、隐私元数据和覆盖不足分别说明。保留现有比较器的原排除理由，补充解释不改变正式状态。
- 不接收浏览器笔记或个人答题记录，不公开环境变量、凭据及原始构建日志。真实 `reopened` 历史中的 `reviewer/reason/edition` 永久保留；执行器仍用完整原材料调用原比较器，不因署名删除整题。公开层只把含个人字段的历史记录替换为保留真实 kind 的 SHA-256 相等性见证，并核实原比较器在完整材料与公开见证上产生的**整个比较结果严格一致**。保留所有主编号、变化字段、声明图、两端路径、原材料摘要和影响计数。
- 见证外层格式为 `cnlaw.review-followup.comparison-witness.v1`、用途 `comparison_only`，原快照解码器会拒绝把它当原快照导入。匿名材料不发布替换算出的题目 key；其 manifest 依据明确标为 `anonymous_comparison_only`，保留原材料 SHA-256。只有完整、未改写且通过原 `review_queue` 校验的原题包进入 `questions.jsonl`。
- 原题包协议要求保留历史而与无个人信息交付冲突时，该题的 `distribution.status=anonymous_only`；`anonymous-hints.json` 单列只读匿名提示、状态资格、完整影响路径和原因。受影响数仍包括它，不让一条历史阻断其他题包或以后无关区间。历史未变且没有新影响时不重复生成匿名提示；移除仍单列，已确认和仍被认领项仍只提示。
- `coverage.privacy_projected` 明示两端隐藏了原文的主编号，`counts` 分开列受影响数、受影响且状态可领数、原题包数及仅匿名提示数。声明未解析等比较失败仍是 `incomplete`；可完成的完整比较不因原包分发受限变成永久未完成。公开见证可复算比较，但无法从中恢复署名/理由原文，也不能单凭摘要证明原 Git 来源；核对隐藏材料与原提交的对应关系须可信端点重放。

自动复查和手动重放共用一个并发组，每次只运行一个比较任务。`queue: max` 最多保留 100 个等待项。超过上限或任务取消时，请按运行标题中的两个提交号手动补跑。每次比较仍使用原始推送区间。相同区间副本串行，通过只读 Actions 查询复用仍可下载的完整产物。来源必须是同仓库 main 分支上由推送或手动触发的同一工作流。查询失败时明确未完成。只有比较步骤成功、报告与本次计划的产物标识一致，并且写入可选的安装耗时记录后通过离线复算，才会发布可供复用的完整材料。比较异常退出、清单残缺或复算失败时改用未完成报告。未完成产物的名称包含运行号与尝试次数，允许修复后重放。产物过期后可以重新计算，不把已经过期的链接当作有效交付。[GitHub 并发说明](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)；[artifact 查询接口](https://docs.github.com/en/rest/actions/artifacts)。

下载 Actions artifact 后先读 `summary.md` 和 `report.json`，再看快照、比较 JSON 与题包目录。`cost.json` 单列本地阶段耗时；工作流另提供 `toolchain-setup-cost.json`（实际执行过安装步骤时）。保留整个下载包和原始提交号，离线重算应复用包内快照，不用最新仓库材料替换其中一侧。`questions.jsonl` 仅包含已通过当前材料、标识和可用性检查的公开题包。是否支持法学结论仍须人判断。

包中有两侧快照及题包时，可从含新增脚本的可信检出离线复算：

```sh
python3 scripts/review_followup.py recompute <解压后的public目录>
```

此命令首先要求 `checksums.json` 完整列出以下十个文件及各自 SHA-256：`before.json`、`after.json`、`distribution-inputs.json`、`comparison.json`、`bundle/manifest.json`、`bundle/questions.jsonl`、`report.json`、`anonymous-hints.json`、`summary.md`、`cost.json`。可选的 `toolchain-setup-cost.json` 若存在也必须列入；不接受未知清单项。清单自身及所有必需路径必须是根目录内的普通文件，逐段拒绝符号链接和可检测的 Windows junction；`bundle` 父目录即使指回包内也不能是链接。所有 JSON（含成本文件）及每行 JSONL 使用原协议的重复键拒绝规则，不能用后一个同名键覆盖前一个。

读取两端比较见证与 `distribution-inputs.json` 后，先检查两端状态主编号全集及 `available` 语义、匿名投影索引与摘要形状，以及分发候选的完整性。候选必须恰好覆盖受影响、可领、已解析且允许公开原包的主编号；每包保留原 key，材料与 after 快照一致，状态与 after 状态投影一致。额外、重复、缺失、私密或矛盾的候选不能被原队列静默忽略而算作复算通过；这些输入错误明确未完成。随后原封调用 `review_impact.compare`、`review_queue.build_bundle` 并应用匿名展示层，逐项比对题包、manifest、两端路径、状态资格、计数、覆盖、移除及匿名提示，同时重算 `report.evidence_sha256` 和 `summary.md`，核对报告的端点、状态及原因。成本文件参与传输 checksum，但不进入证据身份。

对于跳过构建的报告，复算还会将计划与两端记录中的提交号逐一对照快照，重新计算各自的编译文件清单摘要，并核对两端实际采集协议与预检记录、同步后的根文件和协议中的 Lean 文件。协议文件集合须与执行器清单完全一致，每项须有合法的 SHA-256 摘要，Lean 工具链须指定固定版本。只有两端清单相同、外部输入可确定且允许复用时才接受跳过构建的结论。缺少这些记录或记录相互矛盾时，即使传输校验值正确也会拒绝该报告。

复算验证的是包内公开证据的一致性：它不重新取得 Git 对象、证明 Git 来源或实际构建次数，也不能恢复被隐藏的历史原文、独立证明隐私隔离名单或状态来自原端点。v2 见证不与首版删题快照混用，应使用对应版本的执行器；摘要不是来源认证。要核实完整提交及其实际构建，必须以原始完整 before/after SHA 再运行 `plan` 和 `run`。仅有失败摘要的 fallback 没有完整快照时，不能宣称已完成离线比较复算；有完整见证但含未解析根的包可复算该覆盖缺口，报告仍为 `incomplete`。

#### 手动重放同一区间

**运行条件：** `plan` / `run` 仅支持具备进程组终止能力的 POSIX 环境；需要 Python 3.12、Git、Bash 和匹配的 Lean pin。Windows 用户须在 WSL 内使用 Linux Python、Git 和工具链运行整个流程，不从原生 Windows Python 跨环境调用。原生 Windows 或缺少 `killpg` / `SIGKILL` 的环境在启动子进程前明确返回 `unsupported_execution_platform`（CLI 退出码 2）。`recompute` 只读本地 JSON，保留原生 Windows 离线复算。专项 unittest 在不支持环境跳过 Git/端点执行与超时用例，仍运行纯输入扫描、平台拒绝和离线复算测试；跳过不代表已完成 Windows 回放验证。

在 Actions 页面选择 **Review evidence follow-up (advisory)**，填写原始完整 `before`、`after`。**两端必须是维护者已经审阅、信任且输入自包含的项目提交**，不能把未知 fork 的任意 SHA 当作安全的只读数据。工具链/协议预检查验证兼容性，不认证提交作者，也不是执行沙箱；通过后会执行各版本的注册脚本、Python 依赖及 Lake/Lean 代码。`--repo` 和完整 SHA 不会自动证明其可信，工作流的只读 GitHub 权限也不能将任意端点代码变成无副作用代码。自定义 IO 或仓库外输入须先独立审核其依赖契约；不能以本工具对受跟踪字面量输入的覆盖冒充对这类代码的可复现性保证。需要本地重放时，从含新增脚本的可信检出运行；下面的输出目录必须尚不存在，事件 JSON 只含所需的两个提交号：

```sh
before_sha='<完整40位原before>'
after_sha='<完整40位原after>'
replay_output="$(mktemp -d)"
python3 - "$before_sha" "$after_sha" "$replay_output/event.json" <<'PY'
import json, sys
from pathlib import Path
Path(sys.argv[3]).write_text(json.dumps({
    "inputs": {"before": sys.argv[1], "after": sys.argv[2]}
}) + "\n", encoding="utf-8", newline="\n")
PY
python3 scripts/review_followup.py plan --repo . \
  --event-name workflow_dispatch --event-file "$replay_output/event.json" \
  --output "$replay_output/plan.json"
python3 scripts/review_followup.py run --repo . --plan "$replay_output/plan.json" \
  --output "$replay_output/public" --timeout 1200
```

脚本退出码和报告状态要一起保存。工作流为非阻塞建议任务，绿色作业本身不能证明比较完成；读到 `incomplete` 必须保留原区间重放。运行器异常退出、平台强制取消或整体超时可能来不及生成 artifact，此时该次 Actions 记录也是未完成，不得算入无变化结果。

#### 第97条真实 Lean 回放

先执行已有的真实 Lean 集成测试。它读取仓库里的 `CnLaw/Findings/NationalAudit/Social.lean`，在临时最小库中编译，不改现有 Lean 文件：

```sh
elan toolchain install leanprover/lean4:v4.36.0
python3 scripts/tests/review_declarations_e2e.py
```

其中真实主编号为 `896a74238945`，根声明是 `CnLaw.Findings.NationalAudit.Social.laborContract_art97_month_boundary`，共享定义是 `CnLaw.Findings.NationalAudit.Social.inArt82DoubleWageWindow`。测试分别给同名定理增加 `(_h : hireMonth < 2007 * 12 + 1)` 前提，以及把窗口定义中的 `hireMonth + 1 ≤ m` 改为 `hireMonth + 1 < m`：前者应改变根命题摘要；后者应保持根命题摘要、改变共享定义体，并保留根到该定义的路径。仅改变注释、binder 拼写或证明策略的控制项不应产生同类证据变化。这些是工程回放变异，不是对法律原文或第97条作新判断。

验证整次推送需要再做 A、B、C 三个真实提交。仅在临时副本操作，保留用于运行脚本的检出路径：

```sh
runner_repo="$(pwd -P)"
runner_sha="$(git -C "$runner_repo" rev-parse --verify HEAD)"
fixture_root="$(mktemp -d)"
git clone --no-local --no-checkout "$runner_repo" "$fixture_root/repo"
git -C "$fixture_root/repo" checkout --detach "$runner_sha"
a_sha="$(git -C "$fixture_root/repo" rev-parse HEAD)"
python3 - "$fixture_root/repo" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "CnLaw/Findings/NationalAudit/Social.lean"
text = p.read_text(encoding="utf-8")
old = "hireMonth + 1 ≤ m"
assert text.count(old) == 1
p.write_text(text.replace(old, "hireMonth + 1 < m"), encoding="utf-8", newline="\n")
PY
git -C "$fixture_root/repo" add -- CnLaw/Findings/NationalAudit/Social.lean
git -C "$fixture_root/repo" -c user.name='Replay Fixture' -c user.email='replay@example.invalid' commit -m 'Replay: shared window definition'
b_sha="$(git -C "$fixture_root/repo" rev-parse HEAD)"
python3 - "$fixture_root/repo" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "CnLaw/Findings/NationalAudit/Social.lean"
p.write_text("-- Replay control: comment only.\n" + p.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
PY
git -C "$fixture_root/repo" add -- CnLaw/Findings/NationalAudit/Social.lean
git -C "$fixture_root/repo" -c user.name='Replay Fixture' -c user.email='replay@example.invalid' commit -m 'Replay: final comment only'
c_sha="$(git -C "$fixture_root/repo" rev-parse HEAD)"
```

按上节方式生成 `workflow_dispatch` 事件，分别令 before/after 为 A/C 和 B/C；`--repo` 改为 `"$fixture_root/repo"`，脚本路径改为 `"$runner_repo/scripts/review_followup.py"`。两次各用新的输出目录。A/C 必须提示上述主编号及共享定义路径；B/C 不应因此新增题目。另从 A 创建独立副本，只加入前提变异，以同名声明检查根类型变化。这里从执行器对应的受信任提交创建 A，避免新版执行器与历史 `d3f8cb27` 的协议漂移；若专门复现旧基线，必须选择协议匹配的执行器，不能绕过预检。不要把在最小库中通过的两项测试写成整个仓库双端构建已通过。

成本记录同时保留：完整原提交号、执行器版本和操作系统、Lean pin、声明提取协议摘要、原/派生输入摘要、构建次数、各端准备阶段耗时、各端声明构建与提取的合并耗时、整次耗时、退出码、问题和根声明覆盖，以及公开包字节数。当前 `before_prepare` / `after_prepare` 包含检出、注册同步和材料收集，`before_declarations` / `after_declarations` 合并记录构建及声明提取；不能将这些数据宣称为独立测得的同步、编译、提取耗时。需要细分时另加计时并保存测量方法，不从总耗时反推。第一次在全新临时目录运行用于冷构建测量；重复回放用于检查确定性与去重，不能把冷构建和复用路径混成一个耗时结论。`cost.json` 与工作流安装耗时文件分别描述脚本内开销和外部工具安装，不把网络传输、排队时间或人工复核时间误计成 Lean 编译时间。

验收记录应把离线 unittest、真实第97条最小库测试、整仓双端回放、GitHub 实际触发/重放及全仓核验逐项写明“已测”或“未测”，附命令、退出码和覆盖范围。未执行的项目保持未测，不用合成声明图的单元测试替代真实 Lean 编译。

#### 隐私隔离、协议预检与外部输入的针对性验证

以下为补充定向测试，交付仍按仓库门禁执行。离线用例通过真实 `build_review.evidence` 加载带 `reviewer/reason/edition` 的重开记录，并附真实 claim 事件形态；分别检查可领资格、完整影响、匿名提示、永久历史后的无关区间、确认和移除，以及公开重算。完整性回归另覆盖同步依赖在任一端或两端漂移、缺失 checksum 项、错误证据摘要、父目录链接、重复 JSON 键、分发候选与状态/材料不一致，以及只读工具链缓存的 pin 条件。

```sh
python3 -m unittest discover -s scripts/tests -p test_review_followup.py -v
python3 -m unittest discover -s scripts/tests -p test_review_followup_integrity.py -v
python3 scripts/tests/review_followup_inputs_e2e.py -v
```

第三条是显式的真实 Lean 最小库回放，不在默认离线 unittest 中隐式执行；需要已安装 pin 工具链，不自动联网安装。其公开题目收集使用夹具，但 Git 提交、隔离检出、注册派生、Lean 编译、原声明提取器和原比较器均实际运行。它覆盖被 `include_str` 读取的受跟踪 README 变化、同时改变题目材料的对照、合法注释/字符串示例，以及带引号的审计 import 下仅将 helper 从 5 改为 6。实际依据改变时要求两端各构建一次、共享定义体摘要变化而同名根类型不变；文档示例不阻塞，真实缺文件仍未完成。通过 `M33_REPLAY_RESULTS=<新目录>` 可保留每例完整公开输出，`cost.json` 记录真实构建次数、复用次数与各阶段耗时；不能把它记作第97条或全仓双端回放。

#### 显式双端绑定执行

可选的 `run-bindings` 在现有预检与隔离 worker 内核对两份独立编译输入，随后复用
`replay-bindings` / `recompute`；默认 `plan` / `run` 保持原行为。
安装前置、可信端点边界、调用示例、公开性限制、缓存身份及验收边界见
[双端绑定执行手册](followup-live.md)。本入口没有接入 Actions 或常驻触发。
