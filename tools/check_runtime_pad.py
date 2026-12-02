# -*- coding: utf-8 -*-
"""Explicit, bounded single-channel Xbox pad check through Runtime."""

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from runtime import Runtime

CHANNELS = ("left-grip", "right-grip", "left-trigger", "right-trigger")
ALL_CHANNELS = CHANNELS


def _strength(value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError("strength must be an integer from 1 to 20")
    if str(parsed) != value or not 1 <= parsed <= 20:
        raise argparse.ArgumentTypeError("strength must be an integer from 1 to 20")
    return parsed


def _duration(value):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError("duration must be from 0.2 to 2.0 seconds")
    if not math.isfinite(parsed) or not 0.2 <= parsed <= 2.0:
        raise argparse.ArgumentTypeError("duration must be from 0.2 to 2.0 seconds")
    return parsed


def main(argv=None, *, stdin=None, input_fn=input, runtime_factory=Runtime):
    parser = argparse.ArgumentParser(
        description="Run a bounded Xbox pad check through Runtime.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--channel", choices=CHANNELS,
                       help="test one motor channel")
    mode.add_argument("--all", action="store_true",
                      help="test all four channels sequentially")
    parser.add_argument("--strength", type=_strength, default=10,
                        help="strength percent, 1 to 20 (default: 10)")
    parser.add_argument("--seconds", type=_duration, default=1.0,
                        help="output duration, 0.2 to 2.0 seconds (default: 1.0)")
    args = parser.parse_args(argv)

    stdin = sys.stdin if stdin is None else stdin
    if not stdin.isatty():
        print("拒绝运行：需要交互式终端确认；没有输出任何手柄命令。", file=sys.stderr)
        return 2

    if args.all:
        print("警告：即将通过 Runtime 依次对真实 Xbox 手柄的四个通道输出。无需启动 ACC。")
        print("顺序：%s。每路强度：%d%%；每路持续：%.1f 秒；每次仅一路输出，其余三路为零。" % (
            " → ".join(ALL_CHANNELS), args.strength, args.seconds))
        print("总振动时间约 %.1f 秒；通道间无额外间隔，ACK 与清零处理会增加少量时间。" % (
            len(ALL_CHANNELS) * args.seconds))
    else:
        print("警告：即将通过 Runtime 对真实 Xbox 手柄单通道输出。无需启动 ACC。")
        print("通道：%s；强度：%d%%；持续：%.1f 秒；其他三路保持为零。" % (
            args.channel, args.strength, args.seconds))
    try:
        answer = input_fn("确认继续请输入 YES：")
    except (EOFError, KeyboardInterrupt):
        print("未确认；没有输出任何手柄命令。", file=sys.stderr)
        return 2
    if answer.strip() != "YES":
        print("未确认；没有输出任何手柄命令。", file=sys.stderr)
        return 2

    runtime = runtime_factory(auto_drive=False)
    if args.all:
        for index, channel in enumerate(ALL_CHANNELS, start=1):
            print("正在测试第 %d/4 路：%s" % (index, channel))
            code = runtime.run_pad_diagnostic(
                channel=channel, strength=args.strength, duration=args.seconds)
            if code:
                print("通道 %s 测试失败（退出码 %d）；停止后续通道。" % (
                    channel, code), file=sys.stderr)
                return code
        print("四路顺序测试完成。")
        return 0

    return runtime.run_pad_diagnostic(channel=args.channel,
                                      strength=args.strength,
                                      duration=args.seconds)


if __name__ == "__main__":
    raise SystemExit(main())
