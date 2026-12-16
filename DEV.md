# ACC Trigger Haptics · 开发状态

> 本文件是项目唯一的日常进度与交接文档。只记录当前有效事实、决定、任务状态、验证结果和下一步；历史背景放在 `docs/development/`。全局协作、授权和执行边界以 AgentDock managed dev-orchestrator Skill 为准；本文件仅记录 ATH 项目状态与交接信息。

## v0.3.0 · Windows 11 x64

Qt 面板默认自动待命。使用 Python 3.12 x64 安装 requirements-build.txt 和 requirements-qt.txt 后运行 `python build_win.py`。发布包使用 RC2 已验证的程序与依赖，更新随包说明和 SHA256 清单。

## v0.2.5 历史记录

### 当时目标

**v0.2.5：以 v0.2.4 为稳定基线，先整理底层架构，不增加面向用户的新功能。**

当前处于 v0.2.5 本地发布候选阶段。版本源已从 0.2.4 定版为 0.2.5，本地 onefile 候选已构建并通过基本启动/版本/退出检查；尚未创建公开发布。用户今日在当前 Windows + ACC + Xbox 手柄组合上完成一次实机闭环：接管成功、ACC 正常启动、Tk 面板四灯全绿并有真实振动，随后停止震动、关闭程序/ACC 并恢复原生震动成功。该证据仅限本次组合与会话；真实设备断连/重连未实测（用户接受风险），ACC telemetry stale/失效/恢复仍未验证。隔离 Fake Runtime/Tk/EXE 测试不能替代真实硬件或正式发布验收。

## 权威基线与工作区

| 项目 | 当前值 |
|---|---|
| 稳定版本 | `v0.2.4` |
| 当前源码版本 | `v0.2.5`（本地发布候选；未公开发布） |
| 稳定基线提交 | `8968a4cc9a160c92f834fd25becaeec4f64cec23` |
| 新开发分支 | `dev/0.2.5` |
| 新开发基线 | 与 `v0.2.4` 相同，建立时工作区干净 |
| 当前任务 | `tsk_5c239c74c980c3b9`：最终审查两项高风险修复与本地候选重建完成，待复审；`tsk_8605c0766ae9186c` 待发布审查，`tsk_bb5ec99f31bacd51` 待复审，`tsk_07e6fa5fc64dea4c` 仍待 Sol 复审 |
| 本轮修改文件 | `src/pad_driver.py`、`src/runtime.py`、`src/main.py`、`src/panel.py`、`tests/test_pad_driver.py`、`tests/test_runtime.py`、`README.md`、`README.zh-CN.md`、`DEV.md`、`docs/development/v0.2.5-plan.md`；候选产物重建于 `dist/v0.2.5-candidate` 与 `build/v0.2.5-candidate` |

### v0.3.0 冻结现场

旧路线停止继续开发，但不删除成果、不把未提交改动复制到 v0.2.5：

| 工作区 / 分支 | 基线提交 | 现场处理 |
|---|---|---|
| `dev/0.3.0` | `31fcf1b` | 保留既有修改与未跟踪文件，冻结 |
| `codex/pyside6-gui-shell` | `d234595` | 保留 GUI、代理接管/恢复等 WIP，冻结 |
| `backup/evidence-2026-11-28` | `9c7369f` | 保留 Evidence 索引修改 |
| `codex/ds-pad-lifecycle` | `7d2a3f9` | 仅作历史实现参考；原记录标注审查未通过 |

以上是冻结时记录，不代表这些分支已合并或已验收。任何重新利用都必须先单独评估，不得直接 cherry-pick 整个分支。

## 已确认的方向

1. v0.2.4 是 v0.2.5 的行为与功能基线。
2. v0.2.5 优先整理底层模块职责、依赖关系、配置流和生命周期。
3. 暂不开发 PySide6 GUI，不增加新震动效果或其他用户功能。
4. 不以“架构完整”为目标堆叠抽象；以容易理解、调试和维护为目标。
5. 先完成现状盘点和设计讨论，再分小步实施；不进行无边界的大重构。
6. 优先保留 v0.2.4 已有行为。需要改变行为或兼容性时，先向用户说明并确认。
7. 测试按风险选择：为关键逻辑补足必要的自动化验证，Windows、ACC 和真实手柄行为仍需实际环境验证；不为形式强制全量测试或多模型交叉审查。
8. **CLI 与 Tk GUI 共用一套核心运行协调逻辑，保留各自启动入口。** GUI 仍负责界面交互，CLI 仍负责命令行启动。
9. **异常处理采用 protected 策略：** 连续可恢复异常 3 次停止，完整成功帧后计数归零；输出写入异常和清零失败立即停止，参数见开发计划 7.3。

## 文档索引

- `AGENTS.md`：ATH 特有约束，继承全局工作流（仓库忽略本机 `AGENT.md`）。
- `docs/development/v0.2.5-plan.md`：v0.2.5 目标、范围、阶段与验收原则。
- `docs/development/v0.2.4-architecture-baseline.md`：从稳定标签读取的代码结构、依赖关系和待调查问题。
- v0.3.0 冻结工作区中另有未纳入 v0.2.4 标签的历史设计与交接资料；如需参考，必须先核对内容日期和适用版本，不作为当前状态来源，也不直接复制进新路线。

## 当前任务状态

| 任务 | 状态 | 说明 |
|---|---|---|
| 从 v0.2.4 建立隔离的 `dev/0.2.5` 工作区 | done | 独立 Worktree；未改动旧 v0.3.0 工作区 |
| 建立统一开发状态文档 | done | 本文件 |
| 按新工作流重构项目规则 | done | 更新 `AGENTS.md`、`DEV.md` 与本计划；全局规则继承 managed dev-orchestrator Skill |
| 编写 v0.2.5 范围与阶段计划 | done | 见开发计划 |
| 建立 v0.2.4 架构基线盘点 | done | 已核对遥测、手柄生命周期、代理 DLL、打包与资源定位 |
| 与用户确认架构问题及最小目标结构 | done | 已确认共享运行协调层、保留 CLI/Tk 入口，异常采用 protected 策略 |
| 修复 PadDriver 停止与 HID 句柄生命周期风险 | done | 写入线程独占回收已实现；针对性离线回归测试通过，真实硬件验收按需进行 |
| 制定离线自动化测试与硬件验收方案 | done | 已纳入 v0.2.5 开发计划；默认测试不启动 ACC、不驱动真实手柄 |
| 补齐 PadDriver 离线逻辑测试 | done | 新增 9 项 Mock/纯逻辑测试；连同 2 项生命周期测试共 11 项全部通过 |
| 补充 AccTelemetry 离线测试 | done | 新增 6 项合成物理页与 stale/恢复状态测试；全套 17 项通过 |
| 补充 HapticsEngine 离线测试 | done | 新增 10 项纯计算与状态测试；全套 27 项通过 |
| 补充 TOML 配置离线测试 | done | 新增 9 项加载/保存测试；全套 36 项通过 |
| 确认 Protected 异常分类与保护参数 | done | 连续可恢复异常 3 次停止；完整成功帧后计数归零；输出写入异常和清零失败立即停止 |
| 实现共享 Runtime 与 PadDriver 写入确认 | 实现及离线验证完成；真实设备范围验收有证据 | 本次 ACC 日志确认当前组合下连接、驾驶输出响应、触觉反馈与 60 秒正常退出；更广硬件场景仍未验证 |
| `tsk_e54e67c8c2402a69`：Runtime 实机诊断入口 | done（离线验证；后续实机状态见相关任务） | 新增 `src/runtime.py` 的无 ACC 单次诊断 API、`tools/check_runtime_pad.py` 和 `tests/test_runtime_pad_diagnostic.py`；同步更新本文件与开发计划。只允许选一个通道，强度 1–20%（默认 10%），时长 0.2–2 秒（默认 1 秒），目标和清零均等待 PadDriver ACK。 |
| `tsk_609b91dc31cba816`：诊断工具四通道顺序模式 | done（离线与四路实机验收通过） | 新增 `--all`，固定按 left-grip、right-grip、left-trigger、right-trigger 顺序逐路调用 Runtime，每路独立目标 ACK 与 zero ACK；仅一次人工确认；任一路失败立即停止。用户反馈四个通道全都有振动，没问题。 |
| `tsk_d64e99b7c268a2b5`：四通道实机验收状态同步 | done | 根据用户反馈，将 Runtime 手柄四通道诊断标记为实机通过；当时 ACC 集成仍待验收，后续证据见 `tsk_13bf8a525845876a`。 |
| `tsk_13bf8a525845876a`：ACC 实机日志与剩余事项盘点 | done（文档同步） | 记录用户提供的 60 秒 ACC 日志和“有反馈”；仅将本 Windows/ACC/Xbox 组合及明确观测到的链路标记通过，不代表完整阶段 4 或发布准备通过。 |
| `tsk_07e6fa5fc64dea4c`：Tk 面板、EXE 持久化与代理路径复核 | 实现完成，待 Sol 正式复审 | 已修复上轮测试 EXE 的 Fake 绑定顺序错误：Fake 入口计数 >0，真实 `acc_bin`/`proxy_state`/`_steam_roots`/`_steam_libraries`/`proxy_kind` 计数均为 0，并用 profile 监视 5 个原始 code object。新测试 EXE 两进程写读 `grip_road=1.62` 通过，30/30 校验通过；Tk 启停 15/15、代理 trace 9/9、离线 unittest 72/72。未启动 ACC/共享内存、未连接 HID、未安装/恢复代理；不代表真实 Runtime、真实设备或阶段 4 整体验收通过。 |
| `tsk_bb5ec99f31bacd51`：README/DEV 文档整理 | done（文档整理；待复审） | 双语 README 与 DEV 对齐版本/发布状态、历史校验值、安装/启动/停止/恢复、兼容性和验证边界；记录用户 2026-12-02 当前组合实机闭环。该任务当时未改版本号；后续定版见 `tsk_8605c0766ae9186c`。 |
| `tsk_8605c0766ae9186c`：v0.2.5 版本定版与本地候选构建 | 实现/构建完成，待发布审查 | `src/version.py` 从 0.2.4 升至 0.2.5；初版候选为 10,778,238 字节、SHA-256 `4B1B6ABF6BAE02FF1A7F460CA673BE7794F4AEEA5434DE097680B00164E8AA85`；后续最终修复重建见 `tsk_5c239c74c980c3b9`。离线 unittest 当时 72/72；候选 smoke 退出码 0；未启动 ACC/HID。未发布。 |
| `tsk_5c239c74c980c3b9`：最终审查高风险修复与候选重建 | 修复/验证完成，待复审 | 区分连接探测与活动输出写失败；无设备 Stop 不再等待 zero ACK，并始终清除 target；恢复 CLI 启动调参显示；清理 panel 死代码/注释；更新 DEV/README/plan 并泛化本机路径；新增 6 项回归，78/78 通过；候选重建为 10,780,263 字节、SHA-256 `58A59EC39979DFAEEEC0636E5553B1A32FD4ED2BE5119C0D70D3327E85BB49D3`；本轮未启动 EXE，后续用户确认最新候选 GUI 启动正常（仅 GUI）。 |

## 已做验证

- 前一阶段轮次记录：使用 Python 3.13.14（本机 3.13 解释器，路径不再记录）。`python -m py_compile src/pad_driver.py src/runtime.py src/main.py src/panel.py tests/test_pad_driver.py tests/test_pad_driver_lifecycle.py tests/test_runtime.py` 通过；`python -m unittest tests.test_pad_driver tests.test_pad_driver_lifecycle tests.test_runtime -v` 共 31 项通过；`python -m unittest discover -s tests -v` 共 56 项通过。`git diff --check` 通过，另对该轮修改的未跟踪文件检查行尾空白，未发现问题。未连接真实手柄或启动 ACC。
- 2026-12-02 复跑 `python -m unittest discover -s tests -v`：78 项通过（exit 0）。当前 78 = 先前 56 项基线 + 22 项新增（`test_runtime_pad_diagnostic.py` 16 项 + 本轮 6 项回归）；历史 56 不重复计入本轮新增。
- 2026-12-02 文档静态检查：`README.md`/`README.zh-CN.md` 均为 12 个二级标题、4 个代码块，代码块闭合，行尾空白 0；本地链接目标均存在；`DEV.md` 行尾空白 0；`git diff --check` 通过。
- 2026-12-02 v0.2.5 定版：`src/version.py` 更新为 0.2.5；`python -m py_compile ...` 退出码 0；`python -m unittest discover -s tests -v` 78 项通过、退出码 0。
- 2026-12-02 本地候选构建：临时 venv 的 PyInstaller 6.22.3 / Python 3.12.15，输出 `dist/v0.2.5-candidate/ACC-Trigger-Haptics.exe`，10,779,596 字节，SHA-256 `9AAFD06F1B6ED506DB02B51ACEB269FEBB9394C4E9D167E4938DABC523D87D05`；构建退出码 0。
- 2026-12-02 候选 smoke：ACC 进程未运行；`ACC-Trigger-Haptics.exe --selftest` 退出码 0，约 4.2 秒结束，`panel.log` 显示 `v0.2.5`、ACC 遥测未找到、面板退出。未连接 HID、未输出振动、未安装/恢复代理；面板初始化发生只读 ACC 路径/registry 探测。

- `git rev-parse 'v0.2.4^{commit}'` 与 `git rev-parse main` 均为 `8968a4cc9a160c92f834fd25becaeec4f64cec23`。
- 新建 `dev/0.2.5` 时，HEAD 与稳定基线一致，初始工作区干净。
- 已核对 v0.2.4 标签内的源文件清单、模块声明和 Python import 关系。
- 已静态对比 CLI 与面板主循环的启动策略、异常处理和清理差异；已追踪配置读取/保存的主要入口，以及遥测和手柄驱动的关键生命周期行为。
- 已整理 `AccTelemetry` 状态转换、`PadDriver` 线程/句柄生命周期、XInput 代理安装恢复边界，以及 PyInstaller onefile 资源定位方式。
- 已核实 v0.2.4 发布 DLL 的 SHA-256 与面板内置哈希一致；构建命令只记录在 README，稳定标签没有独立构建脚本、spec 或依赖清单。
- 当时记录：已针对 `PadDriver.stop()` join 超时及控制台退出处理可能与写入线程并发访问 HID 句柄的问题实施第一轮修复；自动化回归已通过，仍待最终差异审查和真实设备验收。后续设备验收范围见本文件 2026-12-01 实机记录。
- 用户已确认：CLI 与 Tk GUI 合并底层运行逻辑，但保留两个启动入口。
- 用户已确认：采用 protected 异常策略；连续可恢复异常 3 次停止，完整成功帧后计数归零；输出写入异常和清零失败立即停止。异常分类与清理语义见开发计划 7.3。
- PadDriver 第一轮修复：HID 句柄在启动预连接阶段由启动线程使用，写入线程启动后由其独占；`stop()` 和控制台退出处理只发停止信号/等待，不再直接写 HID 或关闭句柄；写入线程 `finally` 负责清零、关闭句柄、卸载退出处理并释放单实例锁。
- 新增 `tests/test_pad_driver_lifecycle.py` 两项并发回归测试；使用 Windows 上可用的 Python 3.12.14 标准库 `unittest` 运行 10 轮（20 次测试）全部通过；`py_compile` 与 `git diff --check` 通过。当前环境未发现 pytest，因此未使用 pytest。
- 新增 `tests/test_pad_driver.py` 9 项离线测试，覆盖强度转换/钳位、HID 报文通道顺序、完整目标覆盖、回零唤醒、活动状态持续写入、空闲零值探测、写入失败断开句柄及连接候选试写。当前全套 11 项测试一次运行全部通过；`py_compile` 和 `git diff --check` 通过。测试使用 Mock，不连接真实手柄。
- 新增 `tests/test_acc_telemetry.py` 6 项离线测试，使用合成 800 字节物理页覆盖标量/向量偏移解析、短页拒绝、档位与震动归一化属性、重复 packet_id 的 stale 阈值、packet_id 前进后的恢复，以及长时间 stale 后映射释放与 fresh 数据门槛。全套 17 项测试通过；遥测模块与测试文件 `py_compile` 通过，`git diff --check` 通过。没有连接 ACC 或读取真实共享内存。
- 新增 `tests/test_haptics_engine.py` 10 项离线测试，覆盖非有限输入防护、曲线边界、主辅混音预算、刹车/油门通道映射、低速压力层淡出、路面纹理、ABS 短脉冲、后轮打滑包络、reset 状态清理及输出范围。全套 27 项测试通过；引擎与测试文件 `py_compile` 通过，`git diff --check` 通过。没有修改 `src/haptics_engine.py`，没有连接 ACC 或真实手柄。
- 新增 `tests/test_config.py` 9 项离线测试，覆盖首次缺少配置时的默认值、热加载缺失/损坏时保留 fallback、未知键忽略与提示、非有限值忽略、范围钳位、面板保存保留注释和未知内容、非法 TOML/非数字现有值拒绝写入，以及缺失文件首次保存。全套 36 项测试通过；相关模块与测试文件编译通过，`git diff --check` 通过。测试使用临时目录，不修改仓库配置文件，不启动 GUI、ACC 或真实手柄。
- 上述离线测试记录对应各自实施轮次，当轮没有连接真实手柄或运行 ACC；后续用户实机验收结果另见本文件 2026-12-01 记录。日常离线测试不以实机操作为前置条件。
- v0.2.4 标签内没有受版本控制的 `tests/` 目录或自动化测试文件。
- 前一阶段的架构盘点没有运行测试/打包，也没有修改产品源代码；本轮已修改 `src/pad_driver.py` 并新增针对性测试，未打包、未连接真实硬件。

## 2026-12-01 代码复核

- 开工基线为 `dev/0.2.5`，HEAD 为 `8968a4cc9a160c92f834fd25becaeec4f64cec23`。暂存区为空，三个已跟踪修改和十一个未跟踪路径与前轮收尾一致。
- 高：连接探测发送的全零报文会确认当前目标序号，可能误认非零目标已写出。重复零值可复用旧确认，清零请求也可推进普通目标确认。应只确认 writer 实际写出的对应目标，单独记录清零请求结果。
- 高：Runtime 的恢复分支同时包住计算和输出，普通输出接口异常可能被计入可恢复异常。应分开计算恢复与输出故障处理，并将未知 writer 异常传给 Runtime。
- 中：每个目标和清零请求的故障基线表持续增长。清零失败或超时缺少独立的请求终态，后续成功可能让旧请求被误读为成功。应回收记录并保留仍在等待请求的准确结果。
- 中：未连接设备时，有遥测的 CLI 可能因普通输出确认超时退出。应区分等待连接和实际写入失败。限时结束提示也应只在达到时限时显示。
- 测试缺口：现有 Fake 未注入写入故障 generation 的变化，计数归零用例在首个成功帧即退出。缺少连接探测与普通目标确认交错、失败清零后的请求终态、最终清零失败仍释放其余资源的证据。

### 本轮修复结果

- 目标写入确认只在 Writer 写出对应目标帧后发布；连接探测零帧不推进目标确认。目标请求与零值请求各自保留有界、按序号查询的终态，失败或超时不能被后续成功覆盖。
- `status()` 通过同一条件锁返回 connected、last_sent、写入失败 generation、Writer 未知异常 generation 与 last_error；`last_sent` 仅是最近成功写出的历史报文，不代表当前物理马达状态。
- Runtime 仅在确认已连接后提交输出；尚未连接时继续遥测与状态轮询。输出提交/确认和清零失败立即停止；遥测与引擎异常按已确认的连续计数恢复，完整成功帧归零；正常无信号不计异常。
- Writer 最终零写入失败会由 `stop()` 报告；清理各步骤独立执行。CLI `--seconds` 仅在确实达到时限时显示完成提示；Tk Runner 仍只负责线程和控制意图。
- 56 项离线测试覆盖上述关键时序及失败路径。`WriteFile` 成功只证明 Windows API 报告完整写入，不证明马达物理响应。

## 下一步

1. 当前组合下 ACC 连接、限定驾驶输出与 60 秒退出已有用户实机证据；不安排用户已拒绝的 5 分钟长测。
2. 阶段 4 仍缺 ACC telemetry stale/失效/恢复证据；真实设备断连/重连由用户接受跳过，标为未实测/接受风险。用户当前 Windows + ACC + Xbox 组合已完成接管、Tk 面板四灯/真实振动、停止、关闭和恢复原生的实机闭环；不扩展到其他设备/系统/版本，也不代表阶段 4 整体完成。v0.2.5 本地 onefile 候选已构建，但尚未公开发布。
3. 阶段 5：`src/version.py` 已定版 0.2.5，双语 README 已同步本地候选哈希；`校验哈希.bat` 仍内嵌 v0.2.4 值，需在公开发布前决定是否更新。尚未创建 GitHub Release、上传产物或完成公开发布审查；是否发布由用户决定。

## 2026-12-01 Runtime 手柄诊断入口（当时记录）

- 本任务仅新增/修改 `src/runtime.py`、`tools/check_runtime_pad.py`、`tests/test_runtime_pad_diagnostic.py`、`DEV.md` 和 `docs/development/v0.2.5-plan.md`。既有三个 tracked 修改与十一个 untracked 路径均在任务前存在并保留。
- 离线验证：使用 Python 3.13.14（本机 3.13 解释器，路径不再记录）运行 `python -m unittest tests.test_runtime_pad_diagnostic tests.test_runtime -v`，23 项通过；`py_compile` 与 `git diff --check` 通过。Fake/Mock 覆盖参数范围、非交互/拒绝确认、四通道隔离、单次限时等待、目标 ACK、清零 ACK 成败及启动/运行/清理中断与异常。
- 当时未运行真实手柄工具、未输出真实马达、未启动 ACC、未打包；离线通过不代表实机通过。手柄与 ACC 后续验收状态分别见本文件 2026-12-01 后续记录。

## 2026-12-01 四通道顺序诊断模式（当时记录）

- 任务 `tsk_609b91dc31cba816` 仅修改 `tools/check_runtime_pad.py`、`tests/test_runtime_pad_diagnostic.py`、本文件和 `docs/development/v0.2.5-plan.md`；此前 WIP 保持不动。
- `--all` 与 `--channel` 互斥。`--all` 一次确认后依次调用同一 Runtime 实例的现有诊断 API，顺序固定为 left-grip、right-grip、left-trigger、right-trigger；默认每路 10%、1 秒，总输出约 4 秒，通道间不额外停顿。每次 API 调用都会单独确认目标和清零 ACK；任何非零结果即停止后续通道并返回该退出码。
- 离线验证：Python 3.13.14 运行 `python -m unittest tests.test_runtime_pad_diagnostic tests.test_runtime -v` 共 28 项通过；`python -m py_compile tools/check_runtime_pad.py tests/test_runtime_pad_diagnostic.py` 与 `git diff --check` 通过。该记录写入时用户已确认 left-grip 有振动、其余三路待验收；之后四路状态由用户新反馈更新，见下一节。本轮没有发出真实手柄输出，也没有启动 ACC。

## 2026-12-01 四通道手柄验收状态同步

- 任务 `tsk_d64e99b7c268a2b5` 仅同步本文与 `docs/development/v0.2.5-plan.md`。用户反馈“四个通道全都有震动，没问题”，对应 `--all` 顺序中的 left-grip、right-grip、left-trigger、right-trigger，故 Runtime 手柄四通道实机验收全部通过。
- 当时 ACC 遥测/效果集成尚待验收；该状态已由本文件下一节记录的 `tsk_13bf8a525845876a` 更新。本次状态同步未再次触发硬件，也未启动 ACC。

## 2026-12-01 ACC 实机验收与 v0.2.5 剩余事项

- 用户提供并亲自运行 `src/main.py --status --seconds 60` 的完整日志。横幅显示 `v0.2.4`（记录当前入口文本，不更改版本号）；手柄连接为 PID `0B13`、HID 报文通道 `0x03`；ACC 遥测连接 `Local\\acpmf_physics`。
- 约 60 秒运行到“自测时间到，准备退出。已退出。”，日志未报告运行故障。日志显示全油门时右扳机油门压力、后轮打滑提示/输出；刹车时左扳机刹车压力；`ABS=1` 时左扳机输出到 93 并显示“ABS 介入+刹车压力”；松开后输出回零。用户反馈“有反馈”，确认实际驾驶时感受到震动。
- 验收结论严格限定于本次 Windows/ACC/Xbox 组合及以上观测：共享内存遥测连接、所见油门/刹车/ABS 输出变化、实际触觉反馈和 60 秒限时正常退出通过。先前独立 `--all` 四通道马达诊断也已由用户确认四路均振动；这不扩大为 ACC 驾驶中握把效果或所有握把效果完整验收，也不代表其他车型、赛道、设备/系统组合、完整阶段 4 或 v0.2.5 发布验收通过。
- 用户明确认为 5 分钟测试没有必要；不安排该长测或其他无明确目标的压力测试。

### 对照原计划的剩余事项

- **v0.2.5 阶段 4 必需验收证据仍未齐全：** 已有离线证据覆盖配置、Runtime/PadDriver 启动/异常/清零逻辑；本次实机覆盖 CLI 当前组合的 ACC 连接、驾驶输出、触觉反馈、限时退出；四个独立手柄通道也已实机通过。Tk 面板界面、启停状态、配置跨进程回读与 Windows onefile 打包启动/资源定位随后已用临时 Fake Runtime/测试 hook 副本验证（见 2026-12-02 记录）。用户 2026-12-02 又报告当前 Windows + ACC + Xbox 组合完成接管、面板四灯/真实振动、停止、关闭和恢复原生闭环。仍缺 ACC telemetry stale/失效/恢复；真实设备断连/重连用户接受跳过（未实测）；本地候选已构建但公开发布未创建，故不能标记阶段 4 整体完成。无需为此安排 5 分钟长测。
- **阶段 5 发布准备（进入发布收尾时处理）：** 中英文 README 已同步 v0.2.5 本地候选大小/哈希，历史 v0.2.4 校验值已标明不可用于 v0.2.5；`src/version.py` 和入口已为 0.2.5。`校验哈希.bat` 仍为 v0.2.4 值，公开发布前需决定是否更新；未创建 GitHub Release 或上传产物。是否发布由用户决定。
- **待议的维护选择（非当前功能缺口）：** 配置职责已由当前实现落实为 HapticsEngine 读取/校验、Runtime 调度热加载、Panel 保存；遥测与 PadDriver 仍各自管理重连，代理安装/恢复仍在 Panel，底层仍直接依赖 i18n，当前没有 `run_tests.py`。原计划未要求立即统一/抽离这些边界或新增测试启动器，保留为后续维护讨论，不作为新增 v0.2.5 需求。
- **v0.3.0/未来范围：** 新 GUI 路线与 v0.3.0 Shared Runtime/PadOutput 重规划；新效果/通道、多手柄、自动启动、托盘及云同步等原计划明确排除在 v0.2.5 之外，不纳入本轮剩余清单。

## 2026-12-02 Tk 面板、EXE 持久化与代理探测路径复核

- 任务 `tsk_07e6fa5fc64dea4c`。开工与收尾复核：分支 `dev/0.2.5`，HEAD `8968a4cc9a160c92f834fd25becaeec4f64cec23`；三个 tracked 修改与六个 untracked 路径清单一致。未对 untracked 文件做逐文件开工前哈希，因此只确认状态清单一致，不宣称字节级不变。
- 隔离副本：`<临时验证副本>/ath-tsk_07e6fa5fc64dea4c-r2`，从当前仓库复制 `src/`、`tools/`；副本 `src/runtime.py` 替换为不导入 `acc_telemetry`/`pad_driver`、不访问共享内存或 HID 的 Fake Runtime；`src/panel.py` 仅在该副本中加入测试 hook。仓库产品源码、README 和构建脚本未修改。
- 环境：本机 Python 3.12.15 基础解释器（具体路径不再记录）、Tk 8.6；沿用上一临时 venv 的 PyInstaller 6.22.3，未修改全局 Python/PATH/系统配置。

### A. Tk 启停状态转换

- 命令：`python panel_startstop_check.py`，退出码 0；结果文件 `panel-startstop-result.json`。
- 测试在构造 `Panel` 前替换 `panel.proxy_state` 与 `panel.acc_bin`，因此 A 项不检查 ACC 候选路径、不读取 Steam registry/VDF、不读取任何 ACC 目录 DLL。
- 15 项断言全部通过，关键状态转换：

| 阶段 | Runtime driving | 开始按钮 | 停止按钮 |
|---|---|---|---|
| 初始 | false | normal | disabled |
| 点击开始后 | true | disabled | normal |
| 点击停止后 | false | normal | disabled |

- 另验证：开始后 Runner 线程存活、停止后仍存活；禁用状态重复点击开始/停止不改变状态；`close()` 后窗口销毁。
- 边界：Fake Runtime 只验证 GUI 按钮到 `Runtime.set_drive()`/状态轮询的接线，不代表真实 Runtime、真实 HID 或马达行为。

### B. EXE 跨进程设置持久化

- 上轮 EXE 隔离记录不成立：上一轮测试 EXE `ACC-Trigger-Haptics-Test.exe`（SHA-256 `927840E0…D01BCE8F`）的临时 `panel.py` 把 Fake `acc_bin()`/`proxy_state()` 定义在原始函数之前，随后原始定义覆盖同名全局；`Panel` 初始化实际走了真实探测入口，且未记录真实入口计数。旧结果不能作为“零调用”证据。
- 本轮修复：在临时副本中先保留所有原始 `acc_bin()`/`proxy_state()` 定义，再在其后捕获原函数、安装 `_steam_roots`/`_steam_libraries`/`proxy_kind` 的下层 tripwire，并显式绑定 Fake `acc_bin`/`proxy_state`；`_install_fake_probe()` 在模块加载后调用一次，并在构造 `Panel` 前再次调用和断言绑定仍为 Fake。测试模式同时清空 `ACC_CANDIDATES`，真实入口一旦被调用会立即 raise 并计数；另用 `sys.setprofile` 监视 5 个原始函数 code object，若真实函数体被执行即计数并 raise。
- 在临时目录重新构建测试专用 EXE `ACC-Trigger-Haptics-Test.exe`，沿用同一 venv/PyInstaller 6.22.3 与 README 参数；产物 10,777,290 字节，SHA-256 `1B3EB31C1DE201BD47CEFE5530F61AC038FABA453F0DABD04809F3102C948852`。
- 测试 hook：`--test-write=1.62` 与 `--test-read`。Fake Runtime 负责运行线程；Fake `acc_bin()` 返回 `None`，Fake `proxy_state()` 返回 `("no_acc", None)`；设置写入与读取仍走真实 `Panel._commit_entry()`、`save_values()`、`load_tuning()` 和 `close()`。
- 两个独立进程：写入进程退出码 0，读取进程退出码 0；`exe_roundtrip_verify3.py` 退出码 0，30 项断言全部通过。
- 每个进程的计数器证据：写入与读取的 `counters_after_init` 均为 Fake `acc_bin`=2、Fake `proxy_state`=2，`counters_final` 均为 Fake `acc_bin`=4、Fake `proxy_state`=3；`real_acc_bin`、`real_proxy_state`、`real_steam_roots`、`real_steam_libraries`、`real_proxy_kind` 全部为 0。两者 `binding_after_init` 全部为 true，`profile_active_after_init` 均为 true、监视 5 个原始 code object，`fake_acc_bin_return` 为 null，`fake_proxy_state_return` 为 `["no_acc", null]`。
- 持久化证据：写入保存 `grip_road=1.62`，第二进程读取回读 1.62，界面值 1.62；TOML 中 `grip_road = 1.62`；`APP_DIR` 为 exe 所在 `b_run3` 目录；日志显示两次启动、一次保存、两次正常退出。
- 边界：这是测试 hook 构建的临时 EXE，不是发布产物；只证明同一 EXE 两进程间的设置写读路径和 Fake 探测隔离，不证明真实 Runtime/设备或完整安装包行为。

### C. `proxy_state → acc_bin → Steam registry/VDF → proxy_kind` 路径

- 代码路径：`Panel.__init__` → `_build()` → `_refresh_proxy_lamp()` → `proxy_state(None)` → `acc_bin()`。
- `acc_bin()` 先检查 4 个硬编码 `ACC_CANDIDATES` 下是否存在 `AC2-Win64-Shipping.exe`；任一命中即返回，不再读 registry/VDF。
- 只有候选路径全部未命中且 10 秒缓存失效时，才调用 `_steam_libraries()`：`_steam_roots()` 通过 `winreg` 查询 `HKCU\Software\Valve\Steam` 的 `SteamPath`、`HKLM\SOFTWARE\WOW6432Node\Valve\Steam` 与 `HKLM\SOFTWARE\Valve\Steam` 的 `InstallPath`；随后读取各 Steam 根目录下 `steamapps\libraryfolders.vdf` 的 `"path"` 项，并逐个检查库中的 ACC 相对路径。
- 若 `acc_bin()` 返回目录，`proxy_state()` 才调用 `proxy_kind(folder/xinput1_3.dll)`：文件不存在返回 `none`；存在则 `read_bytes()`，先比对已知 SHA-256，再做 PE/导出名/`proxy.c` 标记判断，返回 `ours` 或 `unknown`。若未找到 ACC，返回 `no_acc`，不读取 DLL。
- 受控 trace：`python proxy_branch_trace.py` 退出码 0；`proxy_trace_verify.py` 退出码 0，9 项断言全部通过。仅使用临时目录、fake `winreg` 模块和 fake VDF，不访问真实 ACC 安装目录或真实 Steam registry。
- trace 结果：候选命中时 Steam 调用 0 次并读取 1 次临时 DLL；候选未命中时 Steam 调用 1 次且不读 DLL；fake registry 查询到 3 个预期键；fake VDF 命中后找到 fake ACC 并读取 DLL；`proxy_kind` 对缺失/未知文件分别返回 `none`/`unknown`。
- 对先前 Tk `--selftest` 与 `panel_controls_check.py` 的准确披露：两者确实执行了真实 `acc_bin()`，因此发生过 ACC 候选路径检查；registry/VDF 只在候选全部未命中时才会读取；DLL 只在找到 ACC 目录后才会只读读取。当时没有插桩记录是否命中实际安装，以及最终走到 registry/VDF/DLL 的哪一步。实际没有启动 ACC 进程、没有打开共享内存、没有连接 HID、没有写入/修改 ACC 目录，也没有安装/恢复代理；不能笼统声称“未访问 ACC”，也不把未记录的分支写成已确认。

### D. 证据对齐

| 证据组 | 范围 | 记录结果 | 本轮处理 |
|---|---|---|---|
| 历史 Mock | 前序会话记录 | 22 项通过 | 未重跑，不并入本轮新增 |
| 代理隔离 | 前序会话记录 | 6 项/20 断言 | 未重跑；本轮另做受控路径 trace 9 项 |
| Tk 基础 smoke | 前序会话记录 | 4/4 | 未重跑；本轮另做启停转换 15 项 |
| 上轮 Tk 控件/配置 | 2026-12-02 上一轮 | 15 项 | 保留为历史记录 |
| 仓库离线 unittest | 当前 `tests/` | 78/78 | 本轮实跑，exit 0 |
| 本轮 Tk 启停 | A 项临时副本 | 15/15 | 本轮实跑，exit 0 |
| 本轮 EXE 持久化 | B 项临时测试 EXE | 30/30 + 两进程 exit 0；真实探测计数全 0 | 本轮实跑 |
| 上轮 EXE 隔离 | 旧 `927840…` 测试 EXE | 隔离失效，未记录真实入口计数 | 旧结果作废，不作零调用证据 |
| 本轮代理路径 | C 项 fake registry/VDF | 9/9 | 本轮实跑，exit 0 |

- 当前 78 项 = 先前记录的 56 项基线 + 22 项新增（`test_runtime_pad_diagnostic.py` 16 项 + 本轮 6 项回归）；历史 22、6/20、4/4、15 与 56 属于不同批次/范围，不能与本轮新增或用例总数直接相加。
- 真实 Runtime、真实 HID/手柄、ACC 实机、代理安装/恢复和阶段 4 整体仍未完成；A/B/C 均为隔离或受控验证，不能替代实机验收。
- 离线 unittest 在仓库内运行时可能刷新 `tests/__pycache__`/`src/__pycache__` 的解释器缓存；这些路径原本就在 untracked 清单内，且未做逐文件开工前哈希，因此只报告 Git 状态清单一致，不宣称字节级不变。

- 上一任务收尾：仅 `DEV.md` 获准更新；没有提交、推送、合并、发布或清理 WIP。

## 2026-12-02 README/DEV 文档整理与用户实机闭环

- 任务 `tsk_bb5ec99f31bacd51`。开工与收尾基线为分支 `dev/0.2.5`、HEAD `8968a4cc9a160c92f834fd25becaeec4f64cec23`；本轮仅修改 `README.md`、`README.zh-CN.md` 和本文件，未修改源码、版本号、BAT、构建配置或其他文件。既有 WIP 保持不动；未做逐文件开工前哈希，不宣称字节级未变。
- 用户报告实机证据（2026-12-02，仅当前 Windows + ACC + Xbox 手柄组合/本次会话）：开启接管成功；ACC 正常启动；ATH Tk 面板四灯全绿并有真实振动；随后 Stop Haptics、关闭 ATH/ACC，运行恢复原生脚本，用户确认 ACC 原生震动恢复。该证据不扩展到其他设备、系统、ACC 版本、长期稳定性或正式发布验收。
- 既有证据：离线 unittest 当时 72/72，当前 78/78；四通道独立实机振动已由用户确认；CLI ACC 遥测/驾驶反馈曾验证。隔离 Fake Runtime/Tk/EXE 测试只证明隔离条件下的逻辑/打包路径，不能冒充真实硬件或正式发布 EXE 验收。
- 未验证/接受风险：真实设备断连/重连由用户接受跳过，未实测；ACC telemetry stale/失效/恢复无专门证据，未验证；该轮当时尚未构建 v0.2.5 发布 exe/安装包，后续本地候选见下一节，仍未公开发布。阶段 4 仍不整体完成。
- 文档调整：双语 README 对齐“v0.2.4 稳定版 / v0.2.5 开发候选”状态、历史校验值不可用于 0.2.5、安装/启动/停止/恢复步骤、代理原理、兼容性、实机证据与未验证项；源码运行入口保持 `python src/main.py`（CLI）和 `python src/panel.py`（GUI），构建命令与 README 一致。历史 exe/DLL 哈希已明确标为 v0.2.4，不再作为 0.2.5 校验值。
- 检查：`README.md`/`README.zh-CN.md` 均为 12 个二级标题、4 个代码块，代码块闭合，行尾空白 0，本地链接目标存在；三份文档行尾空白均为 0；`git diff --check` 通过。另当时静态核对 `src/version.py` 仍为 0.2.4，双语 README 均包含 `python src/main.py`、`python src/panel.py`、`--seconds 30`、`--hz` 和当前 PyInstaller 构建命令；本轮定版见下一节。

## 2026-12-02 v0.2.5 版本定版与本地候选构建

- 任务 `tsk_8605c0766ae9186c`。开工基线为分支 `dev/0.2.5`、HEAD `8968a4cc9a160c92f834fd25becaeec4f64cec23`；开工时 `dist/`、`build/` 不存在。既有三个 tracked 源码修改和六个 untracked 路径均保留；未做逐文件开工前哈希，不宣称字节级未变。
- 版本单一来源：`src/version.py` 的 `VERSION` 从 `0.2.4` 改为 `0.2.5`；源码中没有发现其他版本号字符串。没有行为、协议或功能改动。
- 测试：`python -m py_compile src/version.py src/main.py src/panel.py src/runtime.py src/pad_driver.py src/haptics_engine.py` 退出码 0；`python -m unittest discover -s tests -v` 78 项通过、退出码 0。新增回归覆盖候选 HID 探测失败/异常后成功连接不污染 write_error_generation、真实输出写失败仍计数、无设备 Start→Stop 不等待 zero ACK，以及断开 Stop 后重连不恢复旧 target。
- 构建环境：临时 PyInstaller venv（具体路径不再记录），Python 3.12.15、PyInstaller 6.22.3（`pyinstaller-hooks-contrib` 2026.10）；未安装/升级全局依赖。
- 构建命令：`python -m PyInstaller --noconfirm --clean --onefile --windowed --name ACC-Trigger-Haptics --paths <root>\src --add-data "<root>\tools\xinput_proxy\xinput1_3.dll;tools\xinput_proxy" --distpath <root>\dist\v0.2.5-candidate --workpath <root>\build\v0.2.5-candidate --specpath <root>\build\v0.2.5-candidate <root>\src\panel.py`，其中 `<root>` 为工作树绝对路径。首次尝试因 `--specpath` 与相对 `--add-data` 解析冲突报找不到 DLL（退出 1），未覆盖旧产物；改用绝对 `--add-data` 后构建退出 0。
- 产物：`dist\v0.2.5-candidate\ACC-Trigger-Haptics.exe`，10,780,263 字节，SHA-256 `58A59EC39979DFAEEEC0636E5553B1A32FD4ED2BE5119C0D70D3327E85BB49D3`；`build\v0.2.5-candidate` 保存本次 spec/work 文件。未覆盖或清理任何旧 `dist`/`build` 产物。
- GUI：用户已确认最新 v0.2.5 候选 EXE GUI 启动正常；该证据仅限 GUI 启动，不包含 ACC 接管、HID/手柄输出、振动或真实设备断连/重连验收。上一轮候选的 `--selftest` 证据保留为历史。
- 文档同步：双语 README 更新为“v0.2.4 稳定版 / v0.2.5 本地候选未发布”，加入实际候选大小/哈希并保留 v0.2.4 历史指纹；`校验哈希.bat` 仍内嵌 v0.2.4 值，未修改，公开发布前必须决定是否更新。
- 剩余发布门槛：未创建 GitHub Release、未上传产物、未提交/推送；v0.2.5 只是本地候选，不是正式发布。阶段 4 的真实设备断连/重连（用户接受跳过）与 ACC telemetry stale/失效/恢复仍未验证。

## 2026-12-02 最终审查两项高风险修复

- 任务 `tsk_5c239c74c980c3b9`。开工复核为 `dev/0.2.5` / `8968a4c`，工作树与最终审查时一致；仅修改必要源码、测试、文档并重建本地候选。
- A：`PadDriver._connect()` 的零值探测改用 `_write_levels(..., record_failure=False)`，探测失败只关闭候选句柄并继续尝试，不推进活动输出的 `write_error_generation`；`_tick`/清理等真实写入仍默认记录失败。新增 `test_connect_probe_failure_then_success_does_not_poison_write_error`，并保留 `test_active_write_failure_still_records_write_error` 验证真实输出失败仍计数。
- B：`Runtime.run()` 的 GUI 停止分支先检查 `state["connected"]`；无设备时跳过不可能的 zero ACK，只清除输出意图并继续遥测/状态循环；有设备时仍执行 `_zero()` ACK 安全语义。新增 `test_gui_stop_without_device_does_not_wait_for_zero_or_exit`。
- CLI：恢复启动时显示当前调参值；清理 `main.py` 中不再使用的导入/helper。`panel.py` 顶部旧循环说明和未使用导入/helper 已清理。
- 测试：6 项定向回归通过；`python -m unittest discover -s tests -v` **78 项通过、退出码 0**。
- 构建：按现有 PyInstaller 流程重建 `dist\v0.2.5-candidate\ACC-Trigger-Haptics.exe`，10,780,263 字节，SHA-256 `58A59EC39979DFAEEEC0636E5553B1A32FD4ED2BE5119C0D70D3327E85BB49D3`；用户已确认最新候选 GUI 启动正常（仅 GUI 启动）；未启动 ACC、未连接 HID、未验证 ACC/HID/振动/断连重连。
- 文档：README/README.zh-CN/DEV 同步新候选哈希与测试数，DEV 本机路径已泛化；`v0.2.5-plan.md` 的当前状态、测试数量、README 版本和验收证据已更新。`校验哈希.bat` 仍只含 v0.2.4 值，保持不动，公开发布前需更新或明确排除。
- 剩余：未创建公开 GitHub Release、未上传/提交；阶段 4 的真实设备断连/重连（用户接受跳过）和 ACC telemetry stale/失效/恢复仍未验证。

## Git 与变更边界

- 当前 v0.2.5 文档修改尚未提交；本轮不提交、不推送。
- 不修改或清理冻结的 v0.3.0 工作区、Evidence 工作区及历史分支。
- 只暂存明确属于当前任务的文件；不得使用 `git add .`。
- 不执行 `reset --hard`、`clean`、强制推送、删除分支或删除 Worktree。
- 每次任务结束更新本文件的状态、实际修改文件和真实验证结果。
