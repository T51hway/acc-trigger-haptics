"""Offline tests for the guarded Runtime pad diagnostic entry."""

import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
import runtime
import check_runtime_pad


class FakeDriver:
    def __init__(self, **_kwargs):
        self.started = False
        self.stopped = False
        self.levels = None
        self.zero_requests = 0
        self.fail_target_ack = False
        self.fail_zero_ack = False
        self.interrupt_zero_ack = False
        self.raise_target = False
        self.raise_start = False

    def start(self):
        if self.raise_start:
            raise OSError("fake start failure")
        self.started = True

    def set_vibration(self, *levels):
        self.levels = levels
        if self.raise_target:
            raise OSError("fake target failure")
        return 7

    def wait_write_ack(self, generation, timeout):
        return generation == 7 and not self.fail_target_ack

    def status(self):
        return {"write_error_generation": 0, "writer_error_generation": 0}

    def request_zero(self):
        self.zero_requests += 1
        return self.zero_requests

    def wait_zero_ack(self, request_id, timeout):
        if self.interrupt_zero_ack:
            raise KeyboardInterrupt()
        return request_id == self.zero_requests and not self.fail_zero_ack

    def stop(self):
        self.stopped = True
        return True


class RuntimePadDiagnosticTests(unittest.TestCase):
    def _run(self, channel="left-grip", strength=10, duration=0.2,
             driver=None, sleeper=None):
        driver = driver or FakeDriver()
        rt = runtime.Runtime(auto_drive=False)
        with mock.patch.object(runtime, "PadDriver", return_value=driver), \
                mock.patch.object(runtime.time, "sleep", sleeper or (lambda _seconds: None)):
            code = rt.run_pad_diagnostic(channel=channel, strength=strength,
                                         duration=duration)
        return code, driver, rt

    def test_runtime_rejects_invalid_parameters_before_driver_creation(self):
        rt = runtime.Runtime(auto_drive=False)
        with mock.patch.object(runtime, "PadDriver") as make_driver:
            for kwargs in (
                    {"channel": "other"}, {"channel": "left-grip", "strength": 21},
                    {"channel": "left-grip", "strength": 1.5},
                    {"channel": "left-grip", "duration": 0.19},
                    {"channel": "left-grip", "duration": float("nan")}):
                with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                    rt.run_pad_diagnostic(**kwargs)
        make_driver.assert_not_called()

    def test_each_channel_sets_only_its_selected_level_and_waits_ack(self):
        indexes = {"left-grip": 0, "right-grip": 1,
                   "left-trigger": 2, "right-trigger": 3}
        for channel, index in indexes.items():
            with self.subTest(channel=channel):
                code, driver, _rt = self._run(channel=channel, strength=20)
                expected = [0.0] * 4
                expected[index] = 0.2
                self.assertEqual(code, 0)
                self.assertEqual(driver.levels, tuple(expected))
                self.assertEqual(driver.zero_requests, 1)
                self.assertTrue(driver.stopped)

    def test_output_hold_uses_one_bounded_wait(self):
        waits = []
        code, driver, _rt = self._run(
            duration=0.7, sleeper=lambda seconds: waits.append(seconds))
        self.assertEqual(code, 0)
        self.assertEqual(waits, [0.7])
        self.assertTrue(driver.stopped)

    def test_same_runtime_can_run_separate_acknowledged_channel_checks(self):
        first, second = FakeDriver(), FakeDriver()
        rt = runtime.Runtime(auto_drive=False)
        with mock.patch.object(runtime, "PadDriver", side_effect=[first, second]), \
                mock.patch.object(runtime.time, "sleep"):
            first_code = rt.run_pad_diagnostic(channel="left-grip")
            second_code = rt.run_pad_diagnostic(channel="right-trigger")
        self.assertEqual((first_code, second_code), (0, 0))
        self.assertEqual(first.levels, (0.1, 0.0, 0.0, 0.0))
        self.assertEqual(second.levels, (0.0, 0.0, 0.0, 0.1))
        for driver in (first, second):
            self.assertEqual(driver.zero_requests, 1)
            self.assertTrue(driver.stopped)

    def test_target_ack_failure_still_requests_zero_and_stops(self):
        driver = FakeDriver()
        driver.fail_target_ack = True
        code, driver, _rt = self._run(driver=driver)
        self.assertEqual(code, 1)
        self.assertEqual(driver.zero_requests, 1)
        self.assertTrue(driver.stopped)

    def test_zero_ack_failure_returns_nonzero_and_stops(self):
        driver = FakeDriver()
        driver.fail_zero_ack = True
        code, driver, _rt = self._run(driver=driver)
        self.assertEqual(code, 1)
        self.assertTrue(driver.stopped)

    def test_start_exception_still_attempts_acknowledged_zero_and_stop(self):
        driver = FakeDriver()
        driver.raise_start = True
        code, driver, _rt = self._run(driver=driver)
        self.assertEqual(code, 1)
        self.assertEqual(driver.zero_requests, 1)
        self.assertTrue(driver.stopped)

    def test_interrupt_during_zero_ack_wait_does_not_skip_driver_stop(self):
        driver = FakeDriver()
        driver.interrupt_zero_ack = True
        code, driver, _rt = self._run(driver=driver)
        self.assertEqual(code, 1)
        self.assertTrue(driver.stopped)

    def test_keyboard_interrupt_and_target_exception_both_clean_up(self):
        for setup in ("interrupt", "exception"):
            driver = FakeDriver()
            if setup == "exception":
                driver.raise_target = True
            sleeper = (lambda _seconds: (_ for _ in ()).throw(KeyboardInterrupt()))
            if setup == "exception":
                sleeper = None
            code, driver, _rt = self._run(driver=driver, sleeper=sleeper)
            self.assertNotEqual(code, 0)
            self.assertEqual(driver.zero_requests, 1)
            self.assertTrue(driver.stopped)


class DiagnosticToolTests(unittest.TestCase):
    class Input:
        def __init__(self, tty):
            self.tty = tty

        def isatty(self):
            return self.tty

    def test_confirmation_gate_and_noninteractive_refusal(self):
        factory = mock.Mock()
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            code = check_runtime_pad.main(
                ["--channel", "left-grip"], stdin=self.Input(False),
                runtime_factory=factory)
        self.assertEqual(code, 2)
        factory.assert_not_called()

        runtime_obj = mock.Mock()
        runtime_obj.run_pad_diagnostic.return_value = 0
        with contextlib.redirect_stdout(io.StringIO()):
            code = check_runtime_pad.main(
                ["--channel", "right-trigger"], stdin=self.Input(True),
                input_fn=lambda _prompt: "YES",
                runtime_factory=lambda **_kwargs: runtime_obj)
        self.assertEqual(code, 0)
        runtime_obj.run_pad_diagnostic.assert_called_once_with(
            channel="right-trigger", strength=10, duration=1.0)

    def test_invalid_arguments_and_help_do_not_construct_runtime(self):
        factory = mock.Mock()
        for args in (["--channel", "left-grip", "--strength", "21"],
                     ["--channel", "left-grip", "--seconds", "nan"],
                     ["--channel", "left-grip", "--seconds", "2.1"],
                     ["--all", "--channel", "left-grip"],
                     []):
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit):
                check_runtime_pad.main(args, stdin=self.Input(True),
                                       runtime_factory=factory)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            check_runtime_pad.main(["--help"], stdin=self.Input(True),
                                   runtime_factory=factory)
        factory.assert_not_called()

    def test_all_runs_four_channels_in_order_once_with_defaults(self):
        runtime_obj = mock.Mock()
        runtime_obj.run_pad_diagnostic.return_value = 0
        factory = mock.Mock(return_value=runtime_obj)
        confirm = mock.Mock(return_value="YES")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = check_runtime_pad.main(
                ["--all"], stdin=self.Input(True), input_fn=confirm,
                runtime_factory=factory)

        self.assertEqual(code, 0)
        confirm.assert_called_once()
        factory.assert_called_once_with(auto_drive=False)
        self.assertEqual(runtime_obj.run_pad_diagnostic.call_args_list, [
            mock.call(channel=channel, strength=10, duration=1.0)
            for channel in check_runtime_pad.ALL_CHANNELS])
        message = output.getvalue()
        self.assertIn("left-grip → right-grip → left-trigger → right-trigger", message)
        self.assertIn("每路强度：10%", message)
        self.assertIn("总振动时间约 4.0 秒", message)

    def test_all_passes_custom_limits_to_every_channel(self):
        runtime_obj = mock.Mock()
        runtime_obj.run_pad_diagnostic.return_value = 0
        with contextlib.redirect_stdout(io.StringIO()):
            code = check_runtime_pad.main(
                ["--all", "--strength", "17", "--seconds", "1.5"],
                stdin=self.Input(True), input_fn=lambda _prompt: "YES",
                runtime_factory=lambda **_kwargs: runtime_obj)
        self.assertEqual(code, 0)
        self.assertEqual(runtime_obj.run_pad_diagnostic.call_args_list, [
            mock.call(channel=channel, strength=17, duration=1.5)
            for channel in check_runtime_pad.ALL_CHANNELS])

    def test_all_stops_after_first_nonzero_channel_result(self):
        runtime_obj = mock.Mock()
        runtime_obj.run_pad_diagnostic.side_effect = [0, 7, 0, 0]
        factory = mock.Mock(return_value=runtime_obj)
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            code = check_runtime_pad.main(
                ["--all"], stdin=self.Input(True),
                input_fn=lambda _prompt: "YES", runtime_factory=factory)
        self.assertEqual(code, 7)
        self.assertEqual(runtime_obj.run_pad_diagnostic.call_count, 2)

    def test_all_non_tty_or_unconfirmed_never_constructs_runtime(self):
        for tty, answer in ((False, "YES"), (True, "yes"), (True, "NO")):
            with self.subTest(tty=tty, answer=answer):
                factory = mock.Mock()
                kwargs = {}
                if tty:
                    kwargs["input_fn"] = lambda _prompt, answer=answer: answer
                with contextlib.redirect_stdout(io.StringIO()), \
                        contextlib.redirect_stderr(io.StringIO()):
                    code = check_runtime_pad.main(
                        ["--all"], stdin=self.Input(tty),
                        runtime_factory=factory, **kwargs)
                self.assertEqual(code, 2)
                factory.assert_not_called()

    def test_refusal_does_not_construct_runtime(self):
        factory = mock.Mock()
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            code = check_runtime_pad.main(
                ["--channel", "left-grip"], stdin=self.Input(True),
                input_fn=lambda _prompt: "no", runtime_factory=factory)
        self.assertEqual(code, 2)
        factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
