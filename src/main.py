# -*- coding: utf-8 -*-
"""主循环：把遥测、判断、马达三层接起来。

一层一层看：
    acc_telemetry.latest()   读一块共享内存，给一份最新快照
    haptics_engine.update()  把快照算成四个马达值
    pad_driver.set_vibration 交给 60Hz 的写入线程

这个文件只做"接"和"兜底"，不掺任何判断逻辑：
    - 有数据：正常算、正常写
    - 没数据（ACC 没开、在菜单、退出了）：立刻清零，并把引擎的状态清掉
    - Ctrl+C / 异常：退出时清零（pad_driver 里还有 atexit 和控制台关闭兜底）

前置条件（都满足才有意义）：
    1. 已经运行过 开启接管.bat（ACC 的震动写入被代理 DLL 挡住）
    2. Steam 输入已关闭
    3. 手柄蓝牙已连接，ACC 已进入赛道

用法：
    python src/main.py
    python src/main.py --status        # 每秒打一行状态，联调时用
    python src/main.py --seconds 30    # 跑 30 秒自动停，自测用

只用 Python 标准库。
"""

import argparse
import sys
import time

from haptics_engine import config_path, load_tuning_result
from i18n import set_language, system_language, t
from runtime import Runtime
from version import VERSION


def _source_names(trace, key):
    items = trace.get(key) or []
    if not items:
        return t("cli_none")
    return "+".join(name for name, _amplitude in items)


def _tuning_text(tuning):
    return t("cfg_tuning_text", tuning["grip_road"], tuning["trigger_floor"],
             tuning["throttle_floor"], tuning["trigger_event"],
             tuning["understeer_gain"], tuning["loss_gain"])


def _status_line(snap, motors, engine):
    trace = engine.last_trace
    metrics = engine.last_metrics or {}
    abs_on = 1 if (snap.abs_level > 0.05 or abs(snap.abs_vibrations) > 0.05) else 0
    return t("cli_status", snap.packet_id, snap.speed_kmh, snap.gear_label,
             snap.brake, snap.throttle, abs_on,
             motors.left_trigger * 100.0, motors.right_trigger * 100.0,
             metrics.get("grip_peak_left", 0.0) * 100.0,
             metrics.get("grip_peak_right", 0.0) * 100.0,
             _source_names(trace, "left_trigger"),
             _source_names(trace, "right_trigger"))


def main():
    set_language(system_language())
    parser = argparse.ArgumentParser(description=t("cli_description"))
    parser.add_argument("--hz", type=float, default=60.0,
                        help=t("cli_hz_help"))
    parser.add_argument("--status", action="store_true",
                        help=t("cli_status_help"))
    parser.add_argument("--seconds", type=float, default=0.0,
                        help=t("cli_seconds_help"))
    args = parser.parse_args()

    try:
        if not sys.stdout.isatty():
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    print("=" * 62)
    print("ACC Trigger Haptics · v%s" % VERSION)
    print("=" * 62)
    print(t("cli_preflight"))
    print(t("cli_preflight_1"))
    print(t("cli_preflight_2"))
    print(t("cli_preflight_3"))
    print(t("cli_ctrl_c"))
    print()

    tuning_file = config_path()
    _, tuning = load_tuning_result(
        tuning_file, fallback=None, report=lambda _message: None)
    print(t("cli_settings", tuning_file.name) if tuning_file.exists()
          else t("cli_settings_default"))
    print("           %s" % _tuning_text(tuning))
    print()
    last_status = [0.0]
    def on_frame(snap, motors, engine):
        now = time.monotonic()
        if args.status and now - last_status[0] >= 1.0:
            last_status[0] = now
            print(_status_line(snap, motors, engine), flush=True)

    runtime = Runtime(hz=args.hz, auto_drive=True,
                      log=lambda line: print(line, flush=True))
    exit_code = runtime.run(max_seconds=args.seconds, on_frame=on_frame)
    if runtime.time_limit_reached:
        print(t("cli_selftest_done"))
    print(t("cli_exit"))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
