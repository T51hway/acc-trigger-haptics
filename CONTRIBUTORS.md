# Contributors / 贡献者

> This file is a human-maintained attribution draft for project review. It is not a legal
> document and it does not rewrite Git history.
>
> 本文件是供项目审阅的人工维护归属草案，不是法律文件，也不改写 Git 历史。

---

## Project Status / 项目状态

**v0.2.5 is the current official release. The v0.3.0 development line is abandoned /
terminated.** It no longer represents the current development direction, is not a pending
release, and does not form the current product baseline. Historical v0.3.0 branches, code,
and worklogs are retained only as historical records; this statement does not claim that
all v0.3.0 code has been removed or that all related branches have been cleaned up.

**v0.2.5 是当前正式发布版本。v0.3.0 开发路线已废弃 / 终止。** 它不再代表当前开发方向，
不是待发布版本，也不构成当前产品基线。历史 v0.3.0 分支、代码和 worklog 仅作为历史记录
保留；本说明不声称所有 v0.3.0 代码均已从仓库删除，也不声称相关分支均已清理。

---

## Project Owner / 项目负责人

**T51hway** — Project owner and maintainer. Responsible for product direction, project
decisions, hardware testing, final acceptance, and release decisions.

**T51hway** — 项目负责人与维护者。负责产品方向、项目决策、硬件测试、最终验收与发布决定。

---

## AI Assistance / AI 协助

> The historical v0.3.0 worklogs cited below are used only as evidence of historical
> AI/Agent participation. They do not mean that v0.3.0 is supported, still under
> development, or part of the current product baseline.
>
> 下文引用的历史 v0.3.0 worklog 仅用于说明历史上的 AI/Agent 参与，不代表 v0.3.0 仍受支持、
> 仍在开发，也不构成当前产品基线。

### DeepSeek (DS)

DeepSeek provided AI implementation assistance across the ATH project history, based on
the user's attribution and available records. Early 0.1.x and 0.2.0–0.2.4 per-commit model
attribution was not fully preserved, so this file does not claim that every historical
commit was written by DeepSeek.

Explicitly recorded evidence includes:

- Historical Agent Worklog records `WORKLOG-001` and `WORKLOG-002` identify the actor as
  `opencode/deepseek-v4.1-flash-1017`.
- Historical `WORKLOG-005` identifies the actor as `opencode/deepseek-flash` and records
  DeepSeek fixes for the v0.3.0 Runtime/Qt permission and delayed-exit issues.
- The current v0.2.5 implementation, tests, documentation, and release-preparation work
  was performed in the current OpenCode/DeepSeek V4.1 Flash 1017 session.
- These historical worklogs live in historical v0.3.0/GUI/backup records, not in the
  current v0.2.5 tree; they are retained only as historical evidence of the abandoned
  v0.3.0 line.

DeepSeek 在 ATH 项目历史中提供了 AI 实施协助，依据用户归属说明和现有记录整理。0.1.x 与
0.2.0–0.2.4 的逐提交模型归属没有被完整保存，因此本文件不声称每个历史 commit 都由
DeepSeek 编写。

明确可核验的记录包括：

- 历史 Agent Worklog `WORKLOG-001`、`WORKLOG-002` 的 actor 为
  `opencode/deepseek-v4.1-flash-1017`。
- 历史 `WORKLOG-005` 的 actor 为 `opencode/deepseek-flash`，记录了 DeepSeek 对
  v0.3.0 Runtime/Qt 许可与延期退出问题的修复。
- 当前 v0.2.5 的实现、测试、文档与发布准备工作在当前 OpenCode/DeepSeek V4.1 Flash
  1017 会话中完成。
- 上述历史 worklog 位于历史 v0.3.0/GUI/backup 记录中，不在当前 v0.2.5 工作树中；这些记录
  仅作为已废弃 v0.3.0 路线的历史证据保留。

### ChatGPT (OpenAI)

Within the scope of this file, ChatGPT provided v0.2.5 planning, architecture and task
decomposition, review, and documentation support, based on current session/task records.
This is a v0.2.5-scoped attribution and is not a Git commit identity.

Attribution note: historical worklogs also name ChatGPT as an independent reviewer for
v0.3.0 work. That v0.3.0 review evidence belongs to the abandoned historical development
line, is outside this file's v0.2.5 scope, and is not counted as a v0.2.5 contribution here.

在本文件范围内，ChatGPT 依据当前会话/任务记录，为 v0.2.5 提供了规划、架构与任务拆分、
审查和文档支持。该归属仅限 v0.2.5，且不是 Git commit 身份。

归属说明：历史 worklog 中也出现过 ChatGPT 作为 v0.3.0 工作独立审查者的记录。该 v0.3.0
审查证据属于已废弃的历史开发路线，不属于本文件的 v0.2.5 范围，不计入 v0.2.5 贡献。

### Codex / OpenCode

Codex and OpenCode are recorded as execution, orchestration, integration, and testing
support where historical records support those roles. They are not treated as model
identities equivalent to DeepSeek or ChatGPT.

- Codex: historical `WORKLOG-003` identifies `actor: codex/gpt-6`; historical
  `WORKLOG-005` records Codex reruns of targeted, Runtime, and Qt test suites. The
  `codex/*` branches and the historical backup review index provide additional execution
  evidence. These records are primarily associated with the abandoned v0.3.0 line; this
  file does not assert a separate v0.2.5 Codex contribution.
- OpenCode: the execution client/environment used for the DeepSeek worklogs and the
  current session. `opencode/...` is an actor/client label; OpenCode itself is not a
  model identity and is not used here as a substitute for DeepSeek or ChatGPT.

Codex 与 OpenCode 在有历史记录支持时，作为执行、编排、集成和测试协助记录在案；它们不等同于
DeepSeek 或 ChatGPT 的模型身份。

- Codex：历史 `WORKLOG-003` 记录 `actor: codex/gpt-6`；历史 `WORKLOG-005` 记录了 Codex
  对定向、Runtime 和 Qt 测试套件的复跑；`codex/*` 分支和历史备份索引提供了额外执行证据。
  这些记录主要对应已废弃的 v0.3.0 路线，本文件不声称存在独立的 v0.2.5 Codex 贡献。
- OpenCode：DeepSeek 工作记录与当前会话使用的执行客户端/环境。`opencode/...` 是执行
  客户端标签；OpenCode 本身不是模型身份，也不用于替代 DeepSeek 或 ChatGPT。

---

## Git Authorship and Attribution Boundaries / Git 作者与归属边界

Git commit authorship is separate from AI assistance attribution.

- In the current project history reviewed for v0.2.5, all commits have
  author/committer `T51hway`. Git records the commit identity; it does not by itself prove
  that every line was independently written by that person, and it does not contain
  reliable per-commit AI model metadata.
- No AI co-author email, GitHub identity, or `Co-authored-by` trailer is fabricated here.
- AI participation is described from worklogs and session/task records, not invented from
  Git author names.
- Hardware testing, real-device experience, product trade-offs, and release authorization
  belong to the project owner, not to an AI model.
- Historical commits and the v0.2.5 tag/release are not rewritten for attribution.

Git commit 作者信息与 AI 协助归属是两件事。

- 在本次审阅的 v0.2.5 当前项目历史中，所有 commit 的 author/committer 均为 `T51hway`。
  Git 记录的是提交身份，不能单独证明每一行均由该人独立编写，也不包含可靠的逐 commit
  AI 模型信息。
- 本文件不虚构 AI 共同作者邮箱、GitHub 身份或 `Co-authored-by` trailer。
- AI 参与情况依据 worklog 与会话/任务记录描述，不根据 Git 作者名推断。
- 硬件测试、真实设备体验、产品取舍和发布授权属于项目负责人，不归因于 AI。
- 不为归属目的重写历史 commit 或 v0.2.5 tag/release。

---

## Future Attribution / 未来记录

Future contributions may record AI participation with ordinary text trailers such as:

```text
Assisted-by: DeepSeek
Assisted-by: ChatGPT
```

These are plain attribution text, not native GitHub co-author identities, and must only be
used when the participation is actually recorded. No model email or GitHub account should
be invented.

未来贡献可以使用普通文本 trailer 记录 AI 参与，例如：

```text
Assisted-by: DeepSeek
Assisted-by: ChatGPT
```

这些只是归属说明文本，不是 GitHub 原生共同作者身份；只有在确有参与记录时才能使用。不得
虚构模型邮箱或 GitHub 账号。
