---
name: lean-cn-law-pr-repair
description: "作者处理自己开放 PR 的审查意见、CI 失败、合并冲突或生成物漂移时使用。复现问题，核验修复并在原分支请求复审。Repair your own open pull request and request an independent re-review."
---

# 作者如何修复已有 PR 并请求复审

只处理当前贡献者本人发起的开放 PR。首次开发按[形式化与工程](../lean-cn-law-formalize/SKILL.md)执行。审查未参与编写的 Ready PR 时使用[独立审查](../lean-cn-law-pr-review/SKILL.md)。作者及参与修复者不得自行给出 `VERDICT: CONVERGED`。

## 1. 确认分支和待办

将 `pr` 设为 PR 编号。核对作者、状态、目标分支、来源仓库、分支名和完整提交哈希。草稿由作者决定何时转为待审。首次发布、修订推回或接续以前的草稿时，按[送审检查](ready.md)核实最新提交已进入作者要求的状态。

```bash
repo=lean-cn-law/lean-cn-law
gh pr view "$pr" -R "$repo" --json author,state,isDraft,baseRefName,baseRefOid,headRepositoryOwner,headRepository,headRefName,headRefOid,mergeable
gh api --paginate "repos/$repo/pulls/$pr/reviews"
gh api --paginate "repos/$repo/pulls/$pr/comments"
gh api --paginate "repos/$repo/issues/$pr/comments"
gh pr checks "$pr" -R "$repo"
```

- 分别按来源和 ID 去重，检查修改请求、逐行意见、讨论、失败日志、合并冲突及生成物漂移。记录意见对应的提交和当前 HEAD。遇到 API 限额，记录未查范围，稍后续查。
- 新提交不代表旧意见已解决。用当前代码重放反例，核对相关线程和后续审查。区分仍阻塞、已解决和可选建议。已关闭或已合并的 PR 停止处理。
- `action_required` 表示外部工作流需要维护者放行。标明哪些检查尚未运行，作者不自行放行。

## 2. 在原 PR 版本复现并修复

在干净的独立工作树核对 `git rev-parse HEAD` 与远端一致。先用最小输入复现，再修正源数据、生成器或实现，补正反例测试。冲突逐文件解决，保留双方仍有效的修改。按[开发指南](../../../docs/developer-guide.md)重新生成派生文件，不手改全仓自动同步区或冻结归档。

遵守[仓库准则](../../../AGENTS.md)的纯内核和法条忠实要求。不得收窄输入域或弱化结论来消除反例。同步中英文映射和算例。遇到立法有意留白、解释分歧或兼容性取舍，保留依据并交法学维护者或项目负责人判断。

## 3. 分两次核验

提交前先跑专项回归和全量核验。获取最新目标分支，将 `base` 设为目标分支与本次 PR 的合并基点完整 SHA。默认在本地使用仓库指定的工具链。使用远程构建机时也要核实版本与待测改动一致。

```bash
git diff --check
python3 scripts/verify_all.py --base "$base"
```

核验通过后，用 `git add --` 逐项指定目标路径，检查 `git diff --cached` 与 `git diff --cached --check`，再提交。以下检查针对已提交的差异，每次追加修复后重跑。

```bash
python3 scripts/verify_all.py --stage topic --base "$base"
python3 scripts/check_semantics_conformance.py --base "$base"
# 新增或修改语义模型时再运行以下四项只读核验
python3 scripts/build_norm_verify.py --check
python3 scripts/build_norm_verify.py --required-base "$base"
python3 scripts/build_norm_verify.py --require-complete-base "$base"
python3 scripts/norm_verify_advisory.py
```

## 4. 推回原分支并交接

确认有推送授权、核验通过、原 PR 仍开放且远端分支未变化。将 `remote` 和 `branch` 设为核实过的来源仓库远端名和分支名，执行 `git push "$remote" "HEAD:refs/heads/$branch"` 快进推送。远端有更新时先审阅新增差异并重新核验，避免覆盖他人提交。若有后续 PR 以本分支为基线，保留分支直到依赖迁移。

核对远端完整 40 位 SHA 和新一轮 CI。按[维护者手册](../../../docs/maintainer-playbook.md)逐条回复原意见，写清最新 40 位提交哈希、复现结果、修改位置、验证命令和结果。未采纳项说明理由，未完成或失败的检查如实标注。若存在旧提交遗留的 `CHANGES_REQUESTED`，在回复中逐项对照说明阻塞项已在新提交中解决，请求未参与编写的独立审查者复核最新提交，并提醒具备合并权限的维护者核实收敛后可按[独立审查第 6 步](../lean-cn-law-pr-review/SKILL.md)解除已解决的旧阻塞并直接执行审合一体 Squash Merge；作者侧始终保留「已修复、待复核」状态。若当前修复的作者本人 PR 仍处于 Draft 且本地核验与 CI 均已通过，提醒作者或在授权范围内直接执行 `gh pr ready <PR>` 转为 `Ready for review` 以进入独立审查（仅限作者本人 PR，绝不代他人切换草稿状态）。

[个人贡献回执](../lean-cn-law-start/contributor-feedback-loop.md)只发给对话中的贡献者。
