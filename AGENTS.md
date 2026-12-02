本项目遵循 AgentDock managed dev-orchestrator Skill；全局角色、授权、ACP 调度、Git/只读边界以该 Skill 为准；本文件只补充 ATH 特有规则；冲突以上位 Skill 为准。
开始工作前先阅读 `DEV.md`、`docs/development/v0.2.5-plan.md` 和 `docs/development/v0.2.4-architecture-baseline.md`。

当前开发目标是 v0.2.5 底层整理；稳定基线为 `v0.2.4`。不要把 v0.3.0 分支或其 Worktree 中的未提交改动带入本分支。

一次只处理一个明确任务：先说明改动范围，再实施；不顺手扩展功能、不预先增加抽象层。优先保持现有行为，按改动风险做针对性验证。真实手柄 / ACC 验证由用户完成。

`DEV.md` 是项目进度单一来源，不另建平行进度日志；更新权限与执行方式遵循上位工作流 Skill。未经用户明确授权，不提交、推送、合并、删除分支或清理 Worktree。

遇到架构边界、兼容行为或历史决策不明确时，先记录问题并向用户确认，不自行猜测。

新增函数或规则前先搜索现有实现；详细设计和当前状态以 `docs/development/` 中的文档为准。
